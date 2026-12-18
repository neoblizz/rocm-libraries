"""Usage: PYTHONPATH=tools python3 -B -m pytest -q tools/add11/test_g1_score.py"""

from math import expm1
from unittest import TestCase

from add11 import g1_score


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
