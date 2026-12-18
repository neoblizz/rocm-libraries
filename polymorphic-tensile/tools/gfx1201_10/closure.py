#!/usr/bin/env python3
"""Usage: tools/gfx1201_10/host.sh --build; tools/gfx1201_10/cpu.sh -m gfx1201_10.closure [--write]."""

import argparse
import os
from pathlib import Path
import re
import subprocess

from tensilelite.KernelHelperNaming import initConversionKernelObjects

from feature_enable import LOGIC_ROOT, VARIANTS, load_states
from gfx1201_10.isa import FAMILY, FIXTURES, REFERENCE, capability_record, fixture, generate
from gfx1201_10.panel import BASE, DATA, OUT, RULE, SESSION
from gfx1201_10.slices import assembly_id, index_checks
from graph_core import accumulation, apply_edit, arch_of, parse_edit
from graph_origami.evidence import GRAPH, ROOT, encode, parse, publish, require, sha, verified


OUTPUT = OUT / 'closure.json'
EDIT = RULE.with_name(SESSION + '-gfx1260.json')
STATIC = {'base': {}, 'split': dict(GlobalSplitU=4),
          'inline': dict(GlobalSplitU=4, GlobalSplitUAlgorithm='MultipleBufferSingleKernel'),
          'off': dict(StaggerU=0, StaggerUStride=0, StaggerUMapping=0),
          'stream': VARIANTS['sk3'], 'steal': VARIANTS['sk4_ws']}
OPS = dict(base='', split='set(GlobalSplitU=4)', inline='set(GlobalSplitU=4,GA=3)', off='remove_node(StaggerU)',
           stream='add_node(StreamK,WA=static)', steal='add_node(WorkQueueStealing)')


def close(graph, base, operation):
    cell, trace, rejected = apply_edit(base, parse_edit(operation), graph)
    require(not rejected, f'unexpected graph refusal for {operation}: {rejected}')
    keys = ('SU', 'mapping', 'shift', 'GSU', 'GA', 'TPS', 'WA', 'WQS')
    return dict(operation=operation, fields={key: cell[key] for key in keys if key in cell},
                edges=[key for key, _ in trace if not key.startswith('op:')])


