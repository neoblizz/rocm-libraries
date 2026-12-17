"""Usage: PYTHONPATH=tools:tools/demand python3 -BO -m unittest detaxis.test_timing."""

from copy import deepcopy
import unittest

from detaxis.forecast import ARMS, METHODS, OUT, PAIRS, contrasts
from detaxis.frame import ORDER
from detaxis.timing import observe, summarize
from guard import read


def synthetic():
    slots = []
    for block, order in enumerate(ORDER * 2):
        for position, arm in enumerate(order + order[::-1]):
            time = (100, 80, 105)[arm] * (0.99 if position < 3 else 1.01)
            slots.append(dict(block=block, slot=position, arm=ARMS[arm], elapsed=time, enqueue=0.5))
    return slots


class TimingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = read(OUT / 'freeze.json')['rows']
        cls.prices = cls.rows[0]['contrasts']

    def test_frozen_contrasts(self):
        self.assertEqual(len(self.rows), 16)
        for row in self.rows:
            self.assertEqual(contrasts(row['endpoints']), row['contrasts'])
            for pair in PAIRS:
                self.assertEqual(row['contrasts'][pair]['delta_pct'], dict.fromkeys(METHODS, 0.))
        endpoints = deepcopy(self.rows[0]['endpoints'])
        for name, cost in zip(ARMS, (100, 80, 120), strict=True):
            endpoints[name]['cycles']['ext'] = cost
        self.assertEqual(contrasts(endpoints)['e1/off']['delta_pct']['ext'], 20.)
        self.assertEqual(contrasts(endpoints)['e1/uso1']['delta_pct']['ext'], 50.)
        for invalid in (None, float('inf'), float('nan'), -1, 0, True):
            endpoints['e1']['cycles']['ext'] = invalid
            with self.assertRaises(ValueError):
                contrasts(endpoints)
        with self.assertRaises(ValueError):
            contrasts({'off': endpoints['off']})

    def test_palindrome(self):
        data = observe(synthetic(), self.prices)
        for pair, expected in zip(PAIRS, (5., 31.25, -20.), strict=True):
            result = data['contrasts'][pair]
            self.assertAlmostEqual(result['observed'], expected)
            self.assertAlmostEqual(result['floor'], 2.)
            self.assertEqual(result['sd_pct'], 0.)
            self.assertTrue(result['review'] and result['magnitude_resolved'])
        cases = [dict(row, **data) for row in self.rows[:2]]
        summary = summarize(cases, 'e1/off')
        self.assertEqual(summary['direction'], {'slower': 2})
        self.assertEqual(summary['gaps']['ext-zero']['ci'], [0., 0.])
        with self.assertRaises(ValueError):
            summarize(cases + cases, 'e1/off')

    def test_no_noise_pruning(self):
        slots = synthetic()
        slots[0]['elapsed'] *= 100
        result = observe(slots, self.prices)['contrasts']['e1/off']
        self.assertAlmostEqual(result['observed'], 5.)
        self.assertGreater(result['sd_pct'], 20.)
        self.assertFalse(result['review'])
        self.assertEqual(len(result['ratios']), 12)

    def test_reject_bad_slots(self):
        slots = synthetic()
        for bad in (slots[1:], slots * 2, slots[::-1], [slots[1], *slots[1:]],
                    [dict(slots[0], elapsed=float('nan')), *slots[1:]]):
            with self.assertRaises(ValueError):
                observe(bad, self.prices)
