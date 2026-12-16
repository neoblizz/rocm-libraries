#!/usr/bin/env python3
"""Usage: codex_review_tierraw.py MAG_REV [--times] [--raw DIR] [--release DIR] — audit split frames offline."""

import argparse
from collections import Counter
from datetime import datetime
from hashlib import sha256
import math
from pathlib import Path

from codex_review_graphrows import Snapshot, exact
from codex_review_library import encoded
from codex_review_mag import dimensions
from codex_review_mag_raw import TYPES, WARN, deployment, match
from codex_review_queue import ceildiv, require
from codex_review_r2pins import metadata
from codex_review_tier3 import ARMS, archive, committed


RAW = Path.home() / 'pt-data/graph-mag/split'
RELEASE = Path.home() / 'pt-build/gfx1201/release'
PROVENANCE = 'PROV bench=9724ecbb04471e2a hipblaslt=f6710f9044e502b8 tlhost=83b9879ee66a53d8 devlib=e7b7c0a19a3442b1'
PROBE_HASH = '014b6e6a8e5d8b67080bb60c32decf74adcd9f7f0679fadf117ae6c6f05f47d2'
TIME_HASH = 'c5ad92c55445cc5411fd6d015ee4bfdb38b553147af095a0ed3a22411ec8f91e'
REFUSED = 'sp-f16-9216x128x12800'
ORDER = ('base', 'uso1', 's2', 's4', 's8', 's8', 's4', 's2', 'uso1', 'base', 'nA', 'nB')
TIMING = ('Adaptive timing: warmup 50ms. Sample 1ms. Measure 150ms (max 800ms). Iters 10 (max unbounded). '
          'Noise threshold 1% (stability 5%, window 32, interval 16).')
ARMS_ALL = {'base': 1, **ARMS}
MAIN = 'TensileLibrary_HH_HH_HA_Bias_SAB_SCD_SAV_UA_Type_HH_HPA_Contraction_l_Alik_Bljk_Cijk_Dijk_gfx1201.co'
POST = 'Cijk_SH_BiasS_HAS_ScaleAB_ScaleCD_ScaleAlphaVec_PostGSU{}_VW4'
SCALES = 'scaleA scaleB scaleC scaleD scaleAlphaVec'.split()
ACTIVATION = 'activation_0 activation_1 activationType'.split()
INTRO = ['hipBLASLt version: 100501', 'hipBLASLt git version: 0fa366b43fb',
         'Query device success: there are 1 devices. (Target device ID is 0)',
         'Device ID 0 : AMD Radeon RX 9070 XT gfx1201 (PCI Chip ID: (not available))',
         'with 17.0 GB memory, max. SCLK 2520 MHz, max. MCLK 1259 MHz, compute capability 12.0',
         'maxGridDimX 2147483647, sharedMemPerBlock 65.5 KB, maxThreadsPerBlock 1024, warpSize 32', '']


def identities(probes, release):
    directory = deployment(release, release / 'clients/hipblaslt-bench', PROVENANCE)
    devices = metadata(directory, {int(row['pin']) for row in probes.values()})
    require(len(devices) == len({item['solutionUid'] for item in devices.values()}) == 4, 'UID frame')
    for probe in probes.values():
        record = devices[int(probe['pin'])]
        state, problem = record['sizeMapping'], record['problemType']
        require(problem['transA'] and not problem['transB'] and all(
            TYPES[problem[name + 'Type']] == 'f16' for name in 'abcd'), 'problem type')
        require(state['globalSplitU'] in (-1, 1) and not state['globalSplitUCoalesced'] and
                state['globalAccumulation'] == 2 and state['ExpertSchedulingMode'] in (0, 2), 'split support')
        exact(probe, pin=record['index'], kernel=record['kernelName'], MT0=state['macroTile'][0],
              MT1=state['macroTile'][1], DU=state['depthU'], PGR=state['PrefetchGlobalRead'], su=state['staggerU'],
              shift=state['staggerStrideShift'], map=state['staggerUMapping'], occupancy=state['CUOccupancy'],
              wgm=state['workGroupMapping'], prov=PROVENANCE, complete=1, why='')
    print('compiled identities', {key: encoded(item['solutionUid']) for key, item in devices.items()})
    return directory, devices


def take(lines, expected, label):
    require([next(lines) for _ in expected] == expected, label)


