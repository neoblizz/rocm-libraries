#!/usr/bin/env python3
"""Usage: codex_review_policy.py TIMING [--reported COMMIT:CSV] [--colmode DIR] [--gatepins DIR]

Check the frozen panel, not a glob of whichever cells survived. The optional
CSV path is relative to polymorphic-tensile/. All deltas are percentages.
Use --row-mode 0 and/or --row-mode 1 with --gatepins for the correction logs;
--reported-rows REV also checks every field of the corresponding published CSVs.
"""

import argparse
from collections import Counter
from itertools import combinations, combinations_with_replacement
import math
from pathlib import Path
import re
from statistics import mean, median, stdev
from typing import NamedTuple

from codex_review_evidence import geo, groups, table
from codex_review_fp8 import BANDS, DTYPES, FORECAST, SHAPES, filename, read_probe, require


ORDER = 'OFF ON POL NUL NUL POL ON OFF'.split()
ROUNDS = 15


def parse(root, row, baseline=None):
    name = filename(row, 'time')
    lines = (root / name).read_text().splitlines()
    require(lines[-1] == 'DONE' and lines.count('DONE') == 1, name)
    meta = dict(item.split('=', 1) for item in lines[0].split()[1:])
    require(all(meta[field] == row[field] for field in ['shape', 'N_out', 'K', 'tokens', 'pol']), name)
    require(f"{meta['a']}/{meta['b']}->{meta['d']}" == row['stratum'], name)
    require(f"POLICY mt_n_min=16 N={row['tokens']} pol={row['pol']}" in lines, name)
    require('SUPPORTED off=0 on=0 pol=0 nul=0' in lines, name)
    require(f"HEUR off={row['pin']} on={row['pin']} same=1" in lines, name)
    pin, = [line for line in lines if line.startswith('PIN ')]
    column = baseline is not None
    if column:
        require(meta['colmode'] == '2' and meta['pin'] == row['pin'], name)
    kernel = read_probe(baseline or root, row)
    require(pin.startswith(f"PIN idx={row['pin']} ") and pin.endswith('name=' + kernel), name)
    checks = [line for line in lines if line.startswith('VALID ')]
    require(len(checks) == 2 + column and all(line.startswith(f'VALID uso={mode} ') and line.endswith(' pass=1')
                                              for mode, line in enumerate(checks)), name)
    order = [label.replace('POL', 'COL') for label in ORDER] if column else ORDER
    values, host = [], []
    for line in lines:
        require(not line.startswith('ABORT'), name)
        if not line.startswith('BLK '):
            continue
        _, batch, slot, arm, micros, *extra = line.split()
        expected = divmod(len(values), len(order))
        require((int(batch), int(slot)) == expected and arm == order[expected[1]], (name, line))
        values.append(float(micros))
        require(math.isfinite(values[-1]) and values[-1] > 0, (name, line))
        if extra:
            enqueue, = map(float, extra)
            require(0 <= enqueue < math.inf, (name, line))
            host.append(enqueue / values[-1])
    require(len(values) == ROUNDS * len(ORDER) and len(host) in (0, len(values)), name)
    return [values[start:start + 8] for start in range(0, len(values), 8)], host


def ratio(numerator, denominator):
    return 100 * (numerator / denominator - 1)


def reduce_cell(row, blocks, host):
    off, on, policy, null = zip(*[[block[pos] + block[-1 - pos] for pos in range(4)]
                                   for block in blocks])
    nulls = list(map(ratio, null, off))
    delta = median(map(ratio, on, off))
    minimum = ratio(min(min(block[1], block[-2]) for block in blocks),
                    min(min(block[0], block[-1]) for block in blocks))
    average = ratio(mean(on), mean(off))
    floor = median(map(abs, nulls))
    worst_cv = max(stdev(slot) / mean(slot) for slot in zip(*blocks))
    return dict(row, delta_on=delta, delta_pol=median(map(ratio, policy, off)),
                null=median(nulls), floor=floor, kept=abs(median(nulls)) <= 1,
                pol_vs_match=median(map(ratio, policy, on if row['pol'] == '1' else off)),
                minimum=minimum, average=average, disagree=minimum * average < 0,
                active=int(row['s_now']) >= 2, violation=abs(delta) > max(1., 3 * floor),
                host=max(host, default=None), off_us=median(off) / 2, worst_cv=worst_cv)


