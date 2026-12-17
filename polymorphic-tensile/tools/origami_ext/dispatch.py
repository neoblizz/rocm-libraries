#!/usr/bin/env python3
"""Usage: PYTHONPATH=.../model/py python3 -B dispatch.py [--capture INPUTS] [--freeze]"""

import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

import phase
import strided

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'graph/origami'
PINS = OUT / 'counter-pins.json'
PLAN = OUT / 'counter-plan.json'
EDIT = ROOT / 'graph/edits/codex-origami-ext-counters.json'
ADAPTER = '11dcdbbaeb1'
MODEL = '371a329f7b6'
CONSTANTS = '72b4131eacc'
CASES = {
    '942a': {12: ['inc', 'sk3', 'sk4', 'sk4_ws'], 3: ['sk4', 'sk4_ws']},
    '942b': {22: ['inc', 'clamp', 'slab']},
    '950': {9: ['inc', 'clamp', 'slab', 'sk4', 'sk4_ws'],
            11: ['inc', 'sk3', 'sk4', 'sk4_ws'], 30: ['inc', 'sk3']},
}
sys.path[:0] = [str(ROOT / 'tools'), str(ROOT / 'bench/remote')]
import graph_core as core
import fe3_xcc as xcc


def require(condition, message):
    if not condition:
        raise ValueError(message)


def git(*args):
    return subprocess.check_output(['git', *args], cwd=ROOT.parent)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def encode(value):
    return (json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + '\n').encode('ascii')


def capture(source):
    records, images = {}, {}
    for run, cases in CASES.items():
        arch = 'gfx' + run[:3]
        cells = (source / f'cells{run[:3]}.txt').read_text().splitlines()
        hashes = (source / f'paths{run[:3]}.txt').read_text().splitlines()
        images[arch] = {name: next(line.split()[0] for line in hashes if line.endswith('/' + name))
                        for name in ('hipblaslt-bench', 'libhipblaslt.so')}
        for num, arms in cases.items():
            meta, bad = xcc.load_meta(source / f'meta{run}.csv', str(num))
            require(not bad and not meta['env'] and meta['status'] == 'measured', (run, num, bad))
            args, = [line.split('|')[1] for line in cells if line.startswith(f'{num}|')]
            record = dict(args=args, common=meta['common'], incumbent=meta['inc_uid'], pins={}, arms=arms)
            for arm in dict.fromkeys(['inc', *arms]):
                if arm in ('clamp', 'slab'):
                    continue
                pin, bad = xcc.pin_of(meta, arm)
                require(not bad, bad)
                pin['name'] = meta[f'{arm}_kernel']
                if arm != 'inc':
                    for field in ('reduction', 'skSplit', 'isDynamic', 'dpOnly', 'numQueues'):
                        pin[field] = meta.get(f'{arm}_{field}', '')
                record['pins'][arm] = pin
            records[f'{arch}:{num}'] = record
    return dict(images=images, records=records)


def checked_binding():
    require(not any(name.startswith(('ORIGAMI_', 'ANALYTICAL_GEMM_')) for name in os.environ),
            'inherited model overrides')
    import origami as api
    from origami import _pyorigami
    library = Path(_pyorigami.__file__).resolve()
    root = library.parents[2]
    trees = [git('rev-parse', f'{MODEL}:{name}').decode().strip()
             for name in ('shared/origami', 'bindings/python/rocm-origami')]
    require(library.parent == root / 'py/origami' and (root / 'trees').read_text().splitlines() == trees,
            'wrong build or source trees')
    artifacts = set(library.parent.glob('*.py')) | {library}
    for line in (root / 'artifacts.sha256').read_text().splitlines():
        digest, name = line.split('  ')
        path = root / 'py' / name
        require(path in artifacts and sha(path.read_bytes()) == digest, 'unverified native artifact')
        artifacts.remove(path)
    require(not artifacts, 'incomplete artifact manifest')
    return api, trees


