"""Usage: PYTHONPATH=tools python3 -B -m pytest -q tools/add11/test_ea.py (masked CPU)."""

from collections import Counter
from unittest import TestCase

from add11 import ea_plan, ea_run
from graph_origami.evidence import parse, sha


class L3PlanTest(TestCase):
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