def compare(reported, rows):
    source = table(*reported.split(':', 1))
    fields = 'stratum', 'shape', 'tokens'
    actual, saved = groups(rows, *fields), groups(source, *fields)
    require(actual.keys() == saved.keys(), ('unmatched keys', actual.keys() ^ saved.keys()))
    for key in saved:
        computed, = actual[key]
        published, = saved[key]
        require(computed['pin'] == published['pin'], key)
        for metric in ('delta_on', 'delta_pol', 'null', 'floor', 'pol_vs_match', 'off_us'):
            require(abs(float(published[metric]) - computed[metric]) <= .000501, (key, metric))
    print('matched published rows', len(saved))


def gap(rows):
    return geo(row['delta_on'] for row in rows) - geo(row['delta_pol'] for row in rows)


def shape_interval(rows, first, second):
    """Exact percentile interval under resampling the seven intact shapes."""
    contributions = [(sum(math.log1p(first(row) / 100) for row in cluster),
                      sum(math.log1p(second(row) / 100) for row in cluster), len(cluster))
                     for cluster in groups(rows, 'shape').values()]
    count = len(contributions)
    require(count == len(SHAPES), 'incomplete shape support')
    values = []
    for sample in combinations_with_replacement(range(count), count):
        weight = math.factorial(count) // math.prod(math.factorial(size) for size in Counter(sample).values())
        left, right, total = (sum(column) for column in zip(*(contributions[index] for index in sample)))
        values.append((100 * (math.exp(left / total) - math.exp(right / total)), weight))
    cumulative, bounds = 0, []
    for value, weight in sorted(values):
        cumulative += weight
        if not bounds and cumulative >= .025 * count**count:
            bounds.append(value)
        if cumulative >= .975 * count**count:
            bounds.append(value)
            return bounds
    raise ValueError('incomplete resampling distribution')


def panel(label, rows):
    quant = groups(rows, 'tokens')
    require(set(int(key[0]) for key in quant) == set(BANDS), label)
    on = geo(row['delta_on'] for row in rows)
    matched = geo(row['delta_on'] if row['pol'] == '1' else 0 for row in rows)
    equal = [geo(geo(row[key] for row in band) for band in quant.values())
             for key in ('delta_on', 'delta_pol')]
    leave = [gap([row for row in rows if row['shape'] != name]) for name in SHAPES]
    print(label, len(rows), 'ON, D, ideal D, equal-band D, leave-one-shape D min/max, floor, mean/min sign conflicts',
          *(f'{value:.3f}' for value in (on, gap(rows), on - matched, equal[0] - equal[1],
                                         min(leave), max(leave), median(row['floor'] for row in rows))),
          sum(row['disagree'] for row in rows))
    interval = shape_interval(rows, lambda row: row['delta_on'], lambda row: row['delta_pol'])
    print('D shape interval, mean GM, min-block GM, MAE, slot CV >0.20, clear sign conflicts, host n',
          *(f'{value:.3f}' for value in (*interval, geo(row['average'] for row in rows),
                                         geo(row['minimum'] for row in rows),
                                         mean(abs(row['delta_on'] - float(row['pred_uso_pct'])) for row in rows))),
          sum(row['worst_cv'] > .2 for row in rows),
          sum(row['disagree'] and min(abs(row['average']), abs(row['minimum'])) > max(1., 3 * row['floor'])
              for row in rows), sum(row['host'] is not None for row in rows))


def active_contrast(rows, stratum, reference=DTYPES[0]):
    pairs = []
    for (shape, _), group in groups(rows, 'shape', 'tokens').items():
        active = {row['stratum']: row for row in group if row['active']}
        if stratum in active and reference in active:
            left, right = active[stratum], active[reference]
            pairs.append(dict(shape=shape, value=ratio(100 + left['delta_on'], 100 + right['delta_on']),
                              same_mt=left['mt'] == right['mt'],
                              same_driver=all(left[key] == right[key] for key in ('map_OFF', 's_now'))))
    interval = shape_interval(pairs, lambda item: item['value'], lambda item: 0.)
    print('active', stratum, 'vs', reference, len(pairs), 'GM %, 95% shape interval, same MT, same mapping & S',
          *(f'{value:.3f}' for value in (geo(item['value'] for item in pairs), *interval)),
          sum(item['same_mt'] for item in pairs), sum(item['same_driver'] for item in pairs))


