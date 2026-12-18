"""Usage: [LLVM_SNAPSHOT=dir] tools/cpu11/replay.sh gfx1260 --check|--write. No launch."""

import argparse
import os
from pathlib import Path
import subprocess

import yaml

from cpu11.panels import ARCHIVE, BASE, OUT
from feature_enable import LOGIC_ROOT
from graph_core import apply_edit, arch_of, effective_su, parse_edit, stagger_j, wgm_tile
from graph_origami.evidence import GRAPH, ROOT, encode, git, parse, publish, require, sha, verified


RESULT = OUT / 'gfx1260-mock.json'
EDIT = ROOT / 'graph/edits/codex-cpu11-gfx1260.json'
SERIES = ROOT / 'handoff/origami-gfx1260'
LLVM = '7e97a27c1db257c2e994ca5122b5c7fecd121332'
SOURCES = {
    'llvm/lib/Target/AMDGPU/GCNProcessors.td': '172822170e939475005ceb0ef0df4dd0cd6eebc803c2c1d30bca81b495cd91eb',
    'llvm/lib/Target/AMDGPU/GCNFeatures.td': '60992ddd40ea2ab7a3fe5bcd100198ac5d2115643a91c62d7e83a198e7dd38e9',
    'llvm/lib/Target/AMDGPU/Utils/AMDGPUBaseInfo.cpp': 'f8fe2073fa2a57c1f3db7d07492c565bed64512b7ef9cb27575142fc92de6a01',
    'llvm/include/llvm/TargetParser/AMDGPUTargetParser.h': '7c524629644ffc03106f5f80995169f1b55298f297482792d87fa2dd2a451972',
    'llvm/include/llvm/BinaryFormat/ELF.h': '742593487ba894550ba9c45746db4cb9c37b883e9e9095ed59d86bec921fc98e',
    'llvm/docs/AMDGPUUsage.md': '37a53cbf92485b0ed5766aae4442ac082f5d636ad97b0b48eb067e2bce40b691',
}
PUBLIC = dict(isa=[12, 6, 0], elf_machine=0x60, default_wavefront_size=32, max_addressable_lds_bytes=327680,
              lds_allocation_granule_bytes=2048, lds_encoding_granule_bytes=2048, lds_banks=64,
              vmem_cache_line_bytes=128, addressable_arch_vgprs_wave32=1024, supports_workgroup_clusters=True)
UNKNOWN = ('cu', 'simds_per_cu', 'num_xcd', 'dispatch_xcd', 'memory_clock_ghz', 'clock_ghz', 'peak_tflops',
           'dram_gbs', 'bus_bits', 'mall_mb', 'l2_mb', 'channels', 'granule', 'cu_fill_bytes_per_clk',
           'lds_capacity', 'rf_capacity', 'l1_capacity', 'parallel_mi_cu', 'instruction_latencies',
           'mem1_perf_ratio', 'mem2_perf_ratio', 'mem3_perf_ratio', 'mem_clock_ratio', 'mem_bw_per_wg_coefficients')


def unpriced(graph):
    row = graph['arch']['gfx1260']
    require(all(value is None or value == {} for key, value in row.items() if key not in ('label', 'provenance')),
            'graph acquired hardware constants; revisit refusal')
    try:
        arch_of({'arch': 'gfx1260'})
    except ValueError as error:
        require('no public constants' in str(error), 'unexpected pricing failure')
    else:
        raise ValueError('canonical graph unexpectedly priced gfx1260')
    return dict.fromkeys(UNKNOWN)


def decode(text):
    header, resources, *tiles = [list(map(int, line.split())) for line in text.splitlines()]
    require(header[-1] == 1, 'missing cluster feature')
    actual = dict(zip(PUBLIC, [header[:3], *header[3:-1], True], strict=True))
    require(actual == PUBLIC, 'native descriptor differs from public target')
    require(resources == [4, 229376], 'mock resource arithmetic')
    require(tiles == [list(wgm_tile(index, 5, 11, 8)) for index in range(55)] and
            len(set(map(tuple, tiles))) == 55, 'native traversal, including the short slab')
    return tiles


def invoke(binary, values, expected=0):
    result = subprocess.run([binary], input=' '.join(map(str, values)), text=True, capture_output=True)
    require(result.returncode == expected and not result.stderr, 'native resource/price guard failed')
    if expected:
        require(not result.stdout, 'partial mock result escaped refusal')
    return result.stdout


def phases(cell, tiles):
    require(cell['GSU'] == 1 and cell['K'] % cell['DU'] == 0 and cell['mapping'] == cell['shift'] == 0,
            'not the single-part full-iteration fixture')
    count = effective_su(cell['SU'], 0, cell['K'], cell['DU'], 1, cell['PGR'])
    starts = [stagger_j(*tile, 0, count - 1, 5) for tile in tiles]
    return dict(SU=cell['SU'], SU_eff=count, distinct_starts=sorted(set(starts)),
                start_vector_sha256=sha(encode(starts)), cycles=None, launch_validated=False)


