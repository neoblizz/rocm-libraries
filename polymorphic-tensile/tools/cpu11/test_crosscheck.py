"""Usage: tools/gfx1201_10/cpu.sh -m unittest cpu11.test_crosscheck. No observed labels."""

from pathlib import Path
import sys
import unittest

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from cpu11 import contrast, crosscheck, evaluate, heldout, wire
from cpu11.test_w_score import mock_panel


class CrosscheckTest(unittest.TestCase):
    def test_mirror_decoder_reproduces_the_slot_observer(self):
        random = np.random.default_rng(2026)
        for phase in wire.EVENTS:
            case = dict(id='synthetic', code='fixed')
            row = dict(id=case['id'], phase=phase, event_us=random.lognormal(size=144), enqueue_us=[1.] * 144)
            result = contrast.measure(case, row)
            order = wire.order(case, phase)
            natural = crosscheck.observation(row, order, result)
            self.assertAlmostEqual(natural, result['deltas']['B/N']['log_ratio'])
            with self.assertRaisesRegex(ValueError, 'mirror'):
                crosscheck.observation(row, order[::-1], result)
            result['deltas']['J/B']['floor'] += .001
            with self.assertRaisesRegex(ValueError, 'J/B'):
                crosscheck.observation(row, order, result)
            with self.assertRaises(ValueError):
                crosscheck.centers([1.] * 143, order)
            with self.assertRaisesRegex(ValueError, 'nonpositive'):
                crosscheck.centers([1.] * 143 + [0.], order)

    def test_sorted_bootstrap_reproduces_two_unequal_losses(self):
        cases, prices, first, repeat = mock_panel()
        random = np.random.default_rng(2026)
        natural = list(random.normal(-.04, .015, 96))
        estimates = []
        for index, label in enumerate(natural):
            first[index]['deltas']['B/N']['log_ratio'] = label
            proposal = prices[index]['contrasts']['B/N']['log_ratio']
            proposal['total'] = random.uniform(-.06, -.02)
            estimates.append(proposal)
        result = evaluate.evaluate(cases, prices, first, repeat, heldout.PRIMARY['seed'])
        crosscheck.primary(natural, estimates, result)
        with self.assertRaisesRegex(ValueError, 'population'):
            crosscheck.primary(natural[1:], estimates, result)
        with self.assertRaisesRegex(ValueError, 'decision'):
            crosscheck.primary(natural, estimates, dict(result, passed=not result['passed']))
        result['comparison']['issue']['interval'][1] += .0001
        with self.assertRaisesRegex(ValueError, 'issue'):
            crosscheck.primary(natural, estimates, result)