def native(api, spec):
    hardware = api.get_hardware_for_arch(getattr(api.architecture_t, spec['arch']), **spec['hardware'])
    problem, config = api.problem_t(), api.config_t()
    config.prediction_mode = api.prediction_modes_t.estimation
    config.grid_selection = api.grid_selection_t.k_split_aware
    for obj, fields in ((problem, 'problem'), (config, 'config'), (config.tensile(), 'tensile')):
        for name, value in spec[fields].items():
            if name.endswith('_dtype'):
                value = getattr(api.data_type_t, value)
            if name.endswith('_transpose'):
                value = getattr(api.transpose_t, value)
            if name in ('size', 'mt', 'mi', 'cluster_dim'):
                value = api.dim3_t(*value)
            if name in ('buffer_load', 'buffer_store'):
                require(value is True, 'unsupported unbuffered path')
            else:
                setattr(obj, name, value)
    return problem, hardware, config


def env_and_edit(arm, pin, original):
    if arm == 'inc':
        return {}, ''
    if arm in ('clamp', 'slab'):
        env, edit = {'TENSILE_DISABLE_STAGGERU': '1'}, 'remove_node(StaggerU)'
        if arm == 'slab':
            width = 1 if original['WGM'] == 8 else 8
            env['TENSILE_FIXED_WGM'] = str(width)
            edit += f';set(WorkGroupMapping={width})'
        return env, edit
    if arm == 'sk3':
        return {}, 'add_node(StreamK)'
    parts = int(pin['totalItems']) // int(pin['tiles'])
    edit = f"add_node(StreamK,WA=queue,grid={pin['final']},parts={parts})"
    return {}, edit + (';add_node(WorkQueueStealing)' if arm == 'sk4_ws' else '')


def predict(api, backend, constants, original, kernel, record, arm, xcc_count=1):
    size = kernel['size']
    pin_name = arm if arm in record['pins'] else 'inc'
    pin = record['pins'][pin_name]
    environment, edit = env_and_edit(arm, pin, original)
    cell, trace, refused = core.apply_edit(original, core.parse_edit(edit))
    require(not refused, refused)
    spec = backend.arguments(kernel, cell)
    spec['config']['workspace_size'] = 134217728
    spec['tensile']['workgroup_mapping_xcc'] = xcc_count
    require('_WGMXCC1_' in pin['name'], 'scoped XCC layout changed')
    params = native(api, spec)
    require(backend.valid_cost(api.compute_total_latency(*params)), 'stock rejection')
    mapping = api.workgroup_mapping_t()
    mapping.wgm, mapping.wgmxcc = cell['WGM'], xcc_count
    if xcc_count > 1:
        mapping.wgmxccchunk = spec['hardware']['N_CU'] // xcc_count
    stagger = api.staggerU_t()
    stagger.staggerU = backend.resolved_stagger(cell)
    stagger.staggerUMapping, stagger.staggerUStrideShift = cell['mapping'], cell['shift']
    options = api.mechanisms_t()
    options.mapping, options.stagger = mapping, stagger
    options.reuse = options.camping = options.fixup = options.stealing = True
    options.mall_bytes = constants['devices'][cell['arch']]['mall_bytes']
    queue = constants['queue']
    options.ticket_cycles = queue['ticket_round_us'] * queue['reference_clock_ghz'] * 1000 / queue['workers_per_queue']
    want, bad = xcc.requested(record['args'].split())
    tiles = xcc.tiles_of(pin['symbol'], want)
    require(not bad and tiles and all(int(want[key]) == cell[key.upper()] for key in ('m', 'n', 'k')),
            'wrong problem')
    require(f"_MT{cell['MT0']}x{cell['MT1']}x{cell['DU']}_" in pin['symbol'], 'incumbent tile differs')
    stream = pin_name != 'inc'
    dynamic = stream and pin['isDynamic'] == 'yes'
    parallel = pin['reduction'] == 'parallel(DP)' if stream else cell['GSU'] > 1
    if stream:
        require(pin['tiles'] == str(tiles) and pin['dpOnly'] == 'no', 'bad SK decomposition')
        require(dynamic == (pin['effective'] == 'DynamicWorkQueue') == (arm != 'sk3'), 'wrong path')
        require(pin['reduction'] in ('parallel(DP)', 'tree'), 'unsupported reduction')
        if dynamic:
            require(int(pin['totalItems']) == cell['sk_parts'] * tiles, 'mixed queue')
            options.queues = int(pin['numQueues'])
        options.sk_tiles = tiles if parallel else int(pin['skTiles'])
    options.parts = cell['sk_parts'] if dynamic else 1 if stream else cell['GSU']
    options.grid = int(pin['final']) if stream else tiles * options.parts
    options.reduction = api.reduction_t.Parallel if parallel else api.reduction_t.Tree
    options.dynamic, options.work_stealing = dynamic, arm == 'sk4_ws'
    result = api.estimate_with_mechanisms(*params, options)
    require(backend.valid_cost(result.cycles) and result.grid == options.grid, 'invalid endpoint')
    wave_count = xcc.wg_of(pin['symbol']) // 64
    issued = tiles * cell['MT0'] * cell['MT1'] * cell['K']
    per_instruction = math.prod(size['matrixInstruction'][:4])
    require(issued % per_instruction == 0 and cell['K'] % cell['DU'] == 0, 'unpinned MFMA tail')
    arrivals = result.partial_writes if dynamic else 0
    helper = None
    if parallel:
        vector = 2 if kernel['types']['a'] == 'Double' else 4
        groups = math.ceil(cell['M'] * cell['N'] / (256 * vector))
        helper = dict(wg=256, grid=groups, waves=groups * 4, vw=vector, mfma=0,
                      read_bytes=result.partial_bytes / 2)
    return dict(pin=pin_name, edit=edit, environment=environment, spec_sha256=sha(encode(spec)),
                closure=[edge for edge, _ in trace], grid=result.grid, wg=wave_count * 64, helper=helper,
                packed=dict(wgm=mapping.wgm, xcc=xcc_count, su=cell['SU'], shift=original['shift'],
                            mapping=original['mapping'], gsu=cell['GSU'] if not stream else None),
                effective_su=stagger.staggerU, stock_cycles=result.stock_cycles, cycles=result.cycles,
                predicted=dict(mfma=issued // per_instruction, waves=wave_count * result.grid,
                               mean_wave_ceiling=result.resident_workers * wave_count / spec['hardware']['N_CU'],
                               busy_cycles_sum=result.cycles - 9900 - (3520 if parallel else 0),
                               l2_read_bytes=result.l2_read_bytes, fabric_read_bytes=result.l2_miss_bytes,
                               hbm_read_bytes=result.dram_read_bytes, concentration=result.concentration,
                               l2_hit=1 - result.l2_miss_bytes / result.l2_read_bytes,
                               mall_hit=1 - result.dram_read_bytes / result.mall_read_bytes
                               if result.mall_read_bytes else None,
                               partial_bytes=result.partial_bytes, partial_writes=result.partial_writes,
                               partial_reads=result.partial_reads, ticket_count=result.tickets,
                               arrivals=arrivals, atomics=result.tickets + arrivals,
                               stolen_items=result.stolen_items, fixup_cycles=result.fixup_cycles,
                               queue_cycles=result.queue_cycles))