class Gate(NamedTuple):
    distinct: int
    first: int
    digest: str

    @property
    def uniform(self):
        return self.distinct == 1


def axis_gate(root, row, kernel, axis, mode, repeats):
    prefix = f'gate_{axis}' if mode == 2 else f'gate_{axis}_uso{mode}'
    path = root / filename(row, prefix)
    header, *launches, summary = path.read_text().splitlines()
    stamp = '# pin=' + row['pin']
    stamped = axis == 'row' and mode in (0, 1)
    if stamped:
        stamp += f' mode=row uso={mode} alpha=0.0009765625 repeat={repeats}'
    require(header == stamp, path.name)
    if repeats == 1:
        result, = launches
    else:
        require(len(launches) == 2 * repeats, path.name)
        require(launches[::2] == [f"NONFINITE {row['pin']} 0"] * repeats, path.name)
        result, = set(launches[1::2])
    label, index, count, of, extent, *rest = result.split()
    size = row['tokens'] if axis == 'col' else row['N_out']
    require((label, index, of, extent) == ('ALGO', row['pin'], 'of', size), path.name)
    fields = dict(field.split('=', 1) for field in rest)
    require(re.fullmatch('[0-9a-f]{16}', fields['hash']), path.name)
    first = int(fields['first_diff'])
    uniform = int(count) == 1
    require(fields['name'] == kernel and 1 <= int(count) <= int(size), path.name)
    require(first == -1 if uniform else 0 < first < int(size), path.name)
    expected = dict(mode=axis, dtype=row['stratum'].replace('->', '/'), layout='TN', uso=str(mode), fill='wide',
                    M=row['N_out'], K=row['K'], N=row['tokens'], ran='1', uniform=str(int(uniform)),
                    nonuniform=str(int(not uniform)), refused='0')
    if stamped:
        expected['alpha'] = '0.0009765625'
    require(summary.startswith('SUMMARY ') and dict(field.split('=', 1) for field in summary.split()[1:])
            == expected, path.name)
    return Gate(int(count), first, fields['hash'])


def row_gates(root, baseline, design, modes, revision=None):
    panel, both, narrow = Counter(), Counter(), Counter()
    records = {mode: [] for mode in modes}
    for mode in modes:
        prefix = f'gate_row_uso{mode}'
        require({path.name for path in root.glob(f'{prefix}_*.txt')} ==
                {filename(row, prefix) for row in design}, (mode, 'row gate frame'))
    for row in design:
        kernel = read_probe(baseline, row)
        results = {mode: axis_gate(root, row, kernel, 'row', mode, 2) for mode in modes}
        for mode, result in results.items():
            risk = not mode and row['axis_at_risk'] == 'row'
            panel[mode, 'risk', risk, 'break', not result.uniform] += 1
            record = {key: row[key] for key in ('stratum', 'shape', 'tokens', 'pin', 'axis_at_risk', 's_now', 'map_OFF')}
            records[mode].append(dict(record, pred_break=str(int(risk)), observed_break=str(int(not result.uniform)),
                                      legacy_header='0'))
            if risk == result.uniform:
                print('row mismatch', mode, row['stratum'], row['shape'], row['tokens'],
                      row['pin'], row['s_now'], *result)
        if 0 in results:
            col = axis_gate(root, row, kernel, 'col', 0, 2)
            both[results[0].uniform, col.uniform] += 1
            if row['K'] == '4096' and row['stratum'].endswith('f32'):
                narrow[row['axis_at_risk'], results[0].uniform] += 1
        if 0 in results and 1 in results:
            panel['same OFF/ON row fill hash', row['axis_at_risk'], results[0].digest == results[1].digest] += 1
    if revision:
        for mode in modes:
            path = f'data/uso_r2_gate_row_uso{mode}_gfx1201.csv'
            require(records[mode] == table(revision, path), path)
            print('matched', path, len(records[mode]))
    if both:
        print('OFF (row, col) uniform', dict(both), 'K4096 f32 (risk, row uniform)', dict(narrow))
    print('row gates', dict(panel))