def replay(binary, graph, fixture):
    logic = verified(LOGIC_ROOT / fixture['logic'], BASE)
    require(sha(logic) == fixture['sha256'], 'wrong fixture table')
    doc = yaml.load(logic, Loader=getattr(yaml, 'CSafeLoader', yaml.SafeLoader))
    source = doc[5][fixture['solution_index']]
    require(doc[2] == 'gfx1250' and source['SolutionIndex'] == fixture['solution_index'] and
            source['SolutionUID'] == fixture['uid'], 'incumbent mismatch')
    before, after = (fixture['edits'][key]['proposed'] for key in ('base', 'off'))
    fields = before['derived']
    require(before['assembly'] == after['assembly'] and after['derived'] == dict(fields, StaggerU=0),
            'not the archived single-parameter mock')
    bound = ('MacroTile0', 'MacroTile1', 'DepthU', 'PrefetchGlobalRead', 'StaggerU', 'StaggerUMapping',
             'WavefrontSize', 'WorkGroupMapping', 'WorkGroupMappingXCC', 'GlobalSplitU', 'LocalSplitU')
    require(all(fields[key] == source[key] for key in bound), 'borrowed fixture geometry changed')
    cell = dict(arch='gfx1260', M=1280, N=1408, K=8192, MT0=fields['MacroTile0'], MT1=fields['MacroTile1'],
                DU=fields['DepthU'], PGR=fields['PrefetchGlobalRead'], WGM=fields['WorkGroupMapping'],
                **fixture['edits']['base']['graph']['fields'])
    require((cell['MT0'], cell['MT1'], cell['DU'], cell['WGM']) == (256, 128, 128, 8), 'wrong grid')
    off, _, refused = apply_edit(cell, parse_edit('remove_node(StaggerU)'), graph)
    require(not refused and all(off[key] == value for key, value in fixture['edits']['off']['graph']['fields'].items()),
            'graph closure changed')
    inputs = dict(wave=source['WavefrontSize'], threads=source['NumThreads'], lds=source['LdsNumBytes'],
                  vgprs=before['header_vgpr_count'], wgm=cell['WGM'], xcc_map=source['WorkGroupMappingXCC'])
    tiles = decode(invoke(binary, inputs.values()))
    negatives = [dict(wave=0), dict(wave=64), dict(threads=127), dict(lds=327681), dict(vgprs=1025), dict(xcc_map=2)]
    for mutation in negatives:
        invoke(binary, (inputs | mutation).values(), 2)
    baseline, edited = (phases(arm, tiles) for arm in (cell, off))
    require(baseline['distinct_starts'] == list(range(5)) and edited['distinct_starts'] == [0], 'start closure')
    return dict(source=fixture['logic'], uid=fixture['uid'], index=fixture['solution_index'],
                logic_sha256=fixture['sha256'], borrowed_source_sha256=before['assembly']['sha256'],
                mock_cell=cell, native_inputs=inputs, refused_mutations=negatives, dispatch_sha256=sha(encode(tiles)),
                tiles=len(tiles), waves_per_group=4, rounded_lds_bytes=229376, before=baseline, after=edited)


def record(mock):
    return dict(session='codex-cpu11', edit_ops=['add_node(UnpricedArchitecture,gfx1260)', 'remove_node(StaggerU)'],
                nodes=['CompilerTarget', 'LDSFootprint', 'WavefrontSize', 'WorkGroupMapping', 'StaggerU', 'SU_eff',
                       'K_START_SPREAD', 'HardwareConstants', 'TIME'],
                edges=['CompilerTarget -> LDS and wave feasibility (necessary only)',
                       'WorkGroupMapping -> tile order', 'StaggerU, loop count -> SU_eff -> K_START_SPREAD',
                       'HardwareConstants -> Origami(after) - Origami(before) -> TIME (refused)'],
                regime='gfx1260 compiler descriptor; synthetic grid on borrowed gfx1250 geometry, not a launch',
                compiler_target=PUBLIC, hardware_inputs=mock['unpriced'], predicted_delta=None, measured_delta=None,
                structural_delta=dict(distinct_k_starts=-4, waves_per_group=0, lds_bytes=0), enable=False,
                reason='Missing topology, rates, memory model, instruction costs and target launch proof. Not zero.',
                evidence=dict(path=str(RESULT.relative_to(ROOT)), sha256=sha(encode(mock)), llvm=LLVM,
                              sources='notes/codex-cpu11.md:B1', procedure='tools/cpu11/replay.sh gfx1260 --check'))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('binary', type=Path)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--write', action='store_true')
    mode.add_argument('--check', action='store_true')
    args = parser.parse_args()
    device = Path('/dev/dxg')
    require(os.getenv('HIP_VISIBLE_DEVICES') == '-1' and (not device.exists() or device.samefile('/dev/null')),
            'use tools/cpu11/replay.sh to hide the device')
    if folder := os.getenv('LLVM_SNAPSHOT'):
        for name, digest in SOURCES.items():
            require(sha((Path(folder) / Path(name).name).read_bytes()) == digest, 'wrong source: ' + name)
    graph = parse(verified(GRAPH, BASE))
    closure = verified(ARCHIVE / 'closure.json', BASE)
    data = parse(closure)
    require(data['capabilities']['target'] == PUBLIC['isa'] and
            not data['capabilities']['scheduler']['(12, 6, 0)'], 'revisit borrowed ISA fixture')
    result = dict(base=BASE, origami_tree=git('rev-parse', BASE + ':shared/origami'),
                  patches={path.name: sha(path.read_bytes()) for path in sorted(SERIES.glob('*.patch'))},
                  llvm=LLVM, source_sha256=SOURCES, compiler_target=PUBLIC, unpriced=unpriced(graph),
                  closure_sha256=sha(closure), scope='CPU mock only. No target binary, launch, timing or price.',
                  fixture=replay(args.binary, graph, data['fixtures']['grouped']))
    publish(RESULT, encode(result), args.write)
    publish(EDIT, encode(record(result)), args.write)


if __name__ == '__main__':
    main()
