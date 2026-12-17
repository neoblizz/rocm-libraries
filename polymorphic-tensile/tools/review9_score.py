#!/usr/bin/env python3
"""Usage: python3 -B tools/review9_score.py 301c0b838cf (CPU split8 calibration audit)."""

from collections import defaultdict
import json
from math import isclose, isfinite, log1p
from statistics import correlation, median, stdev
import sys

from review9_clock import blob, require


def paired(blocks):
    require(len(blocks) == 8, 'block count')
    ratios, mirrors = [], [[], []]
    for block in blocks:
        require(len(block) == 2, 'arms')
        for mirror, pair in zip(mirrors, block):
            require(len(pair) == 2 and all(isfinite(value) and value > 0 for value in pair), 'invalid pair')
            mirror.append(200 * abs(pair[0] - pair[1]) / sum(pair))
        ratios.append(sum(block[1]) / sum(block[0]))
    return 100 * (median(ratios) - 1), max(map(median, mirrors)), 100 * stdev(ratios)


def ranks(values):
    positions = defaultdict(list)
    for index, number in enumerate(sorted(values)):
        positions[number].append(index)
    table = {number: median(indices) for number, indices in positions.items()}
    return [table[number] for number in values]


def score(rows, method):
    estimates = [row['prices'][method] for row in rows]
    actual = [row['observed'] for row in rows]
    require(all(isfinite(value) and value > -100 for value in actual + estimates), 'nonpositive ratio')
    defined = len(set(actual)) > 1 and len(set(estimates)) > 1
    errors = [abs(log1p(pred / 100) - log1p(obs / 100)) for pred, obs in zip(estimates, actual)]
    strong = [row for row in rows if abs(row['observed']) > row['floor']]
    faster = [row for row in strong if row['observed'] < 0]
    gain_calls = [row for row in rows if row['prices'][method] < 0]
    return dict(n=len(rows), resolved=len(strong), hits=sum(row['observed'] * row['prices'][method] > 0 for row in strong),
                faster=len(faster), gain_hits=sum(row['prices'][method] < 0 for row in faster),
                gain_calls=len(gain_calls), harmful_calls=sum(row['observed'] > row['floor'] for row in gain_calls),
                calls=sum(row['prices'][method] != 0 for row in strong),
                rho=round(correlation(ranks(estimates), ranks(actual)), 6) if defined else None,
                log_error=round(median(errors), 7),
                optimistic=sum(row['prices'][method] + row['floor'] < row['observed'] for row in rows))


def verify_clock(arms, clocks):
    for arm in arms.values():
        position = min(3, max(0, arm['grid'] / 76 - 1))
        left = min(2, int(position))
        frequency = clocks[left] + (clocks[left+1] - clocks[left]) * (position - left)
        require(isclose(frequency, arm['clock_ghz'], rel_tol=1e-12), arm['grid'])


def calibration(commit):
    costs = json.loads(blob(commit, 'graph/busyrate9/calibration.json'))
    rates = json.loads(blob(commit, 'graph/busyrate9/clocks.json'))['compute_clocks_ghz']
    frame = json.loads(blob(commit, 'graph/split8/scores.json'))['rows']
    observations = [row for row in frame if not row['refusal']]
    require(len(frame) == 57 and len({row['id'] for row in observations}) == 43, 'historical frame')
    publication = json.loads(blob(commit, 'graph/edits/codex-busyrate9-calibration.json'))['rows']
    registered = {row['id']: row for row in publication}
    require(len(registered) == len(observations) == len(publication) == len(costs['rows']) == 43, 'coverage')
    require(rates == costs['compute_clocks_ghz'], 'clock table')
    for row in observations:
        key = row['id']
        entry = costs['rows'][key]
        for field in ('body', 'uid'):
            require(entry[field] == registered[key][field] == row[field], key)
        for field in ('observed', 'floor', 'sd_pp'):
            require(row[field] == registered[key][field], key)
        verify_clock(entry['arms'], rates)
        row['prices'] = {'zero': 0}
        for method in ('stock', 'ext', 'rate'):
            before, after = (entry['arms'][arm]['cycles'][method] for arm in ('uso1', 'uso1_edit'))
            delta = 100 * (after - before) / before
            require(isclose(delta, registered[key]['prices'][method], abs_tol=1e-10), key)
            row['prices'][method] = delta
    for method in ('stock', 'ext', 'rate', 'zero'):
        print(method, score(observations, method))


if __name__ == '__main__':
    calibration(sys.argv[1])
