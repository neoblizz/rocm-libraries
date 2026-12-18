"""Usage: PYTHONPATH=tools:tools/demand python3 -B -m unittest gfx950_11.test_supply"""

import unittest

from gfx950_11 import sk_packets, supply
from graph_origami.evidence import parse


class Removal(unittest.TestCase):
    def test_independent_serialize_witnesses(self):
        plan = parse(sk_packets.PLAN.read_bytes())
        for uid, arms in plan['packets'].items():
            kernel = plan['kernels'][uid]
            for key in ('ample', 'zero'):
                item = arms[key]
                self.assertEqual(supply.split(4, item['iters'], 16384, kernel['threads'], item['budget']),
                                 (item['parts'], item['reduction']))

    def test_static_budget_precedes_uso(self):
        self.assertEqual(supply.split(4, 32, 16384, 256, 262144), (4, 'tree'))
        self.assertEqual(supply.split(4, 32, 16384, 256, 262143), (1, 'tree'))
        self.assertEqual(supply.split(4, 128, 16384, 256, 0), (1, 'tree'))

    def test_reduction_and_extra_iters_boundaries(self):
        ample = 256 << 20
        self.assertEqual(supply.split(64, 64, 16384, 128, ample), (4, 'parallel'))
        self.assertEqual(supply.split(65, 64, 16384, 128, ample), (3, 'tree'))
        self.assertEqual(supply.split(128, 16, 16384, 128, ample), (2, 'tree'))
        self.assertEqual(supply.split(129, 16, 16384, 128, ample), (1, 'tree'))
        self.assertEqual(supply.split(4, 35, 16384, 128, ample), (4, 'tree'))
        self.assertEqual(supply.split(4, 35, 16384, 128, ample, extra_iters=False), (1, 'tree'))

    def test_joint_singletons(self):
        case = dict(source='file', uid='first', problem='first', parts=2, dtype='f16', assignment='StaticGrid',
                    reduction='tree', even=True)
        cases = [case, dict(case, problem='second'), dict(case, uid='second', reduction='parallel'),
                 dict(case, uid='third', problem='third', reduction='parallel')]
        counts = supply.describe(cases)
        self.assertEqual(counts['tree']['singleton_both'], 0)
        self.assertEqual(counts['parallel']['singleton_both'], 1)
