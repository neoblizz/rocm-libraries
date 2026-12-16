#!/usr/bin/env python3
"""Usage: codex_review_blocks.py ~/pt-data/uso-column-mode [--detail]

Audit four mirrored repeats in each of the three column-mode
experiments. Match adaptive results to the original bench output before
any filtering; keep slot deletion and complete-block exclusion separate.
Optional report_{ab_heur,ab_pin,optb_ab}.csv files are uso_col_report.py
outputs at CV <= .20 for cross-checking the original reduction.
"""

import argparse
from collections import Counter
import math
from pathlib import Path
import re
from statistics import mean, median, stdev

from codex_review_column import KEY, OPT_B, SHAPES_COL, SPLITS, design, read
from codex_review_evidence import RESULTS, geo, groups, table
from codex_review_fp8 import require


ARMS = {'ab_heur': ['base', 'col', 'uso1'], 'ab_pin': ['base', 'col', 'uso1', 'map0'],
        'optb_ab': list(SPLITS)}
CHECKS = {('llama3-8b-gateup', '128', '10660'), ('llama3-70b-gateup', '512', '10555'),
          ('llama3-8b-q', '512', '10555')}
METRICS = ('mean_us', 'min_us', 'us')


def validate_block(key, rows, log, arms):
    shape, tokens, pin, rep = key
    height, depth = map(str, SHAPES_COL[shape])
    title = f'cell {shape}' + ('' if pin == '729' else f' t={tokens} si={pin}') + f' rep={rep}'
    require(log.startswith(title + '\n'), title)
    order = arms + arms[::-1] + ['nA', 'nB']
    require([row['slot'] for row in rows] == order, (key, 'slots'))
    require([row['arm'] for row in rows] == order[:-2] + ['base', 'base'], (key, 'arm'))
    entries = re.findall(r'^\[0\]:(.*)\n    (.*)$', log, re.M)
    require(len(entries) == log.count('Is supported 1 / Total solutions: 1') == len(order), key)
    require(log.count('Measure 150ms (max 800ms)') == len(order), key)
    for row, (header, values) in zip(rows, entries):
        record = dict(zip(header.split(','), values.split(','), strict=True))
        require((row['N_out'], row['K'], row['dtype']) == (height, depth, 'f16_r'), key)
        expected = dict(transA='T', transB='N', m=height, n=tokens, k=depth, batch_count='1', grouped_gemm='0',
                        alpha='1', beta='0', lda=depth, ldb=depth, ldc=height, ldd=height,
                        a_type='f16_r', b_type='f16_r', c_type='f16_r', d_type='f16_r', compute_type='f32_r',
                        stride_a=str(int(height) * int(depth)), stride_b=str(int(tokens) * int(depth)),
                        stride_c=str(int(height) * int(tokens)), stride_d=str(int(height) * int(tokens)),
                        activation_type='none', bias_vector='0', use_gpu_timer='0', rotating_buffer='0', flush='0')
        require(expected.items() <= record.items(), (key, 'bench problem'))
        require(record.get('splitK') == ('8' if row['arm'] == 'b8rt' else None), (key, 'splitK'))
        require(all(record[name] == row[name] for name in ('mean_us', 'min_us', 'cv', 'status')), (key, row['slot']))
        row['us'] = record['us']
        require(0 < float(row['min_us']) <= float(row['mean_us']) < math.inf and
                float(row['min_us']) <= float(row['us']) < math.inf and
                0 <= float(row['cv']) < math.inf and row['status'] in ('converged', 'noisy', 'stable'), key)
        require(int(record['hot_iters']) == int(record['batch']) * int(record['samples']) > 0, key)


def load(root, name):
    expected = OPT_B if name == 'optb_ab' else design(name == 'ab_pin')
    rows = read(root / f'uso_col_{name}.csv')
    blocks = groups(rows, *KEY, 'rep')
    require(set(blocks) == {cell + (str(rep),) for cell in expected for rep in range(1, 5)}, name)
    raw = (root / f'uso_col_{name}.raw.log').read_text()
    sections = re.split(r'(?m)(?=^cell )', raw)
    require(len(sections) == len(blocks) + 1 and not sections[0], name)
    for (key, frame), log in zip(blocks.items(), sections[1:]):
        validate_block(key, frame, log, ARMS[name])
    print(name, len(rows), 'slots', Counter(row['status'] for row in rows),
          'CV > .20', Counter(row['slot'] for row in rows if float(row['cv']) > .20))
    return blocks


