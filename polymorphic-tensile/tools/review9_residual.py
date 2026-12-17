#!/usr/bin/env python3
"""Usage: python3 -B tools/review9_residual.py (S2, after review9_dp.py A1 B1)."""

from collections import defaultdict
import json
from math import log, log1p
from statistics import correlation, median

import numpy as np

from review9_forecast import blob, load, require
from review9_score import ranks


def bootstrap(rows, observations):
    held = json.loads(blob('c50bc78913c', 'graph/busyrate9/held.json'))['rows']
    losses = []
    for row in rows:
        key = row['id']
        if key not in held:
            continue
        item = held[key]
        observed = observations[key, item['comparisons']['gsu_strict']['edit']]
        losses.append([abs(observed - log(item['cycles']['T'][index] / item['cycles']['S'][index]))
                       for index in (1, 2)])
    require(len(losses) == 193, 'B support')
    sampled = np.random.default_rng(9304).choice(np.array(losses), size=(10000, 193), axis=0)
    changes = np.diff(np.median(sampled, axis=1), axis=1)
    print('B strict', np.diff(np.median(losses, axis=0)), np.percentile(changes, [2.5, 97.5]))


def residuals(rows, prices, observations, jobs, name):
    groups = defaultdict(list)
    for row in rows:
        key, path = row['id'], row['ga']
        pair = jobs[key]['pairs'][name]['edit']
        before, after = (prices[key]['cycles'][arm][1] for arm in pair)
        orientation = 1 if row['parts'] > row['natural'] else -1
        signed = orientation * (observations[key, pair] - log(after / before))
        tiles = row['tiles']
        grids = [tiles * count for count in (row['natural'], row['parts'])]
        partial = sum(count for count in (row['natural'], row['parts']) if count > 1)
        cell = row['cell']
        workspace = 4 * partial * tiles * cell['MT0'] * cell['MT1']
        fill = (min(304, max(grids)) - min(304, min(grids))) / 304
        require(min(row['natural'], row['parts']) == 1, key)
        for group in ('all', path, (path, orientation)):
            groups[group].append((signed, fill, (path == 2) / before, 2 * workspace / ((5.3e12 / 2.1e9) * before)))
    for group, sample in groups.items():
        coefficients = []
        for index in (1, 2, 3):
            eligible = [(entry[0], entry[index]) for entry in sample if entry[index]]
            if len(eligible) >= 30:
                coefficients.append((index, len(eligible), round(correlation(*map(ranks, zip(*eligible))), 6)))
        saturated = [entry[0] for entry in sample if entry[1] == 0]
        print(name, group, len(sample), round(median(entry[0] for entry in sample), 6), coefficients,
              'sat', len(saturated), round(median(saturated), 6) if saturated else None)


def main():
    frame, prices, work = load('ca39d019f5b')
    observations = {}
    for group in ('A', 'B'):
        data = blob('00776d4e9d5', f'graph/perfwave9/dp-{group}-pairs.jsonl')
        for entry in map(json.loads, data.splitlines()):
            observations[entry['case'], entry['pair']] = log1p(entry['observed'] / 100)
    require(len(observations) == 5046, 'missing physical pair')
    bootstrap(frame['rows'], observations)
    for name in ('gsu', 'gsu_strict'):
        residuals(frame['rows'], prices['rows'], observations, work['jobs'], name)


if __name__ == '__main__':
    main()