def header(lines, row, phase, repeat):
    start = ('# cell={cell_id} M={M} N={N} K={K} phase=' + phase + f' rep={repeat} slots=12 '
             'driver=graph_mag_split.sh/1 ts=').format(**row)
    line = next(lines)
    require(line.startswith(start), 'frame header')
    stamp = datetime.fromisoformat(line[len(start):])
    require(stamp.tzinfo and start + stamp.isoformat() == line, 'timestamp')
    match(next(lines), r'BUSY none waited_s=\d+', 'busy check')
    require(next(lines) == PROVENANCE, 'deployment')
    return stamp


def object_path(lines, directory, name):
    tag = 'loaded code object '
    line = next(lines)
    require(line.startswith(tag) and Path(line[len(tag):]).resolve(strict=True) == (directory / name).resolve(strict=True),
            'device object path')


def words(lines, fields):
    offset, pointers = 0, {}
    for name, expected in fields.items():
        size = 8 if expected is None or name == 'bias' or name.startswith(('scale', 'batchOffset')) else 4
        label = f'[{offset}..{offset + size - 1}] {name}: '
        line = next(lines)
        require(line.startswith(label), ('packet field', name))
        raw, printed = match(line[len(label):], rf'((?:[0-9a-f]{{2}} ){{{size}}})\((\S+)\)', name)
        value = int.from_bytes(bytes.fromhex(raw), 'little')
        if expected is None:
            require(value > 0 and printed == hex(value), ('pointer', name))
            pointers[name] = value
        else:
            require(value == expected and printed == ('1' if name == 'alpha' else str(expected)), name)
        offset += size
    return pointers


def geometry(lines, kernel, threads, groups):
    take(lines, ['Kernel ' + kernel, f' l({threads}, 1, 1) x g({groups}, 1, 1) = ({groups * threads}, 1, 1)'], 'launch')


def packet(lines, row, probe, record, arm, directory):
    height, width, depth = dimensions(row, 'MNK')
    split, output = ARMS_ALL[arm], height * width
    state = record['sizeMapping']
    mapping, stagger, shift = (int(probe[field]) if arm == 'base' else 0 for field in ('map', 'su', 'shift'))
    wgm = int(probe['wgm'])
    grid = split * ceildiv(height, int(probe['MT0'])) * ceildiv(width, int(probe['MT1']))
    word = split | (mapping << 29) | (shift << 24) | (stagger << 16)
    take(lines, [f"Running kernel: {probe['kernel']} [MatchingTag: ContractionSolution::MatchingTag::Others]",
                 f"OCCUPANCY: {probe['occupancy']}", f'WGM: {wgm}, WGMXCC: 1, WGMXCCCHUNK: 0, WGMXCCSPLITK: 0',
                 f'StaggerUMapping: {mapping}, StaggerU: {stagger}, StaggerUStrideShift: {shift}',
                 'PureGemmArgBit: 0 (capability 0)'], 'kernel metadata')
    object_path(lines, directory, MAIN)
    geometry(lines, probe['kernel'], math.prod(state['workGroup']), grid)
    fields = dict(gemm_count=1, internalArgs=word, internalArgs1=0x08010000 | wgm, numWorkGroups=grid,
                  size_0=height, size_1=width, size_2=1, size_3=depth, a=None, b=None, strideA1=depth,
                  strideA2=depth * height, strideB1=depth, strideB2=depth * width, alpha=0x3f800000, beta=0)
    if split == 1:
        fields.update(d=None, c=None, strideD1=height, strideD2=output, strideC1=height, strideC2=output)
    else:
        fields.update(ws_d=None, ws_c=None, strideW_D1=height, strideW_D2=output, strideW_C1=height, strideW_C2=output)
    if state['ExpertSchedulingMode'] == 2:
        fields['ESMRuntimeSupported'] = 0
    fields.update(dict.fromkeys(SCALES + ['bias', 'bias_type', 'strideBias'] + ACTIVATION +
                                ['batchOffset' + letter for letter in 'DCAB'], 0))
    pointers = words(lines, fields)
    post, groups = '', 0
    if split > 1:
        post, groups = POST.format(split), ceildiv(output, 4 * 256)
        geometry(lines, post, 256, groups)
        fields = dict(D=None, WS=None, C=None, bias=0) | dict.fromkeys(SCALES, 0)
        fields.update(alpha=0x3f800000, beta=0, **dict.fromkeys(ACTIVATION, 0), strideD1=height, strideD2=output,
                      strideW1=height, strideW2=output, strideC1=height, strideC2=output, strideBias=0, size_0=height,
                      size_1=width, size_2=1, gsu=split, batchMode=0, additionalPaddingPerBatch=0,
                      batchOffsetD=0, batchOffsetC=0)
        pointers.update(words(lines, fields))
        require(pointers['WS'] == pointers['ws_d'] == pointers['ws_c'], 'workspace pointer')
    require(len(set(pointers.values())) == (4 if split == 1 else 5), 'buffer alias')
    schema = dict(triple=f'{mapping}/{stagger}/{shift}', iarg=word, grid=grid, post=post, post_grid=groups)
    exact(probe, **{f'{arm}_{name}': value for name, value in schema.items()})


