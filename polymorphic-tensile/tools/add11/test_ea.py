"""Usage: PYTHONPATH=tools python3 -B -m pytest -q tools/add11/test_ea.py (masked CPU)."""

from collections import Counter
from time import time
from unittest import TestCase
from unittest.mock import patch

import numpy as np

from add11 import ea_plan, ea_run, ea_score
from graph_origami.evidence import parse, sha


class L3PlanTest(TestCase):
    def test_capacity_does_not_remove_hold_or_cutoff(self):
        with patch.object(ea_run.capture, 'HOLD') as hold:
            hold.exists.return_value = False
            for lanes in ([1, 3, 6], list(range(8))):
                ea_run.unlocked(lanes, time() + 270)
            for lanes in ([0, 0], [0, 8], [7], [3, 1]):
                with self.assertRaises(ValueError):
                    ea_run.unlocked(lanes, time() + 270)
            with self.assertRaises(ValueError):
                ea_run.unlocked(list(range(8)), time() + 100)
            hold.exists.return_value = True
            with self.assertRaises(ValueError):
                ea_run.unlocked(list(range(8)), time() + 270)

    def test_committed_census(self):
        record = parse(ea_run.FROZEN.read_bytes())
        jobs = ea_run.JOBS.read_bytes()
        predictions = record['predicted_delta']
        self.assertEqual(sha(jobs), record['jobs_sha256'])
        self.assertEqual(predictions.keys(), parse(jobs)['jobs'].keys())
        self.assertEqual(record['counts'], {f'GA{mode}/{action}': 500 for mode in (2, 3)
                                           for action in ('add', 'remove')})
        batches = ea_run.batches(predictions)
        self.assertEqual(batches, ea_run.batches(dict(reversed(predictions.items()))))
        self.assertEqual(len({predictions[key]['cell'] for key in batches['ea00']}), 4)
        self.assertEqual(Counter(case for chunk in batches.values() for case in chunk),
                         Counter(predictions.keys()))
        self.assertTrue(all(predictions[key]['chunk'] == mode for mode, cases in batches.items() for key in cases))

    def test_split_direction_and_padded_work(self):
        def arm(parts, post=False):
            main = dict(raw=[0, parts | 0x4000], groups=parts * 3, width=256, space=128, sha='main')
            launches = [main, dict(main, sha='post')] if post else [main]
            return dict(mode=1, mask=3, effective=0, gsu=parts, launches=launches)

        row = dict(cell=dict(M=24, N=16, K=135, batch=1, DU=32, MT0=8, MT1=16), tiles=3, ga=3, natural=8, parts=1)
        prices = {'F0': -10., 'Fp-reuse': -2.}
        removal = ea_plan.prediction(row, dict(S=arm(8), T=arm(1)), prices)
        self.assertEqual(removal['padded_flops'], 2 * 24 * 16 * 160)
        self.assertEqual(removal['partial_delta_bytes_each_way'], -7 * 4 * 24 * 16)
        row.update(ga=2, natural=1, parts=2)
        addition = ea_plan.prediction(row, dict(S=arm(1), T=arm(2, True)), prices)
        self.assertEqual(addition['partial_delta_bytes_each_way'], 2 * 4 * 24 * 16)
        self.assertEqual(addition['padded_flops'], removal['padded_flops'])
        with self.assertRaisesRegex(ValueError, 'protected split'):
            ea_plan.prediction(row, dict(S=arm(1), T=arm(2)), prices)
        with self.assertRaisesRegex(ValueError, 'protected split'):
            ea_plan.prediction(row, dict(S=dict(arm(1), mask=1), T=arm(2, True)), prices)


class DiagnosticTest(TestCase):
    def test_posts_on_either_arm_and_order(self):
        before = [0, 0, 3, 5, 0, 0, 12, 9, 100]
        after = [0, 0, 4, 2, 0, 0, 20, 1, 90]
        helper = [0, 0, 1, 2, 0, 0, 5, 3, 30]
        traffic = ea_score.paired(dict(S=before, Sp=helper, T=after))
        self.assertEqual(traffic, [3, -11, 8, 0, -5])
        self.assertEqual(ea_score.paired(dict(S=after, T=before, Tp=helper)), [-value for value in traffic])

    def test_median_of_paired_sums_and_signed_residual(self):
        readings = [[read, write, 0, 0, 0] for read, write in [(9, 0), (0, 8), (1, 1)] * 2]
        row = dict(case='a', invalid=[], paired=readings)
        prediction = dict(padded_flops=2_000_000, prior_pct={'F0': 0., 'Fp-reuse': 30.})
        label = dict(case='a', observed=10.)
        result = ea_score.data(row, prediction, label)
        self.assertEqual(result[:3], [4., .5, .5])
        self.assertGreater(result[-2], 0.)
        self.assertLess(result[-1], 0.)
        scaled = dict(row, paired=[[value * 3 for value in sample] for sample in readings])
        self.assertEqual(ea_score.data(scaled, dict(prediction, padded_flops=6_000_000), label), result)
        with self.assertRaisesRegex(ValueError, 'incomplete'):
            ea_score.data(dict(row, invalid=[1]), prediction, label)

    def test_recompute_ranks_per_draw(self):
        values = np.array([[1, 8, 1, 2], [4, 8, 4, 1], [1, 8, 1, 2], [5, 8, 5, 0]])
        result = ea_score.correlations(values)
        np.testing.assert_allclose(result[0], [1., -1.])
        self.assertTrue(np.isnan(result[1]).all())
        scores = ea_score.bootstrap(values[:, [0, 2, 3]])
        self.assertTrue(0 < scores[ea_score.DIFF]['draws'] < 10000)
        np.testing.assert_allclose(scores[ea_score.DIFF]['interval95'], [2., 2.])
