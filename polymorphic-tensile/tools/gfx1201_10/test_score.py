#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools:tools/demand python3 -B -m unittest gfx1201_10.test_score."""

import math
import unittest

from gfx1201_10.score import PRIMARY, between_runs, bootstrap, classify, gains, process_clocks, recover


def raw(value, floor=0.005):
    return dict(log_ratio=value, floor=floor)


class Resolution(unittest.TestCase):
    def test_process_accounting_keeps_clocks_separate(self):
        chunks = [dict(chunk='one', first='first', last='next', lock_s=6.0),
                  dict(chunk='two', first='last', last='last', lock_s=11.0)]
        rows = [dict(chunk='one', t0=2, dt=3), dict(chunk='one', t0=8, dt=1), dict(chunk='two', t0=11, dt=2)]
        clocks = process_clocks(chunks, rows)
        self.assertEqual([row['wall_receipts_s'] for row in clocks['spans']], [7, 2])
        self.assertEqual((clocks['longer_wall_spans'], clocks['wall_elapsed_s']), (1, 11))

    def test_floor_uses_only_paired_active_bodies(self):
        def row(value, cohort='active'):
            return dict(cohort=cohort, deltas={PRIMARY: raw(value)})

        main = dict(first=row(-0.02), second=row(0.01), control=row(0.1, 'control'), alone=row(1))
        replicas = dict(first=row(0.02), second=row(0.03), control=row(0.9, 'control'))
        term = between_runs(main, replicas)[PRIMARY]
        self.assertEqual(term['n'], 2)
        self.assertAlmostEqual(term['floor'], 0.03)
        with self.assertRaisesRegex(ValueError, 'missing active replicas'):
            between_runs(main, dict(control=replicas['control']))

    def test_small_needs_a_resolved_same_sign_replica(self):
        for replica in (None, raw(-0.04), raw(0.01), raw(0.02, 0.03)):
            self.assertFalse(classify(raw(0.02), replica, 0.01)['resolved'])
        self.assertTrue(classify(raw(0.02), raw(0.012), 0.01)['resolved'])
        self.assertFalse(classify(raw(0.01), raw(0.04), 0.01)['resolved'])
        self.assertFalse(classify(raw(0.02), raw(0.03), 0.01)['magnitude'])

    def test_three_percent_is_latency_not_log_units(self):
        self.assertFalse(classify(raw(-0.03), None, 0.01)['resolved'])
        self.assertTrue(classify(raw(0.03), None, 0.01)['resolved'])
        self.assertTrue(classify(raw(math.log(0.969)), None, 0.01)['resolved'])

    def test_unresolved_gain_counts_against_precision(self):
        hits = [classify(raw(-0.04), None, 0.01)] * 16
        misses = [classify(raw(-0.02), None, 0.01)] * 4
        prices = [-0.02] * 19 + [-0.021]
        score = gains(list(range(20)), hits + misses, prices, 0.01)
        self.assertEqual(score['precision'], 0.8)
        self.assertEqual(score['s94_ids'], [19])
        self.assertFalse(gains(range(19), hits + misses[:3], prices[:19], 0.01)['precision_gate'])
        self.assertFalse(gains(range(20), hits[:-1] + misses + misses[:1], prices, 0.01)['precision_gate'])
        self.assertIsNone(gains([0], hits[:1], [0], 0.01)['precision'])

    def test_abstention_does_not_buy_parity(self):
        labels = {PRIMARY: classify(raw(0.05), None, 0.01), 'col/on': classify(raw(0.02), None, 0.01),
                  'col/strict': classify(raw(-0.05), None, 0.01)}
        row = dict(id='body', null_median=0, proposal='col', deltas=labels)
        result = recover([row])
        self.assertEqual((result['opportunities'], result['parity'], result['unresolved_outside']), (1, 0, 1))
        labels['col/on'] = classify(raw(0.02, 0.025), None, 0.01)
        result = recover([row])
        self.assertEqual((result['between_parity'], result['parity'], result['strict_check']), (0, 1, 1))
        labels[PRIMARY] = classify(raw(0.02), None, 0.01)
        self.assertEqual(recover([row])['opportunities'], 0)

    def test_primary_is_paired_difference_of_medians_not_median_of_differences(self):
        actual = [0.01, 0.02, 0.05] * 80
        forecast = [0.01, 0, 0.04] * 80
        primary = bootstrap(actual, forecast)
        self.assertAlmostEqual(primary['difference_of_medians'], -0.01)
        self.assertTrue(primary['passed'])
        self.assertFalse(bootstrap(actual, [0] * 240)['passed'])
        with self.assertRaisesRegex(ValueError, 'incomplete primary'):
            bootstrap(actual[:-1], forecast[:-1])
