#!/usr/bin/env python3
"""Usage: codex_review_mag_info.py REV — phase-1 local information and support check; no refitting."""

import argparse
from collections import Counter, defaultdict
import json
import math
from statistics import median

import numpy as np

from codex_review_corefolds import load
from codex_review_corev3 import prepare, split, strict_json
from codex_review_disjoint import HISTORY
from codex_review_graphrows import Snapshot
from codex_review_library import unique
from codex_review_queue import require


def slopes(rows, params, arm, published):
    def values(constants):
        return np.array([row['price'](constants, arm) for row in rows])

    original = values(params)
    scale = np.array([math.hypot(float(row['noise_pct'] or 1) / 100, .01) for row in rows])
    matrix, boundary = [], {}
    for name, expected in sorted(published.items()):
        value = params[name]
        require(value == expected['value'], name)
        to_fit, physical = (math.log, math.exp) if name in ('I0', 'rho0') else (float, float)
        lower, upper = map(to_fit, expected['bounds'])
        point = to_fit(value)
        increment = max(1, abs(point)) / 10000
        low, high = max(lower, point - increment), min(upper, point + increment)
        changed = [values(params | {name: physical(at)}) for at in (low, high)]
        matrix.append((changed[1] - changed[0]) / ((high - low) * scale))
        mask = abs(values(params | {name: value + (.001 * abs(value) if abs(value) > 1e-6 else .0001)}) - original) > 1e-7
        moving = [row for row, hit in zip(rows, mask, strict=True) if hit]
        counts = len(moving), len({row['problem'] for row in moving}), len({row['source'].split(':')[0] for row in moving})
        require(counts == tuple(expected[key] for key in ('rows', 'problems', 'sources')), (name, counts))
        if min(point - lower, upper - point) < 1e-8:
            boundary[name] = 'low' if point < (upper + lower) / 2 else 'high'
    residuals = (original - np.array([row['y'] for row in rows])) / scale
    print(arm, 'rows / median abs nominal residual / RMS', len(rows), median(abs(residuals)), np.linalg.norm(residuals)/math.sqrt(len(rows)))
    print('boundary points', boundary)
    measured = [(row, before) for row, before in zip(rows, original, strict=True) if row['floor']]
    for multiplier in (.99, .5):
        effects = [100 * abs(math.exp(row['price'](params | {'I0': params['I0'] * multiplier}, arm)) - math.exp(before))
                   for row, before in measured]
        print('I0 x', multiplier, 'measured floors / moved / >floor / >1pp', len(measured),
              sum(amount > 1e-9 for amount in effects),
              sum(amount > float(row['noise_pct']) for (row, _), amount in zip(measured, effects, strict=True)),
              sum(amount > 1 for amount in effects))
    return np.array(matrix).T


def information(gradient):
    _, singular, right = np.linalg.svd(gradient, full_matrices=False)
    require(singular[-1] > singular[0] * 1e-10, 'rank deficient')
    inverse = right.T / singular
    marginal = np.linalg.norm(inverse, axis=1)
    normalized = inverse / marginal[:, None]
    correlation = normalized @ normalized.T
    np.fill_diagonal(correlation, 0.)
    return marginal, np.max(np.abs(correlation), axis=1), (singular[0] / singular[-1]) ** 2


def check(rows, gradient, report):
    known = report['constants']
    names = sorted(known)
    marginal, corr, condition = information(gradient)
    require(math.isclose(condition, report['condition_number'], rel_tol=2e-7), condition)
    dimensions = Counter(row['problem'] for row in rows)
    weights = np.sqrt([dimensions[row['problem']] for row in rows])
    single, _, _ = information(gradient / weights[:, None])
    print('condition J / JᵀJ', round(math.sqrt(condition), 3), round(condition, 1), 'problems', len(dimensions))
    for index, name in enumerate(names):
        expected = known[name]
        info = gradient[:, index] ** 2
        for stated, value in [('info_diag', info.sum()), ('se_fit_space', marginal[index]), ('max_abs_corr', corr[index])]:
            require(math.isclose(expected[stated], value, rel_tol=1e-6, abs_tol=1e-9), (name, stated, value, expected[stated]))
        spread = defaultdict(float)
        for row, value in zip(rows, info, strict=True):
            spread[row['problem']] += value
        concentration = max(spread.values()) / sum(spread.values())
        print(name, 'nominal/one weight per problem/max info share',
              *(round(value, 5) for value in (marginal[index], single[index], concentration)), expected['verdict'])


def run(snapshot):
    base = Snapshot(HISTORY)
    report = strict_json(snapshot, 'graph-mag-identification')
    require(report['n_trainable'] == 849, 'scope')
    constants = json.loads(base.text('graph/constants-v2.json'), object_pairs_hook=unique)['constants']
    with load(base) as graph:
        params = graph.load_constants(None) | {name: record['value'] for name, record in constants.items()}
        data = prepare(base, graph)
        rows = [row for row in data.values() if row['trainable']]
        require(len(rows) == 849, 'wrong exposure')
        for family in ('su_removal', 'streamk+ws', 'option_b'):
            test = {key: row for key, row in data.items() if row['family'] == family}
            training, _, _ = split(data, 'LOCO:' + family, test)
            print(family, 'purged training', dict(Counter(row['family'] for row in training if row['trainable'])))
        for arm, expected in report['arms'].items():
            gradient = slopes(rows, params, arm, expected['constants'])
            check(rows, gradient, expected)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('revision')
    run(Snapshot(parser.parse_args().revision))
