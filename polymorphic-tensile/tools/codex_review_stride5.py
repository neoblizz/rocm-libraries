#!/usr/bin/env python3
"""Usage: codex_review_stride5.py EXT_BUILD [--revision REV] [--witness] — R87–88, no timing."""

import argparse
from hashlib import sha256
import math
from pathlib import Path
import sys

from codex_review_pub4 import git, published
from codex_review_queue import require


INITIAL = 'a7d64584811'


def binding(root, revision):
    trees = [git('rev-parse', f'{revision}:{name}').decode().strip()
             for name in ('shared/origami', 'bindings/python/rocm-origami')]
    require((root / 'trees').read_text().splitlines() == trees, 'wrong extension source')
    artifacts = set()
    for line in (root / 'artifacts.sha256').read_text().splitlines():
        digest, name = line.split('  ')
        path = (root / 'py' / name).resolve(strict=True)
        require(path.parent == root / 'py/origami' and path not in artifacts and
                sha256(path.read_bytes()).hexdigest() == digest, 'binding artifact mismatch')
        artifacts.add(path)
    sys.path.insert(0, str(root / 'py'))
    import origami

    require(Path(origami._pyorigami.__file__).resolve() in artifacts and Path(origami.__file__).resolve() in artifacts,
            'wrong native module')
    return origami


def setup(api):
    hardware = api.get_hardware_for_arch(api.architecture_t.gfx942, N_CU=304, lds_capacity=65536,
                                         rf_capacity=262144, L2_capacity=16777216, compute_clock_khz=2000000)
    problem, config = api.problem_t(), api.config_t()
    problem.size = api.dim3_t(2048, 1152, 4480)
    problem.a_transpose, problem.b_transpose = api.transpose_t.T, api.transpose_t.N
    for field in ('a', 'b', 'c', 'd', 'mi'):
        setattr(problem, field + '_dtype', api.data_type_t.Half)
    config.mt = api.dim3_t(128, 128, 32)
    config.mi = api.dim3_t(16, 16, 16)
    config.stream_k, config.occupancy, config.workgroup_mapping = 0, 2, 8
    config.tensile().global_split_u = 1
    return problem, hardware, config


def sectors(pitch):
    sector = 64
    a_sectors = sum(1 + (2 * row * pitch % sector != 0) for row in range(128))
    return sector * 144 * 140 * (a_sectors + 128)


def order(api, witness):
    problem, hardware, config = setup(api)
    problem.size = api.dim3_t(256, 128, 256)
    config.mt = api.dim3_t(64, 64, 32)
    config.occupancy = 1
    config.tensile().global_split_u = 2
    mapping = api.workgroup_mapping_t()
    mapping.wgm, mapping.wgmxcc = 1, 1
    options = api.mechanisms_t()
    options.reuse, options.mall_bytes, options.parts, options.mapping = True, 256 << 20, 2, mapping
    readings = []
    for rr in (False, True):
        config.tensile().global_split_u_wgm_round_robin = rr
        result = api.estimate_with_mechanisms(problem, hardware, config, options)
        require(result.grid == 16 and result.l2_read_bytes == 8 * 8 * 128 * 32 * 2, 'split demand')
        readings.append(result.l2_miss_bytes / result.l2_read_bytes)
    print('4x2x2 L2 miss fractions RR0/RR1', readings)
    if witness:
        require(readings[0] == readings[1], 'initial RR projection changed')
    else:
        require(readings == [0.75, 1], 'split Y order')


def probe(api, witness):
    args = setup(api)
    options = api.mechanisms_t()
    off = api.estimate_with_mechanisms(*args, options)
    require(off.cycles == off.stock_cycles == api.compute_total_latency(*args) == 189441.61694117647, 'stock mismatch')
    options.reuse = True
    options.mall_bytes = 256 * (1 << 20)
    actual = []
    for pitch in (4480, 4488):
        options.lda = pitch
        result = api.estimate_with_mechanisms(*args, options)
        require(result.grid == 144 and math.isfinite(result.cycles) and 0 < result.cycles < sys.float_info.max,
                'non-price')
        actual.append(result.l2_read_bytes)
        print('LDA', pitch, 'model', result.l2_read_bytes, 'per-row sum', sectors(pitch))
    options.lda = 4472
    try:
        bad = api.estimate_with_mechanisms(*args, options)
    except ValueError:
        accepted = False
    else:
        accepted = 0 < bad.cycles < sys.float_info.max
    print('off', off.cycles, 'accepted sub-K pitch', accepted)
    if witness:
        require(accepted and actual == [sectors(4480)] * 2, 'initial witness changed')
    else:
        require(not accepted and actual == [sectors(4480), sectors(4488)], 'pitch control failed')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('build', type=Path)
    parser.add_argument('--revision', default=INITIAL)
    parser.add_argument('--witness', action='store_true')
    args = parser.parse_args()
    snapshot = published('codex-origami-ext', args.revision)
    require(not args.witness or snapshot.rev.startswith(INITIAL), 'witness only for original release')
    api = binding(args.build.resolve(strict=True), snapshot.rev)
    probe(api, args.witness)
    order(api, args.witness)


if __name__ == '__main__':
    main()