def forecast(pins, layout=None):
    api, trees = checked_binding()
    constants = json.loads((OUT / 'constants-ext.json').read_bytes())
    require((OUT / 'constants-ext.json').read_bytes() == git('show', f'{CONSTANTS}:polymorphic-tensile/graph/origami/constants-ext.json'), 'constants changed')
    phase.reduce_slots(OUT / 'phase.txt')
    evidence = strided.published()
    for size, key in ((32, 'mall_excess'), (256, 'dram_excess')):
        require(constants['address_phase'][key] == evidence['levels'][size]['admitted'], 'probe mismatch')
    panel_raw = git('show', f'{ADAPTER}:polymorphic-tensile/graph/origami/panel.json')
    panel = json.loads(panel_raw)
    with tempfile.TemporaryDirectory() as directory:
        prefix = Path(directory) / 'polymorphic-tensile'
        for name in ('tools/graph_origami/backend.py', 'tools/graph_origami/panel.py',
                     'tools/graph_origami/evidence.py', 'graph/origami/constants.json'):
            path = prefix / name
            path.parent.mkdir(exist_ok=True, parents=True)
            path.write_bytes(git('show', f'{ADAPTER}:polymorphic-tensile/{name}'))
        sys.path.insert(0, str(prefix / 'tools'))
        from graph_origami import backend
        predictions = {}
        for key, record in pins['records'].items():
            kernel = panel['kernels'][record['incumbent']]
            size = kernel['size']
            cell = next(row['cell'].copy() for row in panel['rows'] if row['uid'] == kernel['uid'])
            cell.update(SU=size['staggerU'], shift=size['staggerStrideShift'], mapping=size['staggerUMapping'],
                        PGR=size['PrefetchGlobalRead'], WGM=size['workGroupMapping'], occupancy=max(1, size['CUOccupancy']),
                        GA=size['globalAccumulation'], GSUC=int(size['globalSplitUCoalesced']),
                        GSUWGMRR=int(size['globalSplitUWorkGroupMappingRoundRobin']), ws_bpe=size['workspaceSizePerElemC'])
            for arm in record['arms']:
                tag = f'{key}:{arm}'
                predictions[tag] = predict(api, backend, constants, cell, kernel, record, arm,
                                           1 if layout is None else layout[tag]['workGroupMappingXCC'])
    return dict(model=MODEL, trees=trees, adapter=ADAPTER, panel_sha256=sha(panel_raw),
                constants=CONSTANTS, pins_sha256=sha(encode(pins)), dispatches=predictions)


