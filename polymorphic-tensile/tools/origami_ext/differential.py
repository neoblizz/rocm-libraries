#!/usr/bin/env python3
"""Usage: PYTHONPATH=.../py python3 -B polymorphic-tensile/tools/origami_ext/differential.py"""

from collections import OrderedDict
from itertools import product
from pathlib import Path
import subprocess
import sys
import types

import origami as api

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import graph_core as core


def oracle():
    path = '14d6cfabe01:polymorphic-tensile/tools/graph_reuse/spread_reuse.py'
    source = subprocess.check_output(['git', 'show', path])
    reference = types.ModuleType('spread_reuse')
    reference.__file__ = path
    exec(compile(source, path, 'exec'), reference.__dict__)
    return reference


def replay(reference, cell, window):
    levels = []

    class Observed(OrderedDict):
        def __init__(self):
            super().__init__()
            self.counts = {'A': [0, 0], 'B': [0, 0]}
            levels.append(self.counts)

        def __contains__(self, key):
            present = super().__contains__(key)
            self.counts[key[0]][int(present)] += 1
            return present

    reference.OrderedDict = Observed
    reference._MEMO.clear()
    totals = reference.replay_py(cell, window)
    rates = tuple(1 - misses / (hits + misses) if hits + misses else 0
                  for counts in levels for misses, hits in counts.values())
    return (totals['l2'], totals['mall'], totals['dram']), rates


def check():
    reference = oracle()
    hardware = api.get_hardware_for_arch(api.architecture_t.gfx1201, 64, 131072, 524288, 8 << 20, 2970000)
    mapping = api.workgroup_mapping_t()
    mapping.wgmxcc = 1
    count, changed = 0, 0
    for shape, split, occupancy in product(
            [(2048, 1280, 4096, 128, 128, 32, 8, 1, 8, 1),
             (4096, 512, 8192, 128, 64, 64, 16, 0, 1, 0),
             (2048, 1024, 4096, 128, 256, 32, 0, 0, 3, 0)],
            [(1, 0, 0), (2, 0, 0), (2, 1, 1), (3, 1, 0)], [1, 2]):
        fields = ('M', 'N', 'K', 'MT0', 'MT1', 'DU', 'SU', 'mapping', 'WGM', 'shift')
        parts, coalesced, rr = split
        requested = dict(zip(fields, shape), arch='gfx1201', dtype='f16', dtypeB='f16', transA='T',
                         transB='N', batch=1, GSU=parts, GA=2, GSUC=coalesced, GSUWGMRR=rr)
        cell, _, refused = core.apply_edit(requested, [])
        if refused:
            raise ValueError(refused)
        problem = api.problem_t()
        problem.size = api.dim3_t(*shape[:3])
        problem.batch = 1
        problem.a_transpose, problem.b_transpose = api.transpose_t.T, api.transpose_t.N
        problem.a_dtype = problem.b_dtype = problem.mi_dtype = api.data_type_t.Half
        problem.c_dtype = problem.d_dtype = api.data_type_t.Half
        config = api.config_t()
        config.mt, config.mi = api.dim3_t(*shape[3:6]), api.dim3_t(16, 16, 16)
        config.cache_hints_d, config.stream_k, config.occupancy = 4, 0, occupancy
        config.tensile().global_split_u_coalesced = bool(coalesced)
        config.tensile().global_split_u_wgm_round_robin = bool(rr)
        options = api.mechanisms_t()
        options.reuse, options.mall_bytes, options.parts = True, 64 << 20, parts
        mapping.wgm = cell['WGM']
        options.mapping = mapping
        stagger = api.staggerU_t()
        stagger.staggerU = core.mechanism_state(cell)['SU_eff']
        stagger.staggerUMapping, stagger.staggerUStrideShift = cell['mapping'], cell['shift']
        options.stagger = stagger
        expected_window = 32 * occupancy
        for override in (0, 2 * expected_window):
            options.resident_workers = override
            got = api.estimate_with_mechanisms(problem, hardware, config, options)
            totals = (got.l2_read_bytes - got.l2_miss_bytes,
                      got.mall_read_bytes - got.dram_read_bytes, got.dram_read_bytes)
            expected = replay(reference, cell, override or expected_window)
            if got.resident_workers != min(got.grid, override or expected_window) or (totals, got.hits) != expected:
                raise ValueError((requested, override, got.resident_workers, totals, got.hits, expected))
            if not override:
                primary = totals
            else:
                changed += totals != primary
            count += 1
            options.sliding = True
            shifted = api.estimate_with_mechanisms(problem, hardware, config, options)
            if shifted.l2_read_bytes != got.l2_read_bytes:
                raise ValueError('sliding replacement loses issued bytes')
            options.sliding = False
    print(f'{count} exact cold byte and per-operand rate replays; {changed}/{count // 2} window changes')


if __name__ == '__main__':
    check()
