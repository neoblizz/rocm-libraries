#!/usr/bin/env python3
"""Usage: tools/codex_review_score6.py (CPU fixtures). Import paired and score to check frozen outcomes."""

from collections import defaultdict
from math import isclose
import re
import unittest

import numpy as np

from graph_origami.evidence import require


def slots(lines, *, hot, split=False):
    """Decode measured slots, requiring exactly the frozen order, batch size and final counters."""
    count = 8 if split else 10
    require(len(lines) == count * 4 + 1 and (hot == 48 if split else 4 <= hot <= 128), 'slot count or hot count')
    totals = [1, 1]
    host, blocks = [], []
    for ordinal, line in enumerate(lines[:-1]):
        block, slot = divmod(ordinal, 4)
        if not slot:
            blocks.append([[], []])
        arm = int('01101001'[ordinal % 8])
        totals[arm] += hot + 4
        prefix = f'SLOT {block} {slot} {arm} {hot}'
        if split:
            prefix += f' {totals[arm]} {arm * totals[arm]}'
        match = re.fullmatch(prefix + r' ((?:0|[1-9]\d*)\.\d{9})' * 2, line, re.ASCII)
        require(match, 'wrong slot or repeat')
        event, enqueue = map(float, match.groups())
        require(0 < event < 1e6 and 0 < enqueue < 1e6, 'invalid duration')
        blocks[-1][arm].append(event)
        host.append(enqueue / event)
    require(lines[-1] == ('END 833 0 833 833' if split else 'END'), 'wrong final counters')
    return blocks, host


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


def score(rows, method, unit, *, seed=5105, repeats=10000, baseline='zero', panel_order=False, counts=False):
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
    ordered = [np.asarray(groups[key]) for key in (groups if panel_order else sorted(groups))]
    loss, control, pred, obs = np.array([np.median(part[:, :4], axis=0) for part in ordered]).T
    masses = np.array([part[:, 4:].mean(axis=0) for part in ordered])
    sign, size, hit, close = masses.mean(axis=0)
    rho = float(np.corrcoef(ranks(pred), ranks(obs))[0, 1]) if np.ptp(pred) and np.ptp(obs) else None
    draw = np.random.default_rng(seed).integers(len(groups), size=(repeats, len(groups)))
    boot = np.median(loss[draw], axis=1)
    gaps = boot - np.median(control[draw], axis=1)
    intervals = {}
    for index, key in enumerate(('sign', 'magnitude')):
        resolved = masses[:, index][draw].sum(axis=1)
        correct = masses[:, index + 2][draw].sum(axis=1)
        defined = resolved > 0
        if counts:
            intervals[key + '_counts'] = dict(resolved_mass=float(masses[:, index].sum()),
                                               hit_mass=float(masses[:, index + 2].sum()),
                                               defined_draws=int(defined.sum()))
        intervals[key + '_ci'] = np.quantile(resolved / len(groups), [.025, .975]).tolist()
        intervals[key + '_accuracy_ci'] = (np.quantile(correct[defined] / resolved[defined], [.025, .975]).tolist()
                                           if defined.any() else None)
    return dict(units=len(groups), loss=float(np.median(loss)), control=float(np.median(control)),
                loss_ci=np.quantile(boot, [.025, .975]).tolist(), **intervals,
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
        uid = score(self.rows, 'test', 'uid', counts=True)
        self.assertEqual((problem['sign_resolved'], problem['magnitude_resolved']), (.75, .5))
        self.assertEqual((uid['sign_resolved'], uid['magnitude_resolved']), (2/3, .5))
        self.assertEqual((problem['sign_accuracy'], problem['within_floor']), (2/3, .5))
        self.assertEqual((uid['sign_accuracy'], uid['within_floor']), (.5, 1/3))
        self.assertEqual(uid['magnitude_counts']['hit_mass'], .5)
        self.assertEqual(uid['magnitude_counts']['resolved_mass'], 1.5)
        self.assertTrue(0 < uid['magnitude_counts']['defined_draws'] < 10000)
        none = score(self.rows[2:3], 'test', 'uid', counts=True)
        self.assertEqual(none['sign_counts'], dict(resolved_mass=0, hit_mass=0, defined_draws=0))
        self.assertIsNone(none['sign_accuracy_ci'])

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

    def test_slots(self):
        for split in (False, True):
            lines, totals = [], [1, 1]
            for block in range(8 if split else 10):
                for slot, arm in enumerate((1, 0, 0, 1) if block % 2 else (0, 1, 1, 0)):
                    totals[arm] += 52
                    counts = f' {totals[arm]} {totals[arm] * arm}' if split else ''
                    lines.append(f'SLOT {block} {slot} {arm} 48{counts} {1 + arm}.000000000 0.100000000')
            lines.append(f'END {totals[0]} 0 {totals[1]} {totals[1]}' if split else 'END')
            blocks, host = slots(lines, hot=48, split=split)
            self.assertEqual(len(host), 4 * len(blocks))
            self.assertEqual(paired(blocks, len(blocks))['observed'], 100)
            for broken in (lines[:-1], lines[1:], [lines[1], *lines[1:]],
                           [lines[0].replace(' 48 ', ' 47 '), *lines[1:]],
                           [lines[0].replace('1.000000000', 'nan'), *lines[1:]]):
                with self.assertRaises(ValueError):
                    slots(broken, hot=48, split=split)


if __name__ == '__main__':
    unittest.main()
