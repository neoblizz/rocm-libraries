#!/usr/bin/env python3
"""Usage: tools/gfx1201_10/cpu.sh -m unittest gfx1201_10.test_followup."""

import math
import unittest

from gfx1201_10.confirm_score import comparison
from gfx1201_10.traversal_predict import PAIR
from gfx1201_10.traversal_receipt import SLOTS
from gfx1201_10.traversal_score import measure


class Resolution(unittest.TestCase):
    def test_repeat_never_picks_the_more_favorable_confirmation(self):
        first = dict(log_ratio=0.02, floor=0.005)
        released = dict(log_ratio=0.02, floor=0.01, between=0.01, resolved=True)
        repeat = dict(log_ratio=-0.02, floor=0.005)
        evidence = comparison(first, repeat, released, 0.03)
        self.assertTrue(evidence['first_clear'] and evidence['released_s93'] and evidence['opposite'])
        self.assertFalse(evidence['first_s93'] or evidence['full_s93'] or evidence['both'])
        repeat['log_ratio'] = 0.015
        evidence = comparison(first, repeat, released, 0.03)
        self.assertTrue(evidence['full_s93'] and evidence['both'])
        self.assertFalse(evidence['full_floor_sensitivity'])

    def test_three_cycles_use_one_median_over_all_eighteen_blocks(self):
        case = dict(id='w000', uid='fixture', cohort='multi')
        events = []
        for factors in ([1.0] * 4 + [3.0] * 2, [1.0] * 4 + [3.0] * 2, [3.0] * 6):
            for block, slot, arm in SLOTS:
                events.append((factors[block] if arm == 1 else 1.0) * (2 if slot < 3 else 0.5))
        row = dict(event_us=events, enqueue_us=[1.] * len(events))
        result = measure(case, row)
        self.assertEqual(result['repeat_count'], 18)
        self.assertAlmostEqual(result['deltas'][PAIR]['log_ratio'], math.log(3.0))
        self.assertAlmostEqual(result['deltas'][PAIR]['floor'], math.log(4.0))
        self.assertEqual(result['noise_sd'], 0)
        with self.assertRaises(ValueError):
            measure(case, dict(row, event_us=events[:-1]))
