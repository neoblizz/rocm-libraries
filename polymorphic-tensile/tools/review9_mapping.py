#!/usr/bin/env python3
"""Usage: python3 -B tools/review9_mapping.py (post-hoc GA3 co-movement, not fitting)."""

import json
from math import isclose
from statistics import correlation, median

from review9_clock import blob, require, sha
from review9_score import ranks


def main():
    path = 'graph/busyrate9/'
    cases = blob('917600935d9', path + 'p20-bills.jsonl')
    require(sha(cases) == json.loads(blob('917600935d9', path + 'p20-inputs.json'))['bills_sha256'], 'bills')
    original = json.loads(blob('1d39f7aea2a', path + 'held-c.json'))['rows']
    prices = json.loads(blob('6126bfe0f44', 'graph/perfwave9/inline-prices.json'))['rows']
    pairs = {(item['case'], item['pair']): item for item in map(json.loads,
             blob('d1497e1ee7d', 'graph/perfwave9/inline-I-pairs.jsonl').splitlines())}
    events = {(item['case'], item['variant']): item for item in map(json.loads,
              blob('6440ea1e7bd', path + 'inline-events.jsonl').splitlines())}
    shapes = json.loads(blob('6c87faa0066', path + 'inline.json'))['design']['shapes']
    geometry = {shape['case']: shape for shape in shapes}
    points = []
    controls, endpoints = 0, 0
    for item in map(json.loads, cases.splitlines()):
        key, cycles = item['case'], item['cycles']
        shape = geometry.pop(key)
        for arm, values in cycles.items():
            require(values[0] == prices[key]['cycles'][arm][2], key)
            endpoints += 1
        if item['origin'] == 'C':
            for name, arm in [('S', 'S'), ('T', '1' if item['natural'] > 1 else '2')]:
                require(cycles[arm] == original[key]['cycles'][name][2:5], key)
                controls += 1
        levels = {}
        for split, variant in [('4', 'elect4'), ('8', 'elect8')]:
            if split not in item['comparisons']:
                continue
            context = item['comparisons'][split]
            pair = pairs[key, context['pair']]
            measured = pair['reverse'] if pair['pair'] == 'S1' else pair
            anchor = measured['median_us'][0]
            predicted = cycles[context['split']][2] / cycles[context['anchor']][2]
            residual = anchor * (1 + measured['observed']/100 - predicted)
            probe = events[key, variant]
            handoff = probe['us']['EW'] - shape['predicted_us'][variant]['sync']
            require(isclose(handoff, context['handoff'], abs_tol=1e-10), key)
            levels[split] = handoff, residual, probe['us']['floor'], anchor * measured['floor']/100, pair['gpu'], probe['gpu']
        if len(levels) == 2:
            low, high = levels['4'], levels['8']
            require(low[4:] == high[4:], key)
            points.append((high[0]-low[0], high[1]-low[1], low[2]+high[2], low[3]+high[3]))
    require(not geometry and controls == 512 and endpoints == 3454, 'coverage')
    print('C strict controls', controls, 'F0 endpoints', endpoints)
    for group in (points, [row for row in points if abs(row[0]) > row[2] and abs(row[1]) > row[3]]):
        handoff, residual, _, _ = zip(*group)
        print(len(group), 'medians', median(handoff), median(residual), 'same',
              sum(left*right > 0 for left, right, *_ in group), 'positive within 2x',
              sum(0 < left/2 <= right <= 2*left for left, right, *_ in group), 'rho',
              correlation(ranks(handoff), ranks(residual)))


if __name__ == '__main__':
    main()
