#!/usr/bin/env python3
"""Usage: python3 -B -m unittest discover -s polymorphic-tensile/tools/demand -p test_evaluate.py."""

from math import log1p
from pathlib import Path
from statistics import median
import sys
import unittest

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from attribution import decompose, projection
from evaluate import DRAWS, SEED, distribution, missed_signal, observation, rank_samples, rate, summarize
from graph_origami.score import midranks


def price():
    off = dict(stock=100, reuse=200, traffic=200, ext=200, demand=200)
    on = dict(stock=100, reuse=210, traffic=210, ext=210, demand=210)
    return dict(id='test', uid='sku', index=4, symbol='sym', text='text', stratum='low', problem='shape',
                refusal=None, off=dict(cycles=off), on=dict(cycles=on), l2_label=True, **decompose(off, on))


class Score(unittest.TestCase):
    def test_prices(self):
        row = price()
        frame = dict(rows=[row], counts=dict(distinct=1), panel='test', model='test', gate='test')
        report = projection(frame)
        self.assertEqual(report['primary'], 'ext')
        self.assertEqual(report['rows'][0]['mechanisms'], ['reuse'])
        self.assertEqual(report['rows'][0]['ext_minus_stock_pp'], 5)
        for field, value in [('ext_specific', False), ('delta_pct', {}), ('ext_minus_stock_pp', 0)]:
            with self.assertRaises(ValueError):
                projection(dict(frame, rows=[dict(row, **{field: value})]))
        for value in (None, float('nan'), 210.01, 0):
            with self.assertRaises(ValueError):
                decompose(row['off']['cycles'], dict(row['on']['cycles'], demand=value))

    def test_floors_and_repeats(self):
        sample = dict(host=[.5] * 40, refusal=None, blocks=[[[99., 101.], [105., 105.]]] * 10)
        row = observation(price(), sample)
        self.assertAlmostEqual(row['observed'], 5.)
        self.assertEqual(row['floor'], 2.)
        for error in (dict(host=[1.] * 39), dict(blocks=sample['blocks'][:-1]), dict(refusal='REJECT'),
                      dict(host=[float('inf')] * 40)):
            with self.assertRaises(ValueError):
                observation(price(), dict(sample, **error))
        with self.assertRaises(ValueError):
            observation(dict(price(), refusal='REJECT'), sample)

    def test_midrank_bootstrap(self):
        values = np.array([1., -2., 1., 8., 0.])
        draws = np.random.default_rng(3).integers(5, size=(100, 5))
        reference = np.array([midranks(values[indices]) - 3 for indices in draws])
        np.testing.assert_array_equal(rank_samples(values, draws), reference)

    def test_paired_estimand(self):
        methods = ['zero', 'stock', 'ext']
        rows = [dict(uid=number, problem=number, refusal=None, observed=actual, floor=1.,
                     ext_specific=True, prices=dict(zero=0., stock=0., ext=predicted))
                for number, (actual, predicted) in enumerate([(1., 20.), (-4., -4.5), (10., .5)])]
        rows.append(dict(uid=10, problem=10, refusal='REJECT', ext_specific=False))
        result = summarize(rows, 'uid', methods)
        self.assertEqual(summarize(rows, 'problem', methods), result)
        self.assertEqual(result['sign']['complete'], rate(2, 3))
        self.assertEqual(result['magnitude']['planned'], rate(2, 4))
        self.assertEqual(result['models']['ext']['correct_sign'], rate(2, 2))
        self.assertEqual(result['models']['ext']['within_floor'], rate(1, 2))
        self.assertIsNone(result['models']['zero']['rank']['spearman'])
        self.assertEqual(result['contrasts']['stock-zero']['ci'], [0., 0.])
        self.assertNotIn('ext-stock', result['contrasts'])
        loss = [abs(log1p(row['observed'] / 100) - log1p(row['prices']['ext'] / 100)) for row in rows[:-1]]
        baseline = [abs(log1p(row['observed'] / 100)) for row in rows[:-1]]
        expected = median(loss) - median(baseline)
        self.assertNotAlmostEqual(expected, median(np.subtract(loss, baseline)))
        self.assertAlmostEqual(result['contrasts']['ext-zero']['gap'], expected)
        distinct = summarize(rows[:-1], 'uid', methods, specific=True)
        self.assertAlmostEqual(distinct['contrasts']['ext-stock']['gap'], expected)
        with self.assertRaises(ValueError):
            summarize(rows + rows[:1], 'uid', methods)
        with self.assertRaises(ValueError):
            summarize([dict(rows[0], ext_specific=False)], 'uid', methods, specific=True)

    def test_resolution_boundaries(self):
        row = dict(uid='x', refusal=None, observed=-2., floor=1., prices={'zero': 0., 'stock': -2.})
        result = summarize([row], 'uid', ['zero', 'stock'])
        self.assertEqual(result['models']['stock']['correct_sign']['ci'][1], 1.)
        self.assertIsNone(result['models']['stock']['within_floor']['ci'])
        self.assertEqual(result['models']['zero']['correct_sign']['fraction'], 0.)
        self.assertEqual(result['models']['zero']['correct_sign']['ci'][0], 0.)

    def test_signed_resolution_and_stratified_gap(self):
        rows = [dict(uid=str(number), refusal=None, stratum='low' if number < 4 else 'inactive',
                     axis='M' if number % 2 else 'N', l2_label=number % 2 == 1,
                     observed=delta, floor=1., log_ratio=log1p(delta / 100.))
                for number, delta in enumerate((-3., 1., 2., 4., -.1, .2, -.3, .4))]
        rows.append(dict(rows[0], uid='unpriced', refusal='stock_rejected', log_ratio=None))
        report = missed_signal(rows)
        active = report['strata']['active']
        self.assertEqual(active['resolution']['1']['either']['planned'], rate(3, 5))
        self.assertEqual(active['resolution']['2']['faster']['complete'], rate(1, 4))
        self.assertEqual(active['resolution']['1']['slower']['complete'], rate(2, 4))
        self.assertEqual(active['resolution']['2']['slower']['complete'], rate(1, 4))
        rng = np.random.default_rng(SEED)
        samples = []
        for subset in (rows[:4], rows[4:8]):
            values = [abs(row['log_ratio']) for row in subset]
            samples.append(np.median(rng.choice(values, size=(DRAWS, 4)), axis=1))
        expected = np.percentile(samples[0] - samples[1], [2.5, 97.5])
        np.testing.assert_allclose(report['missed_signal']['ci'], expected)
        self.assertTrue(report['missed_signal']['positive_lower_bound'])
        with self.assertRaises(ValueError):
            distribution(rows + rows[:1], rng)


if __name__ == '__main__':
    unittest.main()
