"""Usage: tools/gfx1201_10/cpu.sh -m unittest cpu11.test_contrast."""

import json
import math
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from cpu11 import contrast, w2, wire


def measure(phase, guard=0):
    case = dict(id='test', code='0123')
    values = [0, -.05, guard, -.02, -.05, 0]
    times = [math.exp(values[arm]) for _, _, arm in wire.slots(case, phase)]
    return contrast.measure(case, dict(id='test', phase=phase, event_us=times, enqueue_us=times))


class ContrastTest(unittest.TestCase):
    def test_arm_order_and_within(self):
        for phase in wire.EVENTS:
            row = measure(phase)
            self.assertAlmostEqual(row['deltas']['J/H']['log_ratio'], -.03)
            self.assertAlmostEqual(row['deltas']['H/G']['log_ratio'], -.02)
            self.assertAlmostEqual(row['deltas']['B/N']['log_ratio'], -.05)
            self.assertEqual(row['deltas']['U/N']['floor'], 0)

    def test_controls_require_two_passes(self):
        first = {key: measure('first') for key in range(4)}
        second = {key: measure('repeat') for key in first}
        first[0] = measure('first', .09)
        one = contrast.panel(first, second)
        self.assertTrue(one['controls_clear'])
        self.assertEqual(one['rows'][0]['G/N']['between'], .035)
        self.assertTrue(one['rows'][0]['B/N']['resolved'])
        self.assertFalse(one['rows'][0]['J/H']['resolved'])
        second[0] = measure('repeat', .06)
        self.assertEqual(contrast.panel(first, second)['failures'], [['G/N', 0]])
        with self.assertRaises(ValueError):
            contrast.panel(first, {})

    def test_profile_ordinals(self):
        rows = [(json.dumps(dict(ordinal=index, counters={'GL2C_MISS': index})) + '\n').encode()
                for index in range(1, 761)]
        self.assertEqual(w2.selected(b''.join(rows))['GL2C_MISS'], list(range(45, 761, 5)))
        for malformed in [rows[1:], rows[:3] + rows[2:-1], rows[:-1] + [rows[-1].replace(b'760}', b'true}')]]:
            with self.assertRaises(ValueError):
                w2.selected(b''.join(malformed))

    def test_counter_signal_must_beat_controls_twice(self):
        case = dict(code='321')
        runs = []
        for phase in wire.COUNTERS:
            values = [0, 10, 2, 10, 10, 4]
            runs.append({'metric': [values[arm] for _, _, arm in wire.slots(case, phase)]})
        evidence = w2.shifts(case, runs)['metric']['stable_sign']
        self.assertEqual(evidence['H/G'], 1)
        self.assertIsNone(evidence['J/H'])
        runs[1]['metric'] = [0] * 144
        self.assertIsNone(w2.shifts(case, runs)['metric']['stable_sign']['H/G'])