def result(lines, row, probe, record, arm, check, adaptive=False):
    height, width, depth = dimensions(row, 'MNK')
    split = ARMS_ALL[arm]
    expected = dict(transA='T', transB='N', grouped_gemm=0, batch_count=1, m=height, n=width, k=depth, alpha=1,
                    lda=depth, stride_a=height * depth, beta=0, ldb=depth, stride_b=width * depth, ldc=height,
                    stride_c=height * width, ldd=height, stride_d=height * width, a_type='f16_r', b_type='f16_r',
                    c_type='f16_r', d_type='f16_r', compute_type='f32_r', scaleA=0, scaleB=0, scaleC=0, scaleD=0,
                    amaxD=0, swizzle_a=0, swizzle_b=0, activation_type='none', bias_vector=0, bias_type='f16_r',
                    aux_type='f16_r')
    if split > 1:
        expected['splitK'] = split
    expected.update(rotating_buffer=0, flush=0, use_gpu_timer=0)
    tail = ['hipblaslt-Gflops', 'hipblaslt-GB/s', 'us']
    if check:
        tail.extend(['CPU-Gflops', 'CPU-us', 'norm_error', 'atol', 'rtol'])
    if adaptive:
        tail.extend(['batch', 'samples', 'hot_iters', 'mean_us', 'min_us', 'cv', 'rel_iqr', 'status'])
    labels = [*expected, *tail]
    require(next(lines) == '[0]:' + ','.join(labels), 'result header')
    values = dict(zip(labels, next(lines).strip().split(','), strict=True))
    exact(values, **expected)
    for name in tail[:5 if check else 3]:
        require(math.isfinite(float(values[name])) and float(values[name]) > 0, name)
    if check:
        error = float(values['norm_error'])
        require(0 <= error < .01 and error == float(probe[arm + '_norm_error']), 'norm')
        require(all(float(values[name]) in (1e-6, 1e-5, 1e-4, 1e-3, .01, .1) for name in ('atol', 'rtol')), 'allclose')
    suffix = '' if split == 1 else f' (Custom tuning: GSU: {split})'
    post = '' if split == 1 else '; ' + POST.format(split)
    take(lines, [f"    --Solution index: {record['index']}", '    --Solution UID:   ' + encoded(record['solutionUid']),
                 '    --Solution name:  ' + record['name'] + suffix, '    --kernel name:    ' + record['kernelName'] + post],
         'result identity')
    require(WARN.fullmatch(next(lines)) and next(lines) == 'RC 0', 'slot exit')
    return values


def parse_probe(text, row, probe, directory, record):
    lines = iter(text.splitlines())
    stamp = header(lines, row, 'probe', 0)
    for stage, arms in [('HEUR', ['base']), ('ARGS', ARMS_ALL), ('VERIFY', ARMS_ALL)]:
        for arm in arms:
            take(lines, ['== HEUR' if stage == 'HEUR' else f'== {stage} {arm}', *INTRO], 'probe block')
            if stage == 'ARGS':
                object_path(lines, directory, 'Kernels.so-000-gfx1201.hsaco')
            require(next(lines) == 'Is supported 1 / Total solutions: 1', 'support')
            if stage == 'ARGS':
                packet(lines, row, probe, record, arm, directory)
            result(lines, row, probe, record, arm, stage == 'VERIFY')
            if stage == 'HEUR':
                require(next(lines) == f"PIN idx={record['index']}", 'pin')
    require(list(lines) == ['DONE', 'EXIT 0'], 'probe terminal')
    return stamp


def receipt(files, expected):
    aggregate = sha256()
    for name in sorted(files):
        aggregate.update(sha256(files[name]).digest())
    require(aggregate.hexdigest() == expected, 'raw archive digest')


def probes_checked(freeze, plan, probes, raw, release):
    directory, devices = identities(probes, release)
    files = {path.name: path.read_bytes() for path in raw.glob('probe_sp-*')}
    require(set(files) == {f'probe_{key}.txt' for key in plan}, 'probe files')
    stamps = []
    for key, row in plan.items():
        text, probe = files[f'probe_{key}.txt'].decode('ascii'), probes[key]
        stamps.append(parse_probe(text, row, probe, directory, devices[int(probe['pin'])]))
    receipt(files, PROBE_HASH)
    require(stamps == sorted(set(stamps)) and stamps[-1] < committed(freeze), 'unexpected probe chronology')
    print('pre-freeze us rows 77, verified calls 35, main/post packets 35/21', stamps[0].isoformat(), stamps[-1].isoformat())
    return directory, devices


