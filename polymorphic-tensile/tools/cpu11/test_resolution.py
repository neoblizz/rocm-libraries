"""Usage: tools/gfx1201_10/cpu.sh -m unittest cpu11.test_resolution. Synthetic D25c controls."""

from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from cpu11 import resolution, wire


def sample(phase, clones, noise=.02, shift=0):
    rows = {}
    for key, clone in zip(resolution.IDS, clones, strict=True):
        ratios = {'U/N': clone, 'G/N': shift}
        deltas = {pair: dict(log_ratio=ratios.get(pair, 0), floor=noise) for pair in wire.PAIRS}
        rows[key] = dict(id=key, phase=phase, repeat_count=12, noise_sd=noise, deltas=deltas)
    return rows


class ResolutionTest(unittest.TestCase):
    def test_inclusive_both_pass_boundaries(self):
        first = sample('first', [.01] * 4)
        repeat = sample('repeat', [-.01] * 4)
        result = resolution.criterion(first, repeat)
        self.assertTrue(result['numerical_gate'])
        self.assertEqual(result['median_block_sample_sd'], [.02, .02])
        self.assertEqual(result['median_abs_log'], [.01, .01])
        self.assertEqual(result['median_abs_paired_gap'], .02)
        self.assertEqual(result['signed_median_gap'], .02)

    def test_no_sign_cancellation_or_cross_pass_pooling(self):
        first = sample('first', [0] * 4, .001)
        for repeat in (sample('repeat', [-.011, -.011, .011, .011]), sample('repeat', [0] * 4, .02001)):
            self.assertFalse(resolution.criterion(first, repeat)['numerical_gate'])

    def test_paired_gap_is_not_the_gap_of_signed_medians(self):
        first = sample('first', [0, .01, .01, .10])
        repeat = sample('repeat', [-.10, -.01, -.01, 0])
        result = resolution.criterion(first, dict(reversed(list(repeat.items()))))
        self.assertEqual(result['median_abs_log'], [.01, .01])
        self.assertAlmostEqual(result['median_abs_paired_gap'], .06)
        self.assertEqual(result['signed_median_gap'], .02)
        self.assertFalse(result['numerical_gate'])

    def test_endpoint_veto_and_incomplete_receipts(self):
        first = sample('first', [0] * 4, shift=.05)
        repeat = sample('repeat', [0] * 4, shift=.05)
        result = resolution.criterion(first, repeat)
        self.assertIn(['G/N', 'panel'], result['endpoint_vetoes'])
        self.assertFalse(result['numerical_gate'])
        for invalid in (dict(phase='first'), dict(repeat_count=11), dict(noise_sd=float('nan')), dict(id='s999')):
            with self.assertRaises(ValueError):
                resolution.criterion(first, dict(repeat, s001=dict(repeat['s001'], **invalid)))
        del repeat['s002']
        with self.assertRaises(ValueError):
            resolution.criterion(first, repeat)
