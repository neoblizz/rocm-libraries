#!/usr/bin/env python3
"""Usage: codex_review_resident5.py EXT_BUILD [EXT_REV] — S2/R93, fixed cold traces, no timing."""

import argparse
from pathlib import Path
import runpy
import sys
from tempfile import TemporaryDirectory

from codex_review_corefolds import load
from codex_review_freeze5 import BASE, PANEL, parse
from codex_review_graphrows import Snapshot
from codex_review_pub4 import ancestor, published
from codex_review_queue import require
from codex_review_stride5 import binding


FIXED = 'ef03f43bc80'
ORACLE = '14d6cfabe01'


def m4(core):
    panel = parse(published('codex-origami', 'c2e60383af6').text(PANEL))
    for case in panel['rows']:
        if case['cohort'] != 'M4':
            continue
        require(case['source_index'] == 10555, 'wrong pin')
        size = panel['kernels'][case['uid']]['size']
        cell = dict(case['cell'], SU=size['staggerU'], mapping=size['staggerUMapping'], shift=size['staggerStrideShift'],
                    PGR=size['PrefetchGlobalRead'], WGM=size['workGroupMapping'], occupancy=size['CUOccupancy'])
        before, _, refused = core.apply_edit(cell, core.parse_edit(case['base']))
        require(not refused and before['mapping'] == 0 and before['occupancy'] == 2, 'wrong closed reference')
        require(all(before[extent] % before[tile] == 0 for extent, tile in (
            ('M', 'MT0'), ('N', 'MT1'), ('K', 'DU'))), 'full tile control')
        yield case['id'], before


def native(api, core, cell, override):
    hardware = api.get_hardware_for_arch(api.architecture_t.gfx1201, 64, 131072, 524288, 8 << 20, 2970000)
    require(hardware.num_l2_domains() == 1 and hardware.l2_domain_capacity() == 8 << 20, 'wrong cache')
    problem, config = api.problem_t(), api.config_t()
    problem.size = api.dim3_t(cell['M'], cell['N'], cell['K'])
    problem.a_transpose, problem.b_transpose = api.transpose_t.T, api.transpose_t.N
    for field in ('a', 'b', 'c', 'd', 'mi'):
        setattr(problem, field + '_dtype', api.data_type_t.Half)
    config.mt = api.dim3_t(cell['MT0'], cell['MT1'], cell['DU'])
    config.mi = api.dim3_t(16, 16, 16)
    config.stream_k, config.occupancy = 0, cell['occupancy']
    config.cache_hints_a, config.cache_hints_b, config.cache_hints_d = 0, 0, 4
    config.tensile().prefetch_global_read = cell['PGR']
    config.tensile().global_split_u = 1
    mapping, stagger = api.workgroup_mapping_t(), api.staggerU_t()
    mapping.wgm, mapping.wgmxcc = cell['WGM'], 1
    stagger.staggerU = core.mechanism_state(cell)['SU_eff']
    stagger.staggerUMapping, stagger.staggerUStrideShift = cell['mapping'], cell['shift']
    options = api.mechanisms_t()
    options.reuse, options.mall_bytes, options.warm = True, 64 << 20, False
    options.mapping, options.stagger = mapping, stagger
    options.resident_workers = override
    result = api.estimate_with_mechanisms(problem, hardware, config, options)
    require(result.grid > 0 and result.resident_workers == min(result.grid, override or 64), 'wrong cohort')
    require(result.mall_read_bytes == result.l2_miss_bytes, 'unexpected bypass')
    return result.l2_read_bytes, result.l2_miss_bytes, result.dram_read_bytes


def audit(api, core, replay):
    contrast = 0
    for name, cell in m4(core):
        summary = []
        for window, capacity in [(64, 8), (128, 8), (64, 4)]:
            counts = replay(cell, window, capacity << 20, 64 << 20)
            misses = counts['mall'] + counts['dram']
            summary.append(misses / counts['distinct'])
            if capacity == 8:
                triple = native(api, core, cell, 0 if window == 64 else window)
                require(triple == (counts['l2'] + misses, misses, counts['dram']), (name, window, triple, counts))
        print(name, 'miss/distinct: 64 at 8, 128 at 8, 64 at 4', *summary)
        contrast += int(summary[1] != summary[2])
    require(contrast, 'negative control did not distinguish windows from capacities')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('build', type=Path)
    parser.add_argument('revision', nargs='?', default=FIXED)
    args = parser.parse_args()
    target = published('codex-origami-ext', args.revision)
    require(ancestor('371a329f7b6', target.rev), 'missing S2 correction')
    oracle = published('graph-reuse', ORACLE)
    library = binding(args.build.resolve(strict=True), target.rev)
    with TemporaryDirectory() as tmp, load(Snapshot(BASE)) as model:
        root = Path(tmp)
        for name in ('spread_reuse.py', 'replay.cpp'):
            (root / name).write_text(oracle.text('tools/graph_reuse/' + name))
        run = runpy.run_path(str(root / 'spread_reuse.py'))['replay']
        run.__globals__['CACHE'] = tmp
        require(sys.modules['graph_core'] is model, 'wrong graph module')
        audit(library, model, run)