def sample(values, arm):
    batch, samples, total = (int(values[field]) for field in ('batch', 'samples', 'hot_iters'))
    require(batch > 0 and samples >= 10 and batch * samples == total, 'sample count')
    costs = {name: float(values[name]) for name in ('us', 'mean_us', 'min_us', 'cv', 'rel_iqr')}
    require(all(math.isfinite(value) and value >= 0 for value in costs.values()), 'adaptive cost')
    require(0 < costs['min_us'] <= min(costs['us'], costs['mean_us']), 'impossible sample minimum')
    status = values['status']
    require(status in ('converged', 'stable', 'noisy'), 'status')
    require((status == 'converged') == (costs['cv'] / math.sqrt(samples) < .01), 'convergence')
    operations = 2 * math.prod(dimensions(values, 'mnk'))
    require(math.isclose(operations, float(values['hipblaslt-Gflops']) * 1000 * costs['us'], rel_tol=1e-5),
            'median/throughput units')
    require(costs['mean_us'] * total >= 149998, 'measurement budget')
    return dict(arm=arm, status=status, **costs)


def parse_time(text, row, probe, record, repeat):
    lines = iter(text.splitlines())
    stamp = header(lines, row, 'time', repeat)
    require(next(lines) == f"PIN idx={record['index']}", 'pin')
    calls = []
    for slot, arm in enumerate(ORDER):
        require(next(lines) == f'== SLOT {slot} {arm}', 'arm order')
        if (row['cell_id'], repeat, slot) == (REFUSED, 2, 5):
            require(list(lines) == ['RC 139', 'EXIT 139'], 'unexpected failure record')
            return stamp, calls, False
        take(lines, [*INTRO, TIMING, 'Is supported 1 / Total solutions: 1'], 'benchmark identity')
        mode = 'base' if arm in ('nA', 'nB') else arm
        values = result(lines, row, probe, record, mode, False, True)
        calls.append(sample(values, arm))
    require(list(lines) == ['DONE', 'EXIT 0'], 'timing terminal')
    return stamp, calls, True


def timings(freeze, plan, probes, raw, devices, *, s2=False):
    files = {path.name: path.read_bytes() for path in raw.glob('time_sp-*')}
    require(set(files) == {f'time_{key}_rep{repeat}.txt' for key in plan for repeat in range(4)}, 'repeat files')
    receipt(files, TIME_HASH)
    stamps, all_calls, failures = [], [], []
    valid = {key: [] for key in plan}
    for repeat in range(4):
        for key, row in plan.items():
            text, probe = files[f'time_{key}_rep{repeat}.txt'].decode('ascii'), probes[key]
            stamp, calls, complete = parse_time(text, row, probe, devices[int(probe['pin'])], repeat)
            stamps.append(stamp)
            all_calls.extend(calls)
            if complete:
                valid[key].append(calls)
            else:
                failures.append((key, repeat, len(calls)))
    require(stamps == sorted(set(stamps)) and committed(freeze) < stamps[0], 'timing sequence')
    require(failures == [(REFUSED, 2, 5)] and len(all_calls) == 329, 'incomplete time frame')
    partial = valid.pop(REFUSED)
    require(len(partial) == 3 and all(len(frames) == 4 for frames in valid.values()), 'partial repeat')
    print('timing headers', stamps[0].isoformat(), stamps[-1].isoformat(), 'quarantined', failures)
    for label, calls in [('read', all_calls), ('complete problems', [slot for runs in valid.values() for run in runs
                                                                   for slot in run])]:
        print(label, len(calls), dict(Counter(slot['status'] for slot in calls)),
              'cv > .20', dict(Counter(slot['arm'] for slot in calls if slot['cv'] > .2)))
    if s2:
        valid[REFUSED] = partial
    return valid


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mag')
    parser.add_argument('--raw', type=Path, default=RAW)
    parser.add_argument('--release', type=Path, default=RELEASE)
    parser.add_argument('--times', action='store_true')
    args = parser.parse_args()
    source, _, menu, pinned = archive(Snapshot(args.mag))
    _, selected = probes_checked(source, menu, pinned, args.raw, args.release)
    if args.times:
        timings(source, menu, pinned, args.raw, selected)