def comparisons(plan):
    comparisons = {}
    for target, after in plan['dispatches'].items():
        cell, arm = target.rsplit(':', 1)
        if arm == 'inc':
            continue
        reference = {'slab': 'clamp', 'sk4_ws': 'sk4'}.get(arm, 'inc')
        source = f'{cell}:{reference}'
        if source not in plan['dispatches']:
            continue
        before = plan['dispatches'][source]
        comparisons[target] = dict(before=source, delta_cycles=after['cycles'] - before['cycles'],
                                   latency_pct=100 * (after['cycles'] / before['cycles'] - 1),
                                   busy_pct=100 * (after['predicted']['busy_cycles_sum'] /
                                                   before['predicted']['busy_cycles_sum'] - 1))
    return dict(schema='origami-ext-counters/1', model=MODEL,
                edit_ops=['remove_node(StaggerU)', 'set(WorkGroupMapping) on clamped launch',
                          'add_node(StreamK)', 'add_node(StreamK,WA=queue)', 'add_node(WorkQueueStealing)'],
                nodes=['StaggerU', 'WorkGroupMapping', 'GlobalSplitU', 'WorkAssignment',
                       'StreamK', 'WorkQueueStealing', 'K_START_SPREAD', 'PartialFixup', 'CacheReuse'],
                edges=['StaggerU,WorkGroupMapping -> CacheReuse -> L2/MALL/DRAM service',
                       'StaggerU -> K_START_SPREAD -> phase penalty (excluded on CDNA)',
                       'GlobalSplitU,StreamK -> PartialFixup -> rounds + reduction',
                       'WorkAssignment,WorkQueueStealing -> queue drains -> serialized tickets'],
                regime='FE3 scoped incumbent images only, XCC1, batch 1, 512 MiB rotating; gfx942 and gfx950. These retrospective cells are counter diagnostics, not fresh validation of timing.',
                predicted_delta=dict(path='Trace the named edges on the same incumbent, extended Origami after minus before. Positive is slower. Busy excludes launch overhead.',
                                     plan_sha256=sha(encode(plan)), comparisons=comparisons),
                measured_delta=None, evidence=['graph/origami/counter-plan.json:dispatches',
                                               'graph/origami/counter-pins.json:records',
                                               'tools/origami_ext/dispatch.py:predict,comparisons',
                                               'notes/codex-origami-ext.md:Counter registration'])


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--capture', type=Path, help='outcome-free FE3 metadata, command lines and build hashes')
    parser.add_argument('--freeze', action='store_true')
    args = parser.parse_args()
    inputs = capture(args.capture) if args.capture else json.loads(PINS.read_bytes())
    plan = forecast(inputs)
    if args.freeze:
        require(not any(path.exists() for path in (PLAN, PINS, EDIT)), 'already frozen')
        PINS.write_bytes(encode(inputs))
        PLAN.write_bytes(encode(plan))
        EDIT.write_bytes(encode(comparisons(plan)))
    elif not args.capture:
        require(PINS.read_bytes() == encode(inputs) and PLAN.read_bytes() == encode(plan), 'forecast mismatch')
        published = json.loads(EDIT.read_bytes())
        require(published['predicted_delta'] == comparisons(plan)['predicted_delta'], 'predictions changed')
    for tag, row in plan['dispatches'].items():
        quantities = row['predicted']
        print(tag, row['grid'], round(row['cycles']), quantities['mfma'], quantities['atomics'],
              round(quantities['l2_hit'], 3), round(quantities['fabric_read_bytes']))
