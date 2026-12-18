"""Usage: PYTHONPATH=tools python3 -B -m pytest -q tools/add11/test_p4.py"""

import math
import unittest

from add11 import p4_run, p4_score


class P4Test(unittest.TestCase):
    def test_export_replays_bootstrap_order(self):
        intervals = p4_score.replay_export()
        self.assertEqual(intervals['primary'], [0.0029909375332267465, 0.01951595261637416])
        self.assertGreater(intervals['sensitivity'][0], 0)

    def test_amendment_changes_runner_only(self):
        record, _ = p4_score.sources('ramp')
        amended = p4_run.amendment(record)
        self.assertEqual([name for name, value in amended['staged'].items() if record['staged'][name] != value],
                         [p4_run.RUNNER])
        record['staged']['tools/add11/ramp.patch'] = 'changed'
        with self.assertRaises(ValueError):
            p4_run.amendment(record)

    def test_byte_classes_and_bounds(self):
        self.assertEqual(p4_score.size('read', [6, 2, 3, 6]), [416, 416, 416, 0])
        self.assertEqual(p4_score.size('read', [6, 2, 3, 5]), [416, 288, 384, 1])
        self.assertEqual(p4_score.size('write', [5, 2, 5]), [224, 224, 224, 0])
        self.assertEqual(p4_score.size('write', [5, 2, 4]), [224, 160, 192, 1])
        for mode, counts in [('read', [2, 1, 2, 2]), ('write', [3, 4, 2]), ('write', [3, 2, 4])]:
            with self.assertRaises(ValueError):
                p4_score.size(mode, counts)

    def test_include_post_exclude_non_mc(self):
        prediction = dict(primary=True, exposed_us=[1., 2.], stream=dict(S=dict(total=400), T=dict(total=200)))
        passes = {mode: dict(gpu=1, refusals=[], dispatch={stage: dict(median=[100, 100, 100, 0], mc_only=True)
                  for stage in ('S', 'T', 'Sp')}) for mode in ('read', 'write')}
        result = p4_score.dram_body(prediction, passes, 1.)
        self.assertEqual(result['peak_fraction'], [.4, .1])
        self.assertEqual(result['byte_ratio'], .5)
        self.assertEqual(result['relative_to_stream'], [1., 1.])
        passes['read']['dispatch']['Sp']['mc_only'] = False
        self.assertNotIn('peak_fraction', p4_score.dram_body(prediction, passes, 1.))

    def test_history_intervention(self):
        prior = dict(exposed_us=[150, 210], arms=dict(S=dict(Fp=1.25), T=dict(Fp=1.75)))
        visits = [{arm: dict(early=dict(ghz=1.5, refused=[]), late=dict(ghz=1.8, refused=[]))
                   for arm in 'ST'} for _ in range(6)]
        for missing in range(4):
            row = p4_score.ramp_body(dict(visits=visits), prior)
            self.assertEqual(row['complete'], 6 - missing)
            if missing < 3:
                self.assertAlmostEqual(row['history_log'], math.log(1.2))
                self.assertEqual(row['contrast'], dict(early=0, late=0))
                self.assertTrue(p4_score.effect([row] * 4, 11042, 100)['supported'])
            else:
                self.assertNotIn('history_log', row)
            visits[missing]['S']['early']['refused'] = ['duration']

    def test_signed_forecast_rosters(self):
        dram, workers = p4_score.sources('dram')
        self.assertEqual(len(workers), 21)
        self.assertEqual(sum(item['primary'] for item in dram['predicted_delta'].values()), 19)
        for item in dram['predicted_delta'].values():
            self.assertEqual(item['arms']['S']['post'], 1)
            self.assertEqual(item['delta']['post'], -1)
        ramp, workers = p4_score.sources('ramp')
        self.assertEqual(len(workers), 162)
        self.assertEqual({item['history_delta_ghz'] for item in ramp['predicted_delta'].values()}, {0.})