def host_checks(graph):
    host = DATA / 'host'
    library = host / 'tensilelite'
    result = subprocess.check_output([host / 'check'], text=True, env=dict(
        os.environ, LD_LIBRARY_PATH=f'{library}:/opt/rocm/lib', TENSILE_DB='4194304'))
    packets, groups, custom, reductions, obstacles = [], [], [], [], []
    for line in result.splitlines():
        kind, *parts = line.split()
        if kind in ('OCCUPANCY:', 'WGM:', 'StaggerUMapping:', 'PureGemmArgBit:'):
            continue
        if kind == 'obstacle':
            token, count = parts[0].split(':')
            require(count == '1' and len(parts) == 1, 'unknown refusal count')
            obstacles.append(token)
            continue
        values = list(map(int, parts))
        if kind == 'packet':
            split, mode, word, traversal, *admit = values
            base = dict(arch='gfx1260', M=1024, N=128, K=4096, MT0=64, MT1=64, DU=32,
                        GSU=split, SU=16, mapping=1, shift=2, WGM=8)
            operation = f'add_node(USO,mode={mode})' if mode else ''
            projected = close(graph, dict(base, GA=2), operation)
            gate = [int(mode == 0 or accumulation(dict(base, GA=ga)) in ('single', 'deterministic'))
                    for ga in range(5)]
            for ga, accepts in enumerate(gate):
                _, _, rejected = apply_edit(dict(base, GA=ga), parse_edit(operation), graph)
                require(rejected == ([] if accepts else ['gate:USO->GATE_ATOMIC_GSU']), 'graph GA gate')
            require(admit == gate and traversal == 0x410008 and word & 65535 == (split if split == 1 else 0xc004),
                    'host accumulation or packing mismatch')
            fields = dict(SU=word >> 16 & 255, shift=word >> 24 & 31, mapping=word >> 29)
            diff = [key for key, value in fields.items() if projected['fields'][key] != value]
            require(diff == (['SU'] if mode == 2 and split == 1 else []), 'unexpected clamp result')
            packets.append(dict(split=split, mode=mode, arg0=f'{word:08x}', arg1=f'{traversal:08x}',
                                fields=fields, graph=projected, ga_0_through_4=admit, refused_fields=diff))
        elif kind == 'solve':
            ga, present, calls, word, synchronizer, helper_split = values
            require(ga in (2, 3) and word == 0xc004 and
                    (calls, synchronizer, helper_split) == ((2, 0, 4) if ga == 2 else (1, 1, 0)),
                    'unexpected split invocation or reducer')
            reductions.append(dict(ga=ga, supplied=bool(present), arg0=f'{word:08x}', calls=calls,
                                   helper_split=helper_split, sync_field=bool(synchronizer),
                                   refuse_null_sync=bool(synchronizer and not present)))
        elif kind == 'group':
            groups.append(values)
        elif kind == 'custom':
            custom.append(values)
        else:
            raise ValueError('unexpected host output')
    require([(row['split'], row['mode']) for row in packets] == [(split, mode) for split in (1, 4)
            for mode in range(3)] and groups == [[0, 16, 2]] * 2 + [[0, 0, 0]] * 2 and
            custom == [[0, 0, 0], [0, 16, 0], [1, 0, 1], [1, 16, 0]], 'incomplete host checks')
    require([(row['ga'], row['supplied']) for row in reductions] == [(ga, supplied) for ga in (2, 3)
            for supplied in (False, True)], 'incomplete reducer checks')
    require(obstacles == ['StreamKAtomic', 'UseInitialStridesCD', 'PackedC0Index', 'PackedC1Index',
                          'WaveSplitK', 'MXScaleFormat', 'MXBlockSize', 'MXMatrixInstK', 'StreamKGridZero'],
            'unexpected Stream-K launch obstacle')
    conservative = {}
    for field, value in [('TPS', 'SK'), ('handwritten', True), ('mx', True), ('packed_index', True)]:
        _, _, rejected = apply_edit({'arch': 'gfx1260', field: value}, parse_edit('add_node(USO,mode=1)'), graph)
        require(len(rejected) == 1, 'conservative gate absent')
        conservative[field] = rejected[0]
    return dict(mock='gfx1250 only; no gfx1260 host enum or launch', packets=packets,
                groups_02_20_12_21=groups, custom_declared_baked_admitted=custom,
                solve_strict_gsu4=reductions, grouped_streamk_refusals=obstacles, conservative=conservative,
                source=sha(Path(__file__).with_name('host.cpp').read_bytes()), stdout=sha(result.encode()),
                host_library=sha((library / 'libtensilelite-host.so').read_bytes()))


def reduction(solution, source, caps, inline):
    helpers = []
    for helper in initConversionKernelObjects(solution, caps):
        status, text = helper.getSourceFileString()
        require(status == 0 and all(key in text for key in ('arg.gsu', 'strideW', 'accum[0] +=', 'arg.W')),
                'missing partial reads or conversion')
        helpers.append(sha(text.encode()))
    atomics = re.findall(r'^flat_atomic_dec_u32 .*', source, re.M)
    reads = re.findall(r'^label_Synchronizer_read_add(?:_\d+)?:', source, re.M)
    sync = re.findall(r'^s_load_b64 s\[sgprSynchronizer:', source, re.M)
    require(solution['GlobalSplitU'] == 4 and solution['WorkspaceCheck'][2] == 4, 'split was not retained')
    if inline:
        require(solution['_GlobalAccumulation'] == 'MultipleBufferSingleKernel' and not helpers and len(atomics) == 2
                and reads and sync and all('scope:SCOPE_DEV' in op and 'th:TH_ATOMIC_RETURN' in op for op in atomics),
                'missing GA3 synchronizer/reduction')
    else:
        require(solution['_GlobalAccumulation'] == 'MultipleBuffer' and helpers and not (atomics or reads or sync),
                'GA2 helper path changed')
    return dict(helper_sources=sorted(helpers), atomic_dec_return=len(atomics),
                synchronizer_argument_loads=len(sync), reduction_loops=len(reads))