def off_gates(root, baseline, design, column):
    keys = 'stratum', 'shape', 'tokens'
    compared = groups(column, *keys)
    require({path.name for path in root.glob('gate_col_uso0_*.txt')} ==
            {filename(row, 'gate_col_uso0') for row in design}, 'OFF gate design')
    totals, matches, repairs = Counter(), Counter(), []
    for row in design:
        result = axis_gate(root, row, read_probe(baseline, row), 'col', 0, 2)
        risk = 'none' if int(row['s_now']) == 1 else {'0': 'row', '1': 'col'}[row['map_OFF']]
        require(risk == row['axis_at_risk'], filename(row, 'gate'))
        totals[risk, result.uniform] += 1
        key = tuple(row[field] for field in keys)
        if not result.uniform:
            print('OFF column failure', *key, row['pin'], 'distinct, first, hash', *result)
        if key in compared:
            tested, = compared.pop(key)
            matches[risk, result.digest == tested['col'].digest] += 1
            if not result.uniform and tested['col'].uniform and tested['kept']:
                repairs.append(tested)
    require(not compared, 'COL pins not in OFF gate')
    print('OFF axis at risk, column uniform', dict(totals))
    if column:
        print('OFF risk, identical OFF vs COL whole-output hash', dict(matches))
    if repairs:
        print('observed column repairs with retained timings', len(repairs), 'GM % COL/OFF, ON/OFF, COL/ON',
              *(f'{geo(row[field] for row in repairs):+.4f}' for field in ('delta', 'delta_on', 'pol_vs_match')))


def projections(design, rows):
    for label in ('ALL', *DTYPES):
        count = sum(label in ('ALL', row['stratum']) for row in design)
        subset = [row for row in rows if row['label'] != 'control' and label in ('ALL', row['stratum'])]
        kept = [row['delta'] for row in subset if row['kept']]
        assumed = [0.] * (count - len(subset))
        missing = [0.] * (len(subset) - len(kept))
        print('COL projection', label, 'measured flips, assumed, dropped', len(kept), len(assumed), len(missing),
              'GM % excluding, zero-filling, restoring drops',
              *(f'{geo(values + assumed):+.4f}' for values in (kept, kept + missing, [row['delta'] for row in subset])))


