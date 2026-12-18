#!/usr/bin/env python3
"""Usage: python3 -B tools/review10_regular.py [result_revision] (S24; no GPU)."""

import json
from statistics import median
import sys

import numpy as np
from scipy.stats import rankdata, spearmanr

from review9_clock import blob, require


def correlations(rows):
    ranks = rankdata(rows, method='average', axis=-2)
    ranks -= (rows.shape[-2] + 1) / 2
    norms = np.linalg.norm(ranks, axis=-2, keepdims=True)
    require(np.all(norms > 0), 'constant bootstrap column')
    ranks /= norms
    return np.sum(ranks[..., :1] * ranks[..., 1:], axis=-2)


def intervals(rows):
    rng = np.random.default_rng(10036)
    draws = np.concatenate([correlations(rows[rng.integers(len(rows), size=(100, len(rows)))])
                            for _ in range(100)])
    return correlations(rows), np.percentile(draws, [2.5, 97.5], axis=0).T


def extract(revision):
    rows = json.loads(blob(revision, 'graph/eval10/l2-plan.json'))['rows']
    events = json.loads(blob(revision, 'graph/eval10/l2-trace.json'))['rows']
    labels = list(map(json.loads, blob(revision, 'graph/eval10/l2-labels.jsonl').splitlines()))
    additions = []
    for row, label in zip(rows, labels, strict=True):
        require(row['id'] == label['case'], 'registration order')
        if row['natural'] != 1:
            continue
        cell = row['cell']
        space = row['tiles'] * cell['MT0'] * cell['MT1'] * 4 * 2
        require(row['parts'] == 2 and label['workspace_bytes'] == [0, space], row['id'])
        slots = events[row['id']]['pairs']['ST'][0]
        blocks = np.array(slots).reshape(8, 4)
        blocks[1::2] = blocks[1::2, [1, 0, 3, 2]]
        base = median((blocks[:, 0] + blocks[:, 3])/2)
        after = median((blocks[:, 1] + blocks[:, 2])/2)
        require(label['first']['median_us'] == [base, after], row['id'])
        additions.append((after - base, space, base))
    return np.array(additions)


def audit(revision):
    rows = extract(revision)
    point, bounds = intervals(rows)
    report = json.loads(blob(revision, 'graph/eval10/l2-score.json'))['regularity']
    require(len(rows) == report['n'] == 1574 and report['seed'] == 10036 and report['draws'] == 10000 and
            report['confirmed'] == bool(bounds[0, 0] > .5), 'S24 test')
    for index, key in enumerate(('added_workspace_bytes', 'base_us')):
        result = report[key]
        require(result['defined_draws'] == 10000 and np.allclose([point[index], *bounds[index]],
                [result['rho'], *result['interval95']], rtol=0, atol=1e-12), key)
    print(len(rows), 'additions; added us vs workspace, base us:', point, bounds, 'pass', bounds[0, 0] > .5)


if __name__ == '__main__':
    tied = np.random.default_rng(1).integers(0, 5, size=(10, 80, 3))
    require(np.allclose(correlations(tied), [spearmanr(sample).statistic[0, 1:] for sample in tied],
                        rtol=0, atol=1e-14), 'tied ranks')
    print('ten synthetic tied-rank checks passed')
    if len(sys.argv) > 1:
        audit(sys.argv[1])
