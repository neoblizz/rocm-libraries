#!/usr/bin/env python3
"""Usage: codex_review_score4.py [--legacy] — independent paired problem bootstrap and controls."""

import argparse
from collections import defaultdict
from dataclasses import dataclass
from itertools import product
from math import isfinite, log1p

import numpy as np
from scipy.stats import rankdata

from codex_review_corev3 import identifiers, strict_json
from codex_review_graphrows import exact
from codex_review_queue import require
from codex_review_support4 import archive, collisions, id_sets, keys, roster, training


@dataclass(frozen=True)
class Contrast:
    label: str
    problem: str
    predicted: float
    measured: float
    comparator: float = 0.

    def __post_init__(self):
        require(all(isinstance(label, str) and label.strip() for label in (self.problem, self.label)), 'blank key')
        require(all(type(value) in (float, int) and isfinite(value) and value > -100
                    for value in (self.predicted, self.measured, self.comparator)), self.label)

    def losses(self):
        observed = log1p(self.measured / 100)
        return tuple(abs(log1p(value / 100) - observed) for value in (self.predicted, self.comparator))


def spearman(data):
    vectors = [rankdata(values, method='average') for values in (
        [row.predicted for row in data], [row.measured for row in data])]
    if any(np.ptp(vector) == 0 for vector in vectors):
        return None
    return float(np.corrcoef(vectors)[0, 1])


def row_medians(errors, owner, counts):
    """Use cluster multiplicities as integer weights, equivalent to duplicating all rows."""
    sequence = np.argsort(errors)
    cumulative = np.cumsum(counts[:, owner[sequence]], axis=1)
    total = cumulative[:, -1:]
    left = np.argmax(2 * cumulative >= total, axis=1)
    right = np.argmax(2 * cumulative > total, axis=1)
    return (errors[sequence[left]] + errors[sequence[right]]) / 2


def draws_for(groups, draws):
    size = len(groups)
    centers = np.array([np.median(group, axis=0) for group in groups])
    losses = np.concatenate(groups)
    owner = np.repeat(np.arange(size), [len(group) for group in groups])
    points = np.array([np.median(losses, axis=0), np.median(centers, axis=0)])
    gaps = np.empty((len(draws), 2))
    for start in range(0, len(draws), 256):
        chunk = draws[start:start + 256]
        shifts = np.arange(len(chunk))[:, None] * size
        counts = np.bincount((chunk + shifts).ravel(), minlength=len(chunk) * size).reshape(len(chunk), size)
        row_gap = row_medians(losses[:, 0], owner, counts) - row_medians(losses[:, 1], owner, counts)
        problem_scores = np.median(centers[chunk], axis=1)
        gaps[start:start + len(chunk), 0] = row_gap
        gaps[start:start + len(chunk), 1] = problem_scores[:, 0] - problem_scores[:, 1]
    return points, gaps


def bootstrap(data, seed=4104, repeats=10000, sort=True):
    require(data and len({row.label for row in data}) == len(data), 'empty or repeated contrast')
    by_problem = defaultdict(list)
    for row in data:
        by_problem[row.problem].append(row.losses())
    order = sorted(by_problem) if sort else list(by_problem)
    groups = [np.array(by_problem[key]) for key in order]
    require(type(repeats) is int and repeats > 0, 'bootstrap size')
    draws = np.random.default_rng(seed).integers(0, len(groups), (repeats, len(groups)))
    points, gaps = draws_for(groups, draws)
    intervals = np.quantile(gaps, [.025, .975], method='linear', axis=0).T
    return dict(rows=len(data), problems=len(order), rho=spearman(data), points=points,
                gaps=points[:, 0] - points[:, 1], intervals=intervals)


def show(name, result):
    rank = result['rho']
    print(name, result['rows'], result['problems'], 'rho', 'NA' if rank is None else f'{rank:.6f}')
    for index, unit in enumerate(('row', 'problem')):
        print(' ', unit, *(f'{amount:+.7f}' for amount in (
            *result['points'][index], result['gaps'][index], *result['intervals'][index])))


def controls():
    groups = [np.array(item, dtype=float) for item in ([[2, 9]], [[1, 0], [1, 4]], [[3, 6], [2, 2], [4, 1]])]
    draws = np.array(list(product(range(3), repeat=3)))
    _, gaps = draws_for(groups, draws)
    for draw, actual in zip(draws, gaps, strict=True):
        selected = [groups[index] for index in draw]
        for frame, value in zip((np.vstack(selected), [np.median(group, axis=0) for group in selected]),
                                actual, strict=True):
            first, second = np.median(frame, axis=0)
            require(first - second == value, (draw, value))
    single = Contrast('test', 'a', 2, 1)
    for bad in ([], [single, single], [None], [float('nan')], [float('inf')], [-100], [True]):
        try:
            if len(bad) != 1:
                bootstrap(bad)
            else:
                Contrast('bad', 'a', bad[0], 1)
        except ValueError:
            continue
        raise AssertionError('entered bootstrap with invalid data')
    require(spearman([single, Contrast('tied', 'b', 2, 3)]) is None, 'constant rank')
    print('controls: 27 clustered draws, 7 malformed inputs, constant-rank abstention')


def legacy():
    base = archive()
    records, eligible = roster(base)
    forecasts = identifiers(base, 'eval/graph-mag-predictions')
    scores = {}
    for mid, price in forecasts.items():
        exact(price, meas_pct=eligible[mid]['meas_pct'])
        scores[mid] = Contrast(mid, price['problem'], float(price['id_anchored_pct']), float(price['meas_pct']))
    published = strict_json(base, 'graph-mag-bootstrap')
    original = bootstrap(list(scores.values()), seed=20261216, repeats=2000, sort=False)
    for index, label in enumerate(('rows', 'problems')):
        stored = published[label + '_id_minus_zero']
        require(original[label] == published[label], label)
        np.testing.assert_allclose([original['gaps'][index], *original['intervals'][index]],
                                   [stored['point'], *stored['ci95']], rtol=0, atol=1e-14)
    print('legacy points and 95% intervals reproduced; independent checks below')
    blocks = id_sets(base)
    spill = set().union(*(collisions(eligible, dict(enumerate(pool))).keys() for pool in blocks.values()))
    folds = training(base, records)
    local = set()
    for family, fit in folds.items():
        test = {mid: row for mid, row in eligible.items() if row['family'] == family}
        local.update(collisions(test, {row['mid']: keys(row) for row in fit}))
    external = scores.keys() - spill
    neither = external - local
    measured = {mid for mid in neither if forecasts[mid]['noise_is_floor'] == '1'
                and 'null_failed' not in eligible[mid]['tags']}
    whole = {scores[mid].problem for mid in spill}
    for name, subset in [('prior-camp', scores.keys() - collisions(eligible, dict(enumerate(blocks['camp-kept']))).keys()),
                         ('external', external), ('external-and-fold', neither), ('measured', measured),
                         ('whole', {mid for mid in neither if scores[mid].problem not in whole})]:
        show(name, bootstrap([scores[mid] for mid in sorted(subset)]))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--legacy', action='store_true')
    args = parser.parse_args()
    controls()
    if args.legacy:
        legacy()
