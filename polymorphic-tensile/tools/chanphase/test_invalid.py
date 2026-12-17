"""Usage: PYTHONPATH=tools:tools/demand python3 -BO -m unittest chanphase.test_invalid (CPU only)."""

from copy import deepcopy
import unittest

from chanphase import fenced, invalid, phase
from graph_origami.evidence import encode, parse, verified


class TestInvalid(unittest.TestCase):
    def test_floor_is_not_peak_dominance(self):
        floor = phase.GROUPS * phase.REPEAT
        full = [[floor // phase.XCDS] + [0] * 15 for _ in range(phase.XCDS)]
        short = deepcopy(full)
        short[-1][0] -= 1
        minima = dict.fromkeys(phase.METRICS, 1.)
        self.assertEqual(phase.peaks((full, full), minima), [0] * phase.XCDS)
        for matrices in ((short, full), (full, short)):
            with self.assertRaisesRegex(ValueError, invalid.ERROR):
                phase.peaks(matrices, minima)
        self.assertEqual(minima, dict.fromkeys(phase.METRICS, 1.))

    def test_no_missing_or_forged_refusal(self):
        matrix = [[20000] + [0] * 15 for _ in range(8)]
        rows = [(site, (matrix, matrix)) for site in phase.sites()]
        with self.assertRaisesRegex(ValueError, 'no counter-floor violation'):
            invalid.counts(rows)
        short = deepcopy(matrix)
        short[-1][0] = 480
        rows[5435] = phase.sites()[5435], (matrix, short)
        self.assertEqual(invalid.counts(rows)['invalid_dispatches'][0]['ordinal'], 5436)
        with self.assertRaises(ValueError):
            invalid.counts(rows[:-1])
        with self.assertRaises(ValueError):
            invalid.counts(rows + [rows[-1]])
        short[-1][0] = True
        with self.assertRaises(ValueError):
            invalid.counts(rows)

    def test_reproduce_both_refusals(self):
        pin = 'e288d1b189091c3167bae0768e1ec3d34781c119'
        report = invalid.report()
        self.assertEqual(encode(report), verified(invalid.RESULT, pin))
        result = invalid.projection(report)
        self.assertEqual(encode(result), verified(invalid.EDIT, pin))
        self.assertEqual(result['predicted_delta'], parse(verified(fenced.EDIT, invalid.PIN))['predicted_delta'])
        self.assertIsNone(report['evaluation'])
        self.assertFalse(result['permits_next_design'] or result['eligible_for_pricing'])
        self.assertTrue(all(value is None for value in result['measured_delta'].values()))
