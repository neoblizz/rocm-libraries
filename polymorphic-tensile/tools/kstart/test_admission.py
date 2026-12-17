#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools:tools/demand python3 -B -m unittest kstart.test_admission."""

from collections import defaultdict
from copy import deepcopy
from unittest import TestCase

from kstart.admission import crosswalk, macro, preflight
from kstart.test_probe import PLAN, ROW


class Admission(TestCase):
    def test_numeric_binding(self):
        self.assertEqual(len(preflight(PLAN, 'probe')), 8)
        for offset, value in [(5, 999), (5, 0), (5, True), (5, None), (5, -1), (5, 2**64),
                              (4, True), (4, None), (4, float(ROW['index'])), (4, 0)]:
            plan = deepcopy(PLAN)
            plan['rows'][0]['launch'][offset] = value
            with self.subTest(offset=offset, value=value), self.assertRaises(ValueError):
                preflight(plan, 'probe')

    def test_launch_index_one_is_not_true(self):
        plan = deepcopy(PLAN)
        plan['rows'][0].update(index=1)
        plan['kernels'][ROW['uid']]['recipe']['index'] = 1
        plan['kernels'][ROW['uid']]['aliases'][0]['index'] = 1
        plan['rows'][0]['launch'][4] = True
        with self.assertRaises(ValueError):
            preflight(plan, 'probe')

    def test_index_only_alias(self):
        kernel = next(item for item in PLAN['kernels'].values() if len(item['aliases']) > 1)
        kernels = {}
        for item in kernel['aliases']:
            other = deepcopy(kernel)
            other['recipe'].update(uid=item['uid'], index=item['index'], symbol_sha256=item['symbol'])
            kernels[item['index']] = other
        first, second = list(kernels)[:2]
        blocked = defaultdict(set, index={f'gfx942|{first}', f'gfx1201|{second}'})
        joined = crosswalk(kernels, blocked)
        self.assertEqual(list(joined['indices']), [f'gfx942|{first}'])
        self.assertIn(f'gfx942|{second}', blocked['index'])
        self.assertIn(macro(kernel), blocked['macro'])
        self.assertEqual(joined['expanded_indices'], len(kernels))
        self.assertIn(kernel['abi']['text_sha256'], blocked['body'])
