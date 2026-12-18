"""Usage: PYTHONPATH=tools python3 -B -m pytest -q tools/add11/test_g1_score.py"""

from math import expm1
from unittest import TestCase

from add11 import g1_receipts, g1_replay, g1_score
from graph_origami.evidence import sha
from perfwave9.panel import compact


def pair(effect, control=0., mirror=0.):
    return dict(ST=dict(observed=effect, floor=0.), SU=dict(observed=control, floor=mirror))


class ResolutionTest(TestCase):
    def test_leave_one_out_absolute_log_floor(self):
        drifts = {'case': .4, 'left': .01, 'right': .04}
        result = g1_score.resolution('case', pair(-3.5), pair(4.), drifts)
        self.assertEqual(result['between_log'], .035)
        self.assertEqual(result['between_pp'], 100 * expm1(.035))
        self.assertTrue(result['resolved'])
        self.assertFalse(result['confirmed'])
        self.assertFalse(g1_score.resolution('case', pair(3.5), pair(4.), drifts)['resolved'])
        drifts['left'] = .08
        self.assertFalse(g1_score.resolution('case', pair(-5.), pair(-4.), drifts)['resolved'])

    def test_control_and_mirrors_are_strict(self):
        for sample in (pair(6., -6.), pair(6., 6.), pair(6., mirror=6.), pair(-2.9)):
            result = g1_score.resolution('case', sample, pair(10.), {'case': 0., 'other': 0.})
            self.assertFalse(result['resolved'])

    def test_replay_requires_exact_control_fingerprints(self):
        gates = {arm: [[8, 'bits']] * 4 for arm in 'STU'}
        slots = [[1.] * 32, [.9] * 32]
        run = dict(failed=False, gates=gates, pairs=dict(ST=slots, SU=slots))
        self.assertEqual(g1_score.measurements(run, gates)['ST']['observed'], 0.)
        gates['U'][1] = [8, 'other']
        with self.assertRaisesRegex(ValueError, 'gate'):
            g1_score.measurements(run, gates)

    def test_unresolved_calls_remain_in_magnitude_and_precision(self):
        rows = []
        for case, change in [('a', -1.), ('b', -15.)]:
            row = g1_score.resolution(case, pair(change), pair(change), {'a': .01, 'b': .01})
            rows.append(dict(row, case=case, predicted_pct={'F0': -18., 'zero': 0.},
                             direction='GA2/g1', dtype='f16', layout='NN', size_class='small/shortK'))
        result = g1_score.populations(rows)
        primary = result['GA2']
        self.assertEqual(primary['contrast']['n'], 2)
        self.assertEqual(primary['methods']['F0']['gains']['precision'], .5)
        self.assertEqual(primary['methods']['F0']['resolved'], 1)
        self.assertFalse(primary['methods']['F0']['s94']['held_out_cell'])
        self.assertTrue(result['direction:GA2/g1']['methods']['F0']['s94']['held_out_cell'])


class ReceiptsTest(TestCase):
    def test_unlogged_or_reordered_replicas(self):
        jobs = dict(replicate=['a'], jobs=dict(a=dict(command='bound')))
        start = dict(commit='pin', freeze='seal', jobs_sha256=sha(compact(jobs)), mode='measure')
        records, chunks = [], []
        for index, phase in enumerate(('first', 'repeat')):
            entry = dict(case='a', phase=phase, rc=0, device=g1_receipts.DEVICE, command_sha256=sha(b'bound'),
                         start_ns=100 + 2 * index, end_ns=101 + 2 * index, failed=False)
            records.append(entry)
            chunks.append(dict(offset=index, count=1, phase=phase, freeze='seal', commit='pin', lock_s=2.,
                               receipts_sha256=sha(compact(entry))))
        evidence = dict(start=start, records=records, chunks=chunks)
        self.assertEqual(g1_receipts.chunks(evidence, jobs, 'seal')['total_s'], 4.)
        with self.assertRaisesRegex(ValueError, 'unlogged'):
            g1_receipts.chunks(dict(evidence, chunks=chunks[:-1]), jobs, 'seal')
        with self.assertRaisesRegex(ValueError, 'order'):
            g1_receipts.chunks(dict(evidence, records=records[::-1]), jobs, 'seal')
        records[1]['case'] = 'new'
        with self.assertRaisesRegex(ValueError, 'order'):
            g1_receipts.chunks(evidence, jobs, 'seal')

    def test_interruption_never_promotes_timed_calls(self):
        record = dict(raw_sha256='repeatable', start_ns=1, end_ns=2, phase='gate', pairs={})
        stop = dict(mode='gate', timed_calls=0, unsealed=[record] * 12, sealed=216)
        records = [None] * 216 + [dict(record, start_ns=4, end_ns=5) for _ in range(12)]
        g1_receipts.interrupted(records, stop)
        with self.assertRaisesRegex(ValueError, 'untimed'):
            g1_receipts.interrupted(records, dict(stop, timed_calls=1))
        records[-1]['raw_sha256'] = 'different'
        with self.assertRaisesRegex(ValueError, 'gate'):
            g1_receipts.interrupted(records, stop)

    def test_scorecard_matches_all_frozen_margins(self):
        common = dict(n=2, methods={}, resolved=1, median_floor_pp=4., median_observed_pct=8., always_slower={})
        comparison = dict(difference=-.1, interval95=[-.2, .01])
        result = dict(common, contrast=comparison)
        projected = dict(common, comparisons={'F0 minus zero': comparison.copy()})
        report = dict(primary=dict(GA2=comparison), summaries=dict(GA2=projected), cells={'GA2/g1': projected},
                      restricted={'GA2/size_class/small/shortK': projected})
        results = {'GA2': result, 'direction:GA2/g1': result, 'size_class:small/shortK': result}
        g1_replay.cross_check(results, report)
        projected['comparisons']['F0 minus zero']['difference'] = .1
        with self.assertRaisesRegex(ValueError, 'margin'):
            g1_replay.cross_check(results, report)
