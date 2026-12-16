#!/usr/bin/env python3
"""Usage: codex_review_baselines.py [--pool candidates.csv] (historical score audit, no selection)."""

import argparse
from collections import Counter, defaultdict
from hashlib import sha256
from math import ceil, exp, isclose, isfinite, log
from pathlib import Path
import re
from statistics import correlation, fmean, geometric_mean, median, quantiles
from tempfile import TemporaryDirectory

from codex_review_evidence import RESULTS, groups, table
from codex_review_guard import csv_rows, load
from codex_review_queue import require


BASE = '4c9fb1784e3'
POOL = '505062a9e7e7be2be8871f4e5e5099febf3e1fff749ba02f3ba4fb304c9fddca'
IDENTITY = 'M N K batch transA transB dtype a_type cd_type compute_type'.split()
PINS = {'HHS': '10613', 'BBS': '4192'}


def ranks(values):
    offset, ties = 0, {}
    for value, count in sorted(Counter(values).items()):
        ties[value] = offset + (count + 1) / 2
        offset += count
    return [ties[value] for value in values]


def spearman(pairs):
    return correlation(*(ranks(column) for column in zip(*pairs, strict=True)))


def roof(row):
    name = row['solution_name']
    shape, = re.findall(r'_MT(\d+)x(\d+)x(\d+)_', name)
    prefetch, = re.findall(r'_PGR(\d+)_', name)
    height, width, step = map(int, shape)
    rows, columns, depth = (int(row[field]) for field in ('M', 'N', 'K'))
    require(row['batch'] == '1' and row['arm'] == 'su0' and row['dtype'] in PINS, 'wrong historical frame')
    footprint = 2 * (height + width) * step * (2 if int(prefetch) >= 2 else 1)
    resident = min(4, max(1, 65536 // footprint))
    tiles = ceil(rows / height) * ceil(columns / width)
    compute = 2 * height * width * depth / (1024 * 2.97e9)
    bandwidth = 2 * (height + width) * depth / (640e9 / 64)
    estimate = 1e6 * resident * ceil(tiles / (64 * resident)) * max(compute, bandwidth)
    actual = float(row['us'])
    require(isfinite(actual) and actual > 0, 'not a time')
    return estimate, actual


def historical(path):
    require(sha256(path.read_bytes()).hexdigest() == POOL, 'wrong historical pool')
    entries = groups(csv_rows(path), 'group')
    decisions = {row['entry']: row for row in table(BASE, 'data/graph_edit_uso_gfx1201.csv')
                 if row['incumbent_solution']}
    require({name for name, in entries} == decisions.keys() and len(entries) == 10, 'entry frame')
    absolute, relative, repeated, aliases, within = [], [], 0, 0, []
    with TemporaryDirectory() as directory:
        original = load(Path(directory), BASE, 'tools/graph_edit.py')
        candidates, problems = original.load_pool(path, 'gfx1201')
    for (name,), rows in entries.items():
        decision = decisions[name]
        require(rows[0]['solution_index'] == decision['incumbent_solution'] and len(groups(rows, *IDENTITY)) == 1
                and len(rows) == int(decision['n_applicable']), 'historical anchor')
        repeated += len(rows) - len(groups(rows, 'solution_index'))
        aliases += len(rows) - len(groups(rows, 'solution_name'))
        problem = original.problem_of(problems[name], 'gfx1201')
        pairs = [(original.predict_us(record, problem), record['_us']) for record in candidates[name]]
        for (estimate, actual), (published, observed) in zip(map(roof, rows), pairs, strict=True):
            require(isclose(estimate, published, rel_tol=1e-14) and actual == observed, 'roofline reproduction')
        absolute.extend(pairs)
        within.append(spearman(pairs))
        relative.extend((estimate / pairs[0][0], actual / pairs[0][1]) for estimate, actual in pairs)
    errors = [abs(log(estimate / actual)) for estimate, actual in relative]
    percentiles = quantiles(errors, n=100, method='inclusive')
    print('historical only:', len(absolute), 'records, excess within-problem index/name rows:', repeated, aliases)
    print('rho absolute, ratio, mean and median of within-problem:', *(f'{score:.6f}' for score in
          (spearman(absolute), spearman(relative), fmean(within), median(within))))
    print('median abs log ratio error, factors p50/75/90:', f'{median(errors):.6f}',
          *(f'{exp(percentiles[percent - 1]):.4f}' for percent in (50, 75, 90)))


def pct(rows, metric, test, reference):
    centers = [median(float(row[metric]) for row in rows if row['arm'] == arm) for arm in (test, reference)]
    return 100 * (centers[0] / centers[1] - 1)


def contrast(stage):
    cells = groups(table(BASE, RESULTS + f'graph_edit_{stage}_gfx1201.csv'), 'group')
    axes = [(14336, size) for size in (16, 64, 128, 512, 2048, 8192)] if stage == 'v1' else [
        (depth, size) for depth in (8128, 8192, 14336, 16384) for size in (2048, 4096)]
    expected = {(f'{stage}_K{depth}_N{size}_{dtype}',) for depth, size in axes for dtype in PINS}
    require(cells.keys() == expected, 'wrong cell count')
    order = [('stagger' if position in (0, 3, 4, 7) else 'su0', str(position // 2)) for position in range(8)]
    dropped, complete, disagree = 0, [], []
    deltas = {}
    for (group,), rows in cells.items():
        require([(row['arm'], row['repeat']) for row in rows] == order, 'repeat order')
        require(len(groups(rows, *IDENTITY, 'solution_name')) == 1, 'identity')
        first = rows[0]
        depth, size, dtype = int(first['K']), int(first['N']), first['dtype']
        require(group == f'{stage}_K{depth}_N{size}_{dtype}' and first['M'] == '4096' and first['batch'] == '1'
                and first['transA'] + first['transB'] == 'TN' and '_MT64x64x64_' in first['solution_name'], 'geometry')
        for row in rows:
            env = '' if row['arm'] == 'stagger' else 'TENSILE_DISABLE_STAGGERU=1'
            require(row['solution_index'] == row['solution_index_used'] == PINS[dtype] and row['env'] == env,
                    'pin or intervention')
            require(row['status'] in ('noisy', 'stable', 'converged') and 0 <= float(row['cv']) < float('inf')
                    and 0 < float(row['min_us']) <= float(row['mean_us']) < float('inf'), 'invalid run')
        kept = [row for row in rows if float(row['cv']) <= .20]
        dropped += 8 - len(kept)
        if len(kept) == 8:
            complete.append(group)
        mean, minimum = [pct(kept, metric, 'su0', 'stagger') for metric in ('mean_us', 'min_us')]
        if mean * minimum <= 0:
            disagree.append(group)
        deltas[dtype, depth, size] = mean, minimum
    print(stage, 'rejected rows', dropped, 'intact 4+4', len(complete), 'of', len(cells), 'sign conflicts', disagree)
    for depth, size in axes:
        print(depth, size, 'mean/min HHS, BBS', *(f'{value:+.3f}' for dtype in PINS for value in deltas[dtype, depth, size]))
    return deltas


def calibration():
    samples = table(BASE, RESULTS + 'e2_shapes_gfx1201.csv')
    require(len(samples) == len(groups(samples, 'group')) == 111, 'E2 coverage')
    bins = defaultdict(list)
    for row in samples:
        shorter = min(int(row[field]) for field in ('M', 'N'))
        iterations = int(row['K']) / int(row['MT'].split('x')[2])
        label = 'low' if shorter < 256 else 'transition' if shorter < 1024 else 'long' if iterations > 64 else 'sat'
        require(int(row['effective_SU']) > 0 and row['n_base'] == row['n_su0'] == '2', 'unexpected E2')
        ratio = float(row['ratio'])
        on, off = float(row['base_us']), float(row['su0_us'])
        require(on > 0 and off > 0 and (off - .0005) / (on + .0005) <= ratio + .000005
                and (off + .0005) / (on - .0005) >= ratio - .000005, 'rounded E2 time/ratio')
        bins[label].append(ratio)
    for label, ratios in [('E2', [float(row['ratio']) for row in samples]), *sorted(bins.items())]:
        print(label, len(ratios), 'geomean', round(100 * (geometric_mean(ratios) - 1), 4))
    control = [row for row in table(BASE, RESULTS + 'e3_raw_gfx1201.csv') if row['group'] == 'null_K64']
    require(len(control) == 14 and {row['solution_index_used'] for row in control} == {'10421'}, 'null')
    print('E3 null K64 SU=0/SU=32 mean and min', *(round(pct(control, metric, 'su0', 'su32'), 4)
                                                    for metric in ('mean_us', 'min_us')))
    primary, stress = contrast('v1'), contrast('v1b')
    low = [values[0] for (_, _, size), values in primary.items() if size <= 128]
    print('low median', round(median(low), 4), 'inside [1,29]:', sum(1 <= value <= 29 for value in low), 'of', len(low))
    print('V1/V1b identical problems and pins', sorted(primary.keys() & stress.keys()))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--pool', type=Path)
    args = parser.parse_args()
    if args.pool:
        historical(args.pool)
    calibration()
