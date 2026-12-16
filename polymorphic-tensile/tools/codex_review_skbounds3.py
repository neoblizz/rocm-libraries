#!/usr/bin/env python3
"""Usage: codex_review_skbounds3.py MAG_REV [--detail] — signed envelope and launch-count diagnostics, CPU only."""

import argparse
from collections import defaultdict
import json
import math

from codex_review_archive2 import keyed
from codex_review_graphrows import Snapshot
from codex_review_mag_id import binding, close
from codex_review_pub3 import before, introduced
from codex_review_queue import require
from codex_review_serial import bounds, interval
from codex_review_skdesign3 import percentage, replay
from codex_review_skprobe3 import FREEZE, inputs
from codex_review_sktime3 import CELLS
from codex_review_tierscore import errors


FIT = 'graph/graph-mag-sk-constants.json'


def setup(snapshot):
    original, plan, frozen = inputs(snapshot)
    paths = replay(original, plan, frozen)
    source = introduced(snapshot, FIT)
    before(original, source)
    require(introduced(snapshot, CELLS).rev == source.rev, 'timing publication')
    constants = json.loads(source.text(FIT))
    require(constants['cells'] == binding(source, CELLS) and constants['frozen'] == binding(original, FREEZE), 'ID inputs')
    saved = {key: row for (key,), row in keyed(source.csv(CELLS).values(), 'cell').items()}
    require(list(saved) == list(plan) and all(row['retained'] == '1' for row in saved.values()), 'support changed')
    settings = {**frozen['constants'], 'primary': frozen['constants']['phase1_calibrated'] | constants['constants']}
    return source, plan, paths, saved, settings


def corrected(path, row):
    tiles, workers, steps = path['tiles'], path['grid_used'], path['iters']
    split, stream = int(row['probe_skSplit']), int(row['probe_skTiles'])
    if row['probe_reduction'] == 'parallel(DP)':
        require(stream == split and workers == tiles * split and split > 1, 'parallel decomposition')
        inside = tiles * (split - 1)
        segments, longest = 1, math.ceil(steps / split)
    else:
        require(row['probe_reduction'] == 'tree' and split == 1 and 0 < stream <= tiles, 'static decomposition')
        waves, left = divmod(tiles - stream, workers)
        require(not left, 'partial DP wave')
        length, extras = divmod(stream * steps, workers)
        cuts = [worker * length + min(worker, extras) for worker in range(workers+1)]
        require(cuts[-1] == stream * steps and length > 0, 'incomplete stream')
        inside = sum(position % steps != 0 for position in cuts[1:-1])
        spans = [(end - 1)//steps - start//steps + 1 for start, end in zip(cuts[:-1], cuts[1:], strict=True)]
        require(sum(spans) == stream + inside, 'count identity')
        segments = waves + max(spans)
        longest = waves * steps + length + int(extras > 0)
    require(longest == path['sk_path'] and bool(inside) == bool(path['fix']), 'path or fix change')
    unit = 2 * int(row['MT0']) * int(row['MT1']) * 4
    require(path['fix_bytes'] == path['n_inside'] * unit, 'traffic units')
    return dict(path, segs=segments, n_inside=inside, fix_bytes=unit * inside,
                traffic_sk=path['traffic_sk'] + unit * (inside - path['n_inside']))


def diagnose(key, row, path, settings, limits):
    duration, measured, floor = (float(row[field]) for field in ('base_us', 'meas_pct', 'noise_pct'))
    require(duration > 0 and floor == max(1., float(row['aa_null_pct'])), 'measured anchor or floor')
    low, high = interval(path, duration, False, limits, True)
    work = max(duration - 9., .05 * duration)
    corner = min(duration, max(work, path['traffic_sk'] / path['bw_tier_Bpus'] / path['path_ratio']))
    for side, truth in enumerate((low, high)):
        endpoints = [percentage(path, dict(t_fixed_us=duration - amount, sk_fixed_us=limits['sk_fixed_us'][side],
                                          sk_tile_us=limits['sk_tile_us'][side]), duration)
                     for amount in (work, corner, duration)]
        close((min, max)[side](endpoints), truth, 'attained extremum')
    prices = {name: percentage(path, vector, duration) for name, vector in settings.items()}
    require(all(low - 1e-9 <= value <= high + 1e-9 for value in prices.values()), 'out-of-bounds forecast')
    return dict(key=key, stratum=row['stratum'], observed=measured, floor=floor, broad=max(floor, float(row['sk_null_pct'])),
                low=low, high=high, gap=max(0., low - measured, measured - high), prices=prices, duration=duration)


def summarize(label, records):
    values = {name: errors([(row['prices'][name], row['observed']) for row in records])
              for name in records[0]['prices']}
    print(label, 'n', len(records), 'P1/prior/primary/zero',
          *(round(values[name]['med_abs_log'], 6) for name in ('phase1_calibrated', 'priors', 'primary')),
          round(values['priors']['zero'], 6))
    for scale in ('floor', 'broad'):
        resolved = [row for row in records if abs(row['observed']) > max(1, 3 * row[scale])]
        print(scale, 'resolved', len(resolved), 'P1 wrong sign',
              [row['key'] for row in resolved if row['observed'] * row['prices']['phase1_calibrated'] <= 0],
              'outside', [row['key'] for row in records if row['gap'] > row[scale]])


def audit(snapshot, detail):
    source, plan, paths, observations, settings = setup(snapshot)
    limits = bounds(source)
    reports, effects, corners, modified = [], defaultdict(list), defaultdict(list), []
    for key, path in paths.items():
        record = diagnose(key, observations[key], path, settings, limits)
        reports.append(record)
        variant = corrected(path, plan[key])
        if (path['n_inside'], path['segs']) != (variant['n_inside'], variant['segs']):
            modified.append(key)
            if detail:
                print('mapping', key, 'inside/segs', path['n_inside'], path['segs'], '->', variant['n_inside'], variant['segs'])
        if detail or record['stratum'] == 'S':
            print(key, 'lo/hi/obs/floor/both/gap', *(round(record[name], 5) for name in
                  ('low', 'high', 'observed', 'floor', 'broad', 'gap')))
        for name, vector in settings.items():
            duration = record['duration']
            change = percentage(variant, vector, duration) - record['prices'][name]
            effects[name].append((key, change, record['floor']))
            if name != 'primary':
                for scale in (.5, 1, 2):
                    example = scale * (path['t_est_us'] + vector['t_fixed_us'])
                    difference = percentage(variant, vector, example) - percentage(path, vector, example)
                    corners[name].append((key, scale, difference))
    for label in ['WPC', 'W', 'P', 'C', 'S']:
        summarize(label, [row for row in reports if row['stratum'] in label])
    print('changed counts', modified)
    for name, rows in effects.items():
        print('measured anchors', name, 'nonzero/max abs/above floor', sum(abs(value) > 1e-10 for _, value, _ in rows),
              round(max(abs(value) for _, value, _ in rows), 6), [key for key, value, floor in rows if abs(value) > floor])
    for name, rows in corners.items():
        print('illustrative anchors', name, 'nonzero/max abs', sum(abs(value) > 1e-10 for _, _, value in rows),
              round(max(abs(value) for _, _, value in rows), 6))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mag')
    parser.add_argument('--detail', action='store_true')
    args = parser.parse_args()
    audit(Snapshot(args.mag), args.detail)