def emit(assembler, caps, problem, state, isa, name):
    solution, source, reason = generate(assembler, caps, problem, state, isa, STATIC[name])
    if reason:
        return dict(refusal=reason)
    fields = ('ScheduleIterAlg', 'MacroTile0', 'MacroTile1', 'DepthU', 'PrefetchGlobalRead', 'StaggerU',
              '_staggerStrideShift', 'StaggerUMapping', 'WorkGroupMapping', 'WorkGroupMappingXCC', 'LocalSplitU',
              'GlobalSplitU', '_GlobalAccumulation', 'WorkspaceCheck', 'TileProcessingStrategy', 'WorkAssignment',
              'enableTDMA', 'enableTDMB', 'AssertSummationElementMultiple', 'WavefrontSize')
    entry = dict(derived={key: solution[key] for key in fields}, assembly=assembly_id(source),
                 tail_folding=bool(solution.get('_TailFolding', False)),
                 kernarg_preload='.amdhsa_user_sgpr_kernarg_preload_length' in source,
                 header_vgpr_count=int(re.search(r'\.vgpr_count:\s*(\d+)', source)[1]))
    if name in ('split', 'inline'):
        knobs = solution['InternalSupportParams']
        require(knobs['KernArgsVersion'] == 3 and not knobs['UseSFC'] and all(knobs[key] for key in
                ('SupportUserGSU', 'SupportCustomWGM', 'SupportCustomStaggerU')), 'wrong packed interface')
        entry['indices'] = index_checks(source, solution['DepthU'], int(solution['ProblemType']['DataType'].numBytes()),
                                        solution['PrefetchGlobalRead'])
        entry['reduction'] = reduction(solution, source, caps, name == 'inline')
        observed = entry['indices']
        require(observed['partial_K']['matches'] != entry['tail_folding'] and
                not observed['unequal_splits']['matches'] and not any(driver['matches'] for driver in
                observed['batch_drivers']), 'revisit split or batch refusal')
    return entry


def compare(graph, assembler, caps, target, fixture_name):
    filename, index = FIXTURES[fixture_name]
    path = FAMILY / filename
    problem, _, states = load_states(path)
    state = states[index]
    result = dict(logic=str(path.relative_to(LOGIC_ROOT)), sha256=sha(verified(path, BASE)),
                  solution_index=index, edits={})
    for name in STATIC:
        if name == 'off' and fixture_name != 'grouped':
            continue
        reference, proposed = (emit(assembler, caps, problem, state, isa, name) for isa in (REFERENCE, target))
        if name == 'base':
            fields = reference['derived']
            result['uid'] = state['SolutionUID']
            base = dict(arch='gfx1260', MT0=fields['MacroTile0'], MT1=fields['MacroTile1'], DU=fields['DepthU'],
                        SU=fields['StaggerU'], mapping=fields['StaggerUMapping'], shift=fields['_staggerStrideShift'],
                        GSU=fields['GlobalSplitU'], GA={'MultipleBuffer': 2, 'MultipleBufferSingleKernel': 3}[
                            fields['_GlobalAccumulation']], TPS='DP')
        graph_edit = close(graph, base, OPS[name])
        result['edits'][name] = dict(graph=graph_edit, reference=reference, proposed=proposed)
        if name == 'base' and fixture_name in ('ga2', 'ga3'):
            require('ScheduleIterAlg=4' in proposed['refusal'], 'unexpected scheduler result')
            break
        if 'refusal' in proposed or 'refusal' in reference:
            reason = {('fp64', 'inline'): 'not support D', ('fp64', 'steal'): 'HasSAtomic',
                      ('grouped', 'stream'): 'Grouped GEMM', ('grouped', 'steal'): 'Grouped GEMM'}
            require(reference == proposed and reason[fixture_name, name] in proposed['refusal'],
                    'different rejection paths')
            continue
        require(reference['derived'] == proposed['derived'], 'derived schedule change')
        require(all(proposed['derived'][key] == fields[key] for key in ('MacroTile0', 'MacroTile1', 'DepthU')),
                'incumbent geometry changed')
        expected = graph_edit['fields']
        observed = proposed['derived']
        require(all(observed[key] == expected[field] for key, field in
                    [('StaggerU', 'SU'), ('StaggerUMapping', 'mapping'), ('_staggerStrideShift', 'shift')]),
                'requested stagger changed')
        if name not in ('stream', 'steal'):
            require(observed['GlobalSplitU'] == expected['GSU'] and observed['_GlobalAccumulation'] ==
                    {2: 'MultipleBuffer', 3: 'MultipleBufferSingleKernel'}[expected['GA']], 'GSU or GA drift')
        if name in ('split', 'inline'):
            require(reference['reduction'] == proposed['reduction'], 'reduction path changed')
            require({key: value for key, value in reference['indices'].items() if key != 'slices'} ==
                    {key: value for key, value in proposed['indices'].items() if key != 'slices'}, 'index path changed')
        if name == 'off':
            require(all(result['edits']['base'][key]['assembly'] == result['edits'][name][key]['assembly']
                        for key in ('reference', 'proposed')), 'unexpected compile-time stagger dependence')
        if name == 'stream':
            require(observed['GlobalSplitU'] == 0 and expected['GSU'] == 1 and
                    observed['TileProcessingStrategy'] == 'StreamK' and observed['WorkAssignment'] == 'StaticGrid'
                    and observed['_GlobalAccumulation'] == expected['GA'] == 'PartialsBuffer', 'Stream-K closure')
    return result


