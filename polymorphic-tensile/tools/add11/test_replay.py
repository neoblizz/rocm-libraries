"""Usage: PYTHONPATH=tools python3 -B -m pytest -q tools/add11/test_replay.py"""

import unittest

from add11 import forecast, replay


class ReplayTest(unittest.TestCase):
    def test_no_open_peer(self):
        published = {'a-plan.json', 'a-release.json', 'l3-plan.json', 'l3-release.json'}
        replay.closed(published)
        for pending in (published - {'l3-plan.json'}, published - {'a-release.json'}, published | {'l4-plan.json'}):
            with self.assertRaisesRegex(ValueError, 'P7'):
                replay.closed(pending)

    def test_replay_requires_the_transmitted_price(self):
        identity = dict(uid='uid', body='body', symbol='symbol', problem='problem', ga=3)
        plan = dict(rows=[dict(identity, id='case', natural=1, parts=2, noise_cell='GA3/single')])
        labels = [dict(identity, case='case')]
        methods = ['PA', 'zero']
        costs = dict(S=[1.], T=[2.])
        delta = {forecast.EDIT: dict(edit=forecast.percentages(costs, methods))}
        prices = dict(methods=methods, rows=dict(case=dict(identity, cycles=costs, delta_pct=delta)))
        receipt = dict(rows=dict(case=dict(PA=100., zero=0.)))
        self.assertEqual(replay.additions(plan, labels, receipt, prices)[0]['cell'], 'GA3/single')
        receipt['rows']['case']['PA'] = 0.
        with self.assertRaisesRegex(ValueError, 'substituted'):
            replay.additions(plan, labels, receipt, prices)
        plan['rows'][0]['natural'] = 2
        with self.assertRaisesRegex(ValueError, 'removal'):
            replay.additions(plan, labels, receipt, prices)

    def test_contrasts_are_not_pooled(self):
        with self.assertRaisesRegex(ValueError, 'mixed'):
            replay.contrasts([dict(ga=2), dict(ga=3)], 11001)
