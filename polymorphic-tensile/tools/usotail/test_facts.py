"""Usage: PYTHONPATH=tools:tools/demand python3 -B -m unittest usotail.test_facts."""

import unittest

from graph_origami.evidence import encode
from usotail import facts


class FactTests(unittest.TestCase):
    def test_replay_receipts(self):
        document = facts.document()
        self.assertEqual(encode(document), facts.EDIT.read_bytes())
        records = document['facts']
        self.assertEqual(records['U4']['off_failed_axes'], {'rows': 0, 'cols': 8})
        self.assertEqual(records['U6']['off_failed_axes'], {'rows': 4, 'cols': 0})
        self.assertEqual(records['U6']['nonobservations'][0]['index'], 10484)
        self.assertEqual(records['U11']['off_failed_axes'], {'rows': 0, 'cols': 28})
        receipts = [case['receipts'][0] for case in records['U11']['cases']]
        self.assertEqual({(entry['group'], entry['attempt']) for entry in receipts},
                         {(group, offset) for group in ('initial', 'remainder') for offset in range(16)})
        for label, planned, passed, off in [('A6', 111, 111, 84), ('K1', 8, 8, 4), ('K8', 19, 10, 3)]:
            group = records[label]
            self.assertEqual(group['uso1_pass_both'], passed)
            self.assertEqual(len(group['unverified']), planned - passed)
            self.assertEqual(group['off_failed_either'], off)
        for label, counts in [('B-gfx942', {'2': 17, '4': 4}), ('B-gfx1201', {'2': 27, '4': 6})]:
            group = records[label]
            self.assertEqual(group['split_counts'], counts)
            self.assertEqual(group['checks'], 8 * sum(counts.values()))
            self.assertTrue(all('off_differences' not in item for item in group['cases']))

    def test_failed_or_missing_axis(self):
        for invalid in ([0], [0, 1], [0, False], [None, 0], [0, 0, 0]):
            with self.assertRaises(ValueError):
                facts.observation({}, [{}], [0, 0], invalid)

    def test_identity(self):
        data, _ = facts.sources()
        plan = data['A6']
        case = plan['rows'][0]
        for invalid in [dict(index=True), dict(index=case['index'] + 1), dict(uid=''), dict(symbol=''),
                        dict(cell=case['cell'] | {'N': 1})]:
            with self.assertRaises((KeyError, ValueError)):
                facts.identity(plan, case | invalid)