def report():
    graph = parse(verified(GRAPH, BASE))
    profile = graph['arch']['gfx1260']
    empty = sorted(key for key, value in profile.items() if value is None or value == {})
    require('cu' in empty and not (LOGIC_ROOT / 'gfx1260').exists(), 'revisit architecture readiness')
    try:
        arch_of(dict(arch='gfx1260'))
    except ValueError as error:
        require('no public constants' in str(error), 'unexpected architecture refusal')
    else:
        raise ValueError('unqualified pricing row')
    hardware = ROOT.parent / 'shared/origami/include/origami/hardware.hpp'
    require(b'gfx1260' not in hardware.read_bytes(), 'review new hardware row')
    host = host_checks(graph)
    with fixture() as (assembler, caps, target):
        cases = {name: compare(graph, assembler, caps, target, name) for name in FIXTURES}
        return dict(scope='synthetic ISA with copied caps; no target assembly, loading, timing or enablement',
                    base=BASE, hardware=dict(unfilled=empty, origami=False, logic=False),
                    capabilities=capability_record(caps, target), host=host, fixtures=cases)


def record():
    return dict(session=SESSION, edit_ops=['transfer_structure(gfx1250,gfx1260)', *list(OPS.values())[1:],
                                           'add_node(USO,mode=1)', 'add_node(USO,mode=2)'],
                nodes=['GlobalSplitU', 'StaggerU', 'StaggerUMapping', 'USO', 'WorkGroupMapping', 'StreamK',
                       'GlobalAccumulation', 'WorkQueueStealing', 'SU_eff'],
                edges=['USO -> packed stagger', 'GSU -> split origin, stride and WGM decode',
                       'GSU, GA -> workspace, conversion or synchronizer', 'StaggerU, loop count -> SU_eff',
                       'WorkQueueStealing -> StreamK -> PartialsBuffer'],
                regime='CPU source probes only, copied 12.5.0 caps, no native target',
                predicted_delta=None, measured_delta=None, enable=False,
                reason='No target hardware row, launch or qualified reducer. Never substitute the reference price.',
                refuse=['SIA4 unsupported', 'partial K with tail folding', 'one mask across unequal splits',
                        'batch driver 2 or batched serial driver 3', 'auto GSU', 'unmodeled column-start clamp',
                        'unverified sync/helper ABI', 'null GA3 synchronizer', 'work stealing'],
                evidence=dict(path=str(OUTPUT.relative_to(ROOT)), sha256=sha(OUTPUT.read_bytes()),
                              procedure='tools/gfx1201_10/closure.py:report; slices.py:index_checks; host.cpp:main'))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    publish(OUTPUT, encode(report()), args.write)
    publish(EDIT, encode(record()), args.write)