def reduce_block(key, frame, arms, rule):
    cutoff = {'all': math.inf, 'strict': .20, 'slot20': .20, 'slot05': .05}[rule]
    usable = [row for row in frame if float(row['cv']) <= cutoff]
    strict = len(usable) == len(frame) and all(row['status'] == 'converged' for row in frame)
    if rule == 'strict' and not strict:
        return None
    slots = {slot: rows for (slot,), rows in groups(usable, 'slot').items()}
    if not set(arms) <= slots.keys():
        return None
    out = dict(zip((*KEY, 'rep'), key))
    out.update(strict=int(strict), whole=int(len(usable) == len(frame)),
               singles=sum(len(slots[arm]) == 1 for arm in arms), null_pct=None)
    for metric, field in zip(METRICS, ('mean', 'min', 'median'), strict=True):
        times = {slot: median(float(row[metric]) for row in rows) for slot, rows in slots.items()}
        base = times['base']
        out['base_' + metric] = base
        if metric == 'mean_us' and 'nB' in times and 'nA' in times:
            out['null_pct'] = 100 * (times['nB'] - times['nA']) / base
        for arm in arms[1:]:
            out[f'{arm}_{field}_pct'] = 100 * (times[arm] / base - 1)
        if 'map0' in arms:
            out[f'control_{field}_pct'] = 100 * (times['col'] / times['map0'] - 1)
            out[f'col_uso1_{field}_pct'] = 100 * (times['col'] / times['uso1'] - 1)
        if 'b8rt' in arms:
            out[f'control_{field}_pct'] = 100 * (times['b8rt'] / times['b8'] - 1)
            for arm in ('b4', 'b8', 'b16'):
                out[f'{arm}_uso1_{field}_pct'] = 100 * (times[arm] / times['uso1'] - 1)
    return out


def compare(records, path):
    expected = groups(records, *KEY, 'rep')
    actual = groups(read(path), *KEY, 'rep')
    require(set(actual) == set(expected), path.name)
    for key, entries in actual.items():
        record, = entries
        source, = expected[key]
        for field, value in record.items():
            if field not in (*KEY, 'rep'):
                require((value == '' and source[field] is None) or
                        (value != '' and float(value) == round(source[field], 3)), (key, field))
    print('matched', path.name, len(actual))


def pricing(rows, arm):
    means = [row[f'{arm}_mean_pct'] for row in rows]
    minima = [row[f'{arm}_min_pct'] for row in rows]
    medians = [row[f'{arm}_median_pct'] for row in rows]
    by_cell = groups(rows, *KEY)
    equal = geo(median(row[f'{arm}_mean_pct'] for row in group) for group in by_cell.values())
    agree = sum(avg * low > 0 for avg, low in zip(means, minima))
    return (f'{arm} {geo(means):+.3f}/{geo(minima):+.3f}/{geo(medians):+.3f} '
            f'cell {equal:+.3f} sign {agree}/{len(rows)}')


def pairwise_splits(blocks, cutoff):
    """Compare two arms even if an unrelated arm loses both slots."""
    by_shape = groups([row for frame in blocks.values() for row in frame], 'shape')
    for (shape,), sample in by_shape.items():
        times = groups([row for row in sample if float(row['cv']) <= cutoff], 'slot')
        print(shape, 'CV limit', cutoff, 'median slot means',
              *(f"{arm}={median(float(row['mean_us']) for row in times[arm,]):.2f}" for arm in SPLITS))
        for arm in ('b4', 'b8', 'b16', 'b8rt'):
            reference = 'b8' if arm == 'b8rt' else 'uso1'
            deltas = []
            for frame in groups(sample, 'rep').values():
                usable = groups([row for row in frame if float(row['cv']) <= cutoff], 'slot')
                if usable[arm,] and usable[reference,]:
                    left, right = (median(float(row['mean_us']) for row in usable[slot,])
                                   for slot in (arm, reference))
                    deltas.append(100 * (left / right - 1))
            print('pairwise', arm, '/', reference, 'n, arithmetic mean', len(deltas), round(mean(deltas), 3))


