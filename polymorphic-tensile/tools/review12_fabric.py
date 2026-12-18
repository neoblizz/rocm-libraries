#!/usr/bin/env python3
"""Usage: OPENBLAS_NUM_THREADS=1 python3 -B tools/review12_fabric.py FABRIC_REV (exposed T19 only)."""

import json
import math
import sys

import numpy as np
from scipy.stats import rankdata

from review9_clock import blob, require, sha


def rows(raw):
    lines = raw.splitlines()
    result = {row['case']: row for row in map(json.loads, lines)}
    require(len(result) == len(lines), 'duplicate input')
    return result


def estimate(data):
    quantity, error = data[..., 0], data[..., 1]
    left, right = (rankdata(vector, axis=-1) for vector in (quantity, error))
    left -= left.mean(axis=-1, keepdims=True)
    right -= right.mean(axis=-1, keepdims=True)
    rho = (left * right).sum(axis=-1) / np.sqrt((left**2).sum(axis=-1) * (right**2).sum(axis=-1))
    return np.stack([np.median(quantity, axis=-1), rho], axis=-1)


def audit(revision):
    reports = json.loads(blob(revision, 'graph/fabric12/sign.json'))['panels']
    for panel in ('l7', 'l8', 'l9'):
        prefix = 'graph/attr11/t19/' + panel + 'a-'
        report = reports[panel.upper() + 'A']
        raw = blob(revision, 'graph/fabric12/' + panel + 'a-visits.jsonl')
        require(sha(raw) == report['visits_sha256'], 'unbound visits')
        visits = rows(raw)
        prices = rows(blob('972265e34ed', prefix + 'predicted.jsonl'))
        reads = rows(blob('972265e34ed', prefix + 'r.jsonl'))
        labels = rows(blob('972265e34ed', 'graph/eval11/' + panel + '-labels.jsonl'))
        require(prices.keys() == reads.keys() and visits.keys() == {case for case in reads if not reads[case]['invalid']},
                'support drift')
        data = []
        for case in sorted(visits):
            sample = np.asarray(visits[case]['counts'])
            require(sample.shape == (6, 6) and sample.dtype.kind in 'iu' and sample.min() >= 0, 'bad visit')
            main = sample[:, 2:4] - sample[:, :2]
            total = main + sample[:, 4:]
            checks = np.column_stack([total.sum(axis=1), total, main[:, 0]])
            require(np.array_equal(np.median(checks, axis=0), reads[case]['change'][:4]), 'paired counts')
            price = prices[case]
            outside = np.median(total.sum(axis=1) - main[:, 0]) * 1e6 / price['padded']
            error = math.log1p(labels[case]['observed'] / 100) - math.log1p(price['delta_pct']['F2+GA3'] / 100)
            data.append([outside, error])
        data = np.array(data)
        generator = np.random.default_rng(11114)
        draws = np.concatenate([estimate(data[generator.integers(len(data), size=(100, len(data)))])
                                for _ in range(100)])
        result = np.vstack([estimate(data), np.quantile(draws, [.025, .975], axis=0)])
        expected = [report['sign'][key] for key in ('median', 'rho')]
        reference = np.array([[entry['estimate'], *entry['interval95']] for entry in expected]).T
        print(panel, len(visits), '/', len(prices), 'median and rho (point, lower, upper)', result.round(6).tolist())
        require(np.allclose(result, reference, rtol=0, atol=1e-10), 'independent sign replay mismatch')


if __name__ == '__main__':
    audit(*sys.argv[1:])
