#!/usr/bin/env python3
"""Usage: tools/codex_review_score6.py (CPU fixtures). Import paired and score to check frozen outcomes."""

from collections import defaultdict
from math import isclose
import unittest

import numpy as np

from graph_origami.evidence import require


def paired(blocks, count=8):
    times = np.asarray(blocks)
    require(times.shape == (count, 2, 2) and times.dtype.kind in 'fi' and np.isfinite(times).all()
            and times.min() > 0, 'missing or invalid mirror')
    means = times.mean(axis=2)
    ratios = means[:, 1] / means[:, 0]
    floor = np.median(np.ptp(times, axis=2) / means, axis=0).max()
    return dict(observed=float(100 * (np.median(ratios) - 1)), floor=float(100 * floor),
                sd=float(100 * np.std(ratios, ddof=1)))


def ranks(values):
    smaller = (values[:, None] > values).sum(axis=1)
    equal = (values[:, None] == values).sum(axis=1)
    return smaller + (equal + 1) / 2


def score(rows, method, unit, *, seed=5105, repeats=10000, baseline='zero'):
    """Check a single common-support population; row-level signed changes and floors are in pp."""
    require(rows and len({row['arch'] for row in rows}) == 1 and len({row['problem'] for row in rows}) == len(rows),
            'missing support, pooled architectures or duplicate problems')
    groups = defaultdict(list)
    for row in rows:
        require(row[unit] and row['uid'] and row['problem'] and row['prices']['zero'] == 0, 'missing identity or zero')
        pred, ref, obs, floor = row['prices'][method], row['prices'][baseline], row['observed'], row['floor']
        values = [pred, ref, obs, floor]
        require(all(isinstance(value, (int, float)) and not isinstance(value, bool) and np.isfinite(value)
                    for value in values) and min(pred, ref, obs) > -100 and floor >= 0, 'invalid support')
        loss, control = np.abs(np.log1p(np.array([pred, ref]) / 100) - np.log1p(obs / 100))
        sign, size = abs(obs) > floor, abs(obs) > 2 * floor
        groups[row[unit]].append([loss, control, pred, obs, sign, size, sign and obs * pred > 0,
                                  size and abs(obs - pred) <= floor])
    ordered = [np.asarray(groups[key]) for key in sorted(groups)]
    loss, control, pred, obs = np.array([np.median(part[:, :4], axis=0) for part in ordered]).T
    sign, size, hit, close = np.mean([part[:, 4:].mean(axis=0) for part in ordered], axis=0)
    rho = float(np.corrcoef(ranks(pred), ranks(obs))[0, 1]) if np.ptp(pred) and np.ptp(obs) else None
    draw = np.random.default_rng(seed).integers(len(groups), size=(repeats, len(groups)))
    gaps = np.median(loss[draw], axis=1) - np.median(control[draw], axis=1)
    return dict(units=len(groups), loss=float(np.median(loss)), control=float(np.median(control)),
                gap=float(np.median(loss) - np.median(control)), ci=np.quantile(gaps, [.025, .975]).tolist(),
                rank=rho, sign_resolved=float(sign), magnitude_resolved=float(size),
                sign_accuracy=float(hit / sign) if sign else None, within_floor=float(close / size) if size else None)


class Checks(unittest.TestCase):
    def setUp(self):
        values = [('u1', 10, 3, 9), ('u1', -6, 3, -10), ('u2', -4, 5, 0), ('u3', 12, 2, -12)]
        self.rows = [dict(arch='fixture', problem=str(index), uid=uid, observed=obs, floor=floor,
                          prices=dict(test=estimate, perfect=obs, zero=0))
                     for index, (uid, obs, floor, estimate) in enumerate(values)]

    def test_resolved(self):
        problem = score(self.rows, 'test', 'problem')
        uid = score(self.rows, 'test', 'uid')
        self.assertEqual((problem['sign_resolved'], problem['magnitude_resolved']), (.75, .5))
        self.assertEqual((uid['sign_resolved'], uid['magnitude_resolved']), (2/3, .5))
        self.assertEqual((problem['sign_accuracy'], problem['within_floor']), (2/3, .5))
        self.assertEqual((uid['sign_accuracy'], uid['within_floor']), (.5, 1/3))

    def test_paired_loss(self):
        perfect = score(self.rows, 'perfect', 'uid')
        self.assertTrue(isclose(perfect['rank'], 1) and perfect['ci'][1] < 0 and perfect['loss'] == 0)
        self.assertEqual(perfect, score(self.rows[::-1], 'perfect', 'uid'))
        zero = score(self.rows, 'zero', 'problem')
        self.assertIsNone(zero['rank'])
        self.assertEqual(zero['ci'], [0, 0])
        self.assertEqual(ranks(np.array([2, -1, 2, 2, 4])).tolist(), [3, 1, 3, 3, 5])

    def test_refusals(self):
        for rows in (self.rows * 2, self.rows[:-1] + [self.rows[-1] | dict(arch='other')],
                     [self.rows[0] | dict(floor=None)], [self.rows[0] | dict(observed=float('nan'))]):
            with self.assertRaises(ValueError):
                score(rows, 'test', 'uid')
        block = [[[9, 11], [22, 18]]]
        self.assertEqual(paired(block * 8), dict(observed=100, sd=0, floor=20))
        with self.assertRaises(ValueError):
            paired(block * 7)


if __name__ == '__main__':
    unittest.main()