def reuse_flags(records):
    """Evaluate the original 64 MiB footprint warning on the probed arguments."""
    rows = table('3945be3aaaf', RESULTS + 'uso_col_args_pin_gfx1201.csv')
    args = groups([row for row in rows if row['arm'] == 'base'], *KEY)
    require(args.keys() == design(True), 'pin arguments')
    cells = groups(records, *KEY)
    for key, frame in sorted(args.items()):
        row, = frame
        height, depth = SHAPES_COL[row['shape']]
        tokens = int(row['tokens'])
        tile_m, tile_n, unroll = map(int, row['kernel_mt'].removeprefix('MT').split('x'))
        stagger = int(row['StaggerU'])
        require(row['internalArg0'] == '0x22200001' and depth // unroll >= stagger << int(row['strideShift']), key)
        before = min(stagger, math.ceil(tokens / tile_n))
        after = min(stagger, math.ceil(height / tile_m))
        inflated = 2 * depth * tokens * after / 2**20
        print('reuse', '/'.join(key), 'S', before, after, 'MiB', inflated,
              'flag', after > before and inflated > 64, pricing(cells[key], 'col') if cells[key] else 'excluded')


def describe(name, rule, records, arms, detail):
    cells = groups(records, *KEY)
    nulls = [row['null_pct'] for row in records if row['null_pct'] is not None]
    floor = median(abs(value) for value in nulls)
    print(name, rule, 'blocks/cells/singleton arms', len(records), len(cells),
          sum(row['singles'] for row in records), 'null n/medabs/SD', len(nulls),
          round(floor, 3), round(stdev(nulls), 3))
    tests = arms[1:] + (['control'] if name != 'ab_heur' else [])
    if name == 'ab_pin':
        tests.append('col_uso1')
    for label, selected in [('both', records), *groups(records, 'tokens').items()]:
        if label != 'both' and name == 'optb_ab':
            continue
        print(label, *(pricing(selected, test) for test in tests), sep='; ')
    if 'col' in arms:
        excluded = sorted(design(name == 'ab_pin') - cells.keys())
        print('excluded cells', excluded)
        small = diagnostic = 0
        for entries in cells.values():
            means = [row['col_mean_pct'] for row in entries]
            twice_se = 2 * stdev(means) / math.sqrt(len(means)) if len(means) > 1 else 0
            small += abs(geo(means)) <= floor
            diagnostic += abs(geo(means)) <= max(floor, twice_se)
        print('COL absolute GM within floor, diagnostic, total cells:', small, diagnostic, len(cells))
    for key, entries in sorted(cells.items()):
        if name != 'optb_ab' and key not in CHECKS and not detail:
            continue
        print('/'.join(key), 'reps', ''.join(row['rep'] for row in entries),
              *(pricing(entries, test) for test in tests), sep='; ')
        if name == 'optb_ab':
            print('vs uso1 paired arithmetic mean', *(round(mean(row[f'{arm}_uso1_mean_pct'] for row in entries), 3)
                                                      for arm in ('b4', 'b8', 'b16')))
            print('control per rep', *(round(row['control_mean_pct'], 3) for row in entries))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    parser.add_argument('--detail', action='store_true')
    args = parser.parse_args()
    print('GM % of slot means/minima/medians; cell = equal-cell GM of median repeat deltas of means;',
          'sign = repeats agreeing in mean/min sign')
    for name, arms in ARMS.items():
        blocks = load(args.root, name)
        if name == 'optb_ab':
            for cutoff in (.05, .20):
                pairwise_splits(blocks, cutoff)
        for rule in ('all', 'strict', 'slot20', 'slot05'):
            records = [record for key, frame in blocks.items()
                       if (record := reduce_block(key, frame, arms, rule)) is not None]
            report = args.root / f'report_{name}.csv'
            if rule == 'slot20' and report.exists():
                compare(records, report)
            if rule == 'slot20' and name == 'ab_pin':
                reuse_flags(records)
            describe(name, rule, records, arms, args.detail)


if __name__ == '__main__':
    main()
