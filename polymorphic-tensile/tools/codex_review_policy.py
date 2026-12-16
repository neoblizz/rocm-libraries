#!/usr/bin/env python3
"""Usage: codex_review_policy.py ~/pt-data/uso-fp8-r2/timing [--reported COMMIT:CSV]

Check the frozen panel, not a glob of whichever cells survived. The optional
CSV path is relative to polymorphic-tensile/. All deltas are percentages.
"""

import argparse
from collections import Counter
import math
from pathlib import Path
import random
from statistics import mean, median

from codex_review_evidence import geo, groups, table
from codex_review_fp8 import BANDS, DTYPES, FORECAST, SHAPES, filename, read_probe, require


ORDER = 'OFF ON POL NUL NUL POL ON OFF'.split()
ROUNDS = 15


def parse(root, row):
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
    kernel = read_probe(root, row)
    require(pin.startswith(f"PIN idx={row['pin']} ") and pin.endswith('name=' + kernel), name)
    checks = [line for line in lines if line.startswith('VALID ')]
    require(len(checks) == 2 and all(line.startswith(f'VALID uso={mode} ') and line.endswith(' pass=1')
                                     for mode, line in enumerate(checks)), name)
    values, host = [], []
    for line in lines:
        require(not line.startswith('ABORT'), name)
        if not line.startswith('BLK '):
            continue
        _, batch, slot, arm, micros, *extra = line.split()
        expected = divmod(len(values), len(ORDER))
        require((int(batch), int(slot)) == expected and arm == ORDER[expected[1]], (name, line))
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
    return dict(row, delta_on=delta, delta_pol=median(map(ratio, policy, off)),
                null=median(nulls), floor=floor, kept=abs(median(nulls)) <= 1,
                pol_vs_match=median(map(ratio, policy, on if row['pol'] == '1' else off)),
                minimum=minimum, average=average, disagree=minimum * average < 0,
                active=int(row['s_now']) >= 2, violation=abs(delta) > max(1., 3 * floor),
                host=max(host, default=None), off_us=median(off) / 2)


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


def active_contrast(rows, stratum):
    pairs = []
    for (shape, _), group in groups(rows, 'shape', 'tokens').items():
        active = {row['stratum']: row['delta_on'] for row in group if row['active']}
        if stratum in active and DTYPES[0] in active:
            pairs.append(dict(shape=shape, value=ratio(100 + active[stratum], 100 + active[DTYPES[0]])))
    clusters = list(groups(pairs, 'shape').values())
    rng = random.Random(20261216)
    contrasts = sorted(geo(item['value'] for cluster in rng.choices(clusters, k=len(clusters))
                          for item in cluster) for _ in range(4000))
    print('active', stratum, len(pairs), len(clusters), 'GM % and 95% shape resampling',
          *(f'{value:.3f}' for value in (geo(item['value'] for item in pairs), contrasts[100], contrasts[3899])))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('timing', type=Path)
    parser.add_argument('--reported')
    args = parser.parse_args()
    design = table(FORECAST, 'data/uso_r2_predictions_gfx1201.csv')
    require(len(design) == len(groups(design, 'stratum', 'shape', 'tokens')) == 168, 'panel')
    rows = [reduce_cell(row, *parse(args.timing, row)) for row in design]
    kept = [row for row in rows if row['kept']]
    if args.reported:
        compare(args.reported, kept)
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
