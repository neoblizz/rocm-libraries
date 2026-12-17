#!/usr/bin/env python3
"""Usage: python3 -B -m unittest kstart.test_gates (published K6 captures only)."""

from copy import deepcopy
from unittest import TestCase

from guard import read
from kstart import acquire, gates


class Gates(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw = read(gates.RAW)
        cls.plan, _, cls.sources, cls.cases = acquire.setup('gate', gates.PANEL)

    def replay(self, data):
        return gates.replay(data, self.plan, self.sources, self.cases)

    def test_missing_is_not_a_gate(self):
        frame = self.replay(self.raw)
        self.assertEqual(list(frame), list(self.cases))
        for key, (row, _) in self.cases.items():
            if row['lane'] == 'bare':
                self.assertIsNone(frame[key]['refusal'])
                self.assertEqual(frame[key]['packets'], row['packets'])
            else:
                self.assertEqual(frame[key], dict(refusal=gates.LOST))

    def test_cannot_change_support_or_evidence(self):
        for field in ('attempts', 'not_acquired'):
            with self.assertRaises(ValueError):
                self.replay(dict(self.raw, **{field: self.raw[field][1:]}))
            altered = deepcopy(self.raw)
            altered[field][0] = altered[field][1]
            with self.assertRaises(ValueError):
                self.replay(altered)

    def test_lost_transport_requires_exact_receipts(self):
        for path, value in [(['cancel', 'job'], '0'), (['cancel', 'status'], 1),
                            (['before', 'workstation', 'matches', 'dispatch'], ['1']),
                            (['after', 'scheduled', 'entries'], ['partial']),
                            (['after', 'scheduled', 'squeue'], ['running']),
                            (['after', 'scheduled', 'sacct'], ''),
                            (['after', 'workstation', 'left'], '2026-12-17T09:00:00.000000+00:00')]:
            altered = deepcopy(self.raw)
            target = altered['transport']['proof']
            for name in path[:-1]:
                target = target[name]
            target[path[-1]] = value
            with self.subTest(path=path), self.assertRaises(ValueError):
                self.replay(altered)