def column_panel(root, baseline, design, reported=None, repeats=3):
    rows = []
    for row in design:
        if row['map_OFF'] == '0' and (row['stratum'], row['tokens']) != (DTYPES[1], '128'):
            continue
        kernel = read_probe(baseline, row)
        probed = (root / filename(row, 'probe')).exists()
        if probed:
            require(read_probe(root, row, column=True) == kernel, row['pin'])
        axes = {axis: axis_gate(root, row, kernel, axis, 2, repeats) for axis in ('col', 'row')}
        blocks, host = parse(root, row, baseline)
        reduced = reduce_cell(row, blocks, host)
        off, column = ([block[pos] for block in blocks for pos in pair] for pair in ((0, 7), (2, 5)))
        label = 'control' if row['map_OFF'] == '0' else ('active' if reduced['active'] else 'inert')
        record = dict(reduced, **axes, probed=probed, label=label, delta=reduced['delta_pol'],
                      average=ratio(mean(column), mean(off)), minimum=ratio(min(column), min(off)))
        rows.append(record)
        if label == 'active' or not record['kept']:
            print('COL', label, row['pin'], row['shape'], row['tokens'], record['kept'], 'S', row['s_now'],
                  row['s_map0'], 'median, floor, null, mean, minimum',
                  *(f'{record[key]:+.3f}' for key in ('delta', 'floor', 'null', 'average', 'minimum')))
            contrasts = [[ratio(block[2] + block[5], block[pos] + block[7 - pos]) for block in blocks]
                         for pos in (0, 3)]
            print('slower rounds vs OFF, NUL, chronological OFF medians by thirds',
                  *(sum(value > 0 for value in series) for series in contrasts),
                  *(f'{median(contrasts[0][start:start + 5]):+.3f}' for start in range(0, ROUNDS, 5)))
    require(len(rows) == 24, 'column panel')
    if reported:
        compare(reported, [row for row in rows if row['kept']])
    projections(design, rows)
    print('COL column/row uniform, probed',
          Counter((row['col'].uniform, row['row'].uniform, row['probed']) for row in rows))
    for label, sample in [('full', rows), ('kept', [row for row in rows if row['kept']])]:
        print('COL selected sample', label, len(sample), 'GM %', f"{geo(row['delta'] for row in sample):+.4f}")
        for (group,), subset in groups(sample, 'label').items():
            deltas = [row['delta'] for row in subset]
            print('COL', label, group, len(subset), 'GM, min, max, median floor, mean/min conflicts, >screen',
                  *(f'{value:+.3f}' for value in (geo(deltas), min(deltas), max(deltas),
                                                 median(row['floor'] for row in subset))),
                  sum(row['average'] * row['minimum'] < 0 for row in subset),
                  sum(abs(row['delta']) > max(1., 3 * row['floor']) for row in subset))
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('timing', type=Path)
    parser.add_argument('--reported')
    parser.add_argument('--colmode', type=Path)
    parser.add_argument('--reported-colmode')
    parser.add_argument('--original-gates', action='store_true', help='single-repeat legacy COL logs')
    parser.add_argument('--gatepins', type=Path, help='all 168 two-repeat OFF column logs')
    parser.add_argument('--row-mode', choices=[0, 1], type=int, action='append', help='also check row gates')
    parser.add_argument('--reported-rows', help='revision of the row gate tables')
    args = parser.parse_args()
    if (args.reported_colmode or args.original_gates) and not args.colmode:
        parser.error('column report and gate format require --colmode')
    if args.row_mode and (not args.gatepins or len(args.row_mode) != len(set(args.row_mode))):
        parser.error('specify --gatepins and each --row-mode at most once')
    if args.reported_rows and not args.row_mode:
        parser.error('--reported-rows needs --row-mode')
    design = table(FORECAST, 'data/uso_r2_predictions_gfx1201.csv')
    require(len(design) == len(groups(design, 'stratum', 'shape', 'tokens')) == 168, 'panel')
    rows = [reduce_cell(row, *parse(args.timing, row)) for row in design]
    kept = [row for row in rows if row['kept']]
    if args.reported:
        compare(args.reported, kept)
    column = []
    if args.colmode:
        column = column_panel(args.colmode, args.timing, design, args.reported_colmode, 1 if args.original_gates else 3)
    if args.gatepins:
        off_gates(args.gatepins, args.timing, design, column)
        if args.row_mode:
            row_gates(args.gatepins, args.timing, design, args.row_mode, args.reported_rows)
    print('host fields (present, kept)', Counter((row['host'] is not None, row['kept']) for row in rows),
          'max host/GPU', max((row['host'] for row in rows if row['host'] is not None), default=None))
    print('inert (retained, violates P2)', Counter((row['kept'], row['violation']) for row in rows if not row['active']))
    for row in rows:
        if not row['active'] and row['violation']:
            print('P2', row['stratum'], row['shape'], row['kept'], row['delta_on'], row['floor'])
    for label, sample in [('full', rows), ('retained', kept)]:
        panel(label, sample)
        for stratum in DTYPES[1:]:
            active_contrast(sample, stratum)
    for left, right in combinations(DTYPES[1:], 2):
        active_contrast(kept, left, right)
    for (label,), sample in groups(kept, 'stratum').items():
        panel(label, sample)
        print('bands', *(f"{tokens}:{len(band)}:{geo(row['delta_on'] for row in band):+.2f}"
                         for (tokens,), band in sorted(groups(sample, 'tokens').items(), key=lambda item: int(item[0][0]))))
    for (policy,), sample in groups(kept, 'pol').items():
        print('POL match', policy, len(sample), 'median signed, median magnitude, >floor',
              median(row['pol_vs_match'] for row in sample), median(abs(row['pol_vs_match']) for row in sample),
              sum(abs(row['pol_vs_match']) > row['floor'] for row in sample))


if __name__ == '__main__':
    main()
