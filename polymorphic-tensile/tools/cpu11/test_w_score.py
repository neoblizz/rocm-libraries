"""Usage: tools/gfx1201_10/cpu.sh -m unittest cpu11.test_w_score. No timing receipts."""

from pathlib import Path
import sys
import unittest

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from cpu11 import evaluate, wire


def mock_panel():
    cases, prices, passes = [], {}, {'first': {}, 'repeat': {}}
    for index in range(96):
        case = dict(id=index, index=index, uid=index, symbol=index, body=index, code=index, problem=index,
                    K=64, budget='short')
        cases.append(case)
        changes = {pair: -.10 if pair in ('B/N', 'J/G', 'J/H') else 0 for pair in wire.PAIRS}
        forecasts = {pair: dict(log_ratio=dict(zero=0, total=value, stock=0, traffic=0, issue=value / 4))
                     for pair, value in changes.items()}
        prices[index] = dict(case, contrasts=forecasts)
        for phase, sample in passes.items():
            labels = {pair: dict(log_ratio=value, floor=.001) for pair, value in changes.items()}
            sample[index] = dict(id=index, phase=phase, deltas=labels)
    return cases, prices, passes['first'], passes['repeat']


class EvaluationTest(unittest.TestCase):
    def test_difference_of_medians_and_strict_upper_bound(self):
        draws = np.array([[0, 1, 2], [0, 1, 2]])
        result = evaluate.paired_gap([0, 0, 0], [0, 3, 4], [0, 4, 3], draws)
        self.assertEqual(result['gap'], 0)
        self.assertFalse(result['passed'])
        self.assertEqual(evaluate.paired_gap([0, 0, 0], [1, 2, 10], [3, 90, 1], draws)['gap'], -1)

    def test_no_resampling_repeats_or_duplicate_controls(self):
        cases, prices, first, repeat = mock_panel()
        result = evaluate.evaluate(cases, prices, first, repeat, 101)
        self.assertTrue(result['passed'])
        self.assertEqual(result['margins']['all']['s94_count'], 96)
        self.assertFalse(result['dispatch'])
        self.assertIsNone(result['margins']['all']['spearman'])
        for phase in (first, repeat):
            phase[92]['deltas']['J/B']['log_ratio'] = -.20
        refused = evaluate.evaluate(cases, prices, first, repeat, 101)
        self.assertFalse(refused['passed'])
        self.assertEqual(result['comparison'], refused['comparison'])
        with self.assertRaises(ValueError):
            evaluate.evaluate(cases, prices, first, repeat, wire.SEED)
        with self.assertRaises(ValueError):
            evaluate.evaluate(cases, prices, first, {}, 101)
        cases[1]['code'] = cases[0]['code']
        with self.assertRaises(ValueError):
            evaluate.evaluate(cases, prices, first, repeat, 101)

    def test_gain_precision_includes_unresolved_calls(self):
        win = dict(log_ratio=-.1, resolved=True, between=.035)
        undecided = dict(win, resolved=False)
        exact = evaluate.method_summary([win] * 16 + [undecided] * 4, [-.07] * 20)
        self.assertEqual(exact['precision'], .8)
        self.assertEqual(exact['sign_accuracy'], 1.)
        self.assertTrue(exact['precision_gate'])
        self.assertEqual(exact['s94_count'], 0)
        short = evaluate.method_summary([win] * 19, [-.08] * 19)
        self.assertFalse(short['precision_gate'])
