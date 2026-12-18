"""Usage: tools/gfx1201_10/cpu.sh -m unittest cpu11.test_supply."""

from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from cpu11.supply import budget, capacity, classification, closure, eligible, include


class SupplyTest(unittest.TestCase):
    def test_maximum_not_greedy_or_counts(self):
        edges = [('a', 'x'), ('a', 'y'), ('b', 'x'), ('c', 'x'), ('a', 'z')]
        result = capacity(edges + edges)
        self.assertEqual((result['keys'], result['codes'], result['problems'], result['matched']), (10, 3, 3, 2))
        self.assertEqual(capacity([])['matched'], 0)
        self.assertEqual(capacity(edges[::-1])['pairs_sha256'], result['pairs_sha256'])

    def test_alias_closure_and_cross_type_problem(self):
        directory = {index: dict(index=index, uid=str(index), symbol=str(index), body=index,
                                 code='same' if index < 3 else 'other') for index in range(1, 4)}
        closure(directory)
        pilot = dict(directory[1], shape=[32, 64, 1, 128])
        blocked = include({}, directory, [pilot])
        self.assertEqual(blocked['index'], {1, 2})
        cases = [dict(solution_index=2, problem='new'), dict(solution_index=3, problem='gfx1201|32|64|128|1'),
                 dict(solution_index=3, problem='new')]
        self.assertEqual(eligible(cases, blocked), cases[-1:])
        with self.assertRaises(ValueError):
            include({}, directory, [dict(pilot, body='tampered')])
        with self.assertRaises(ValueError):
            closure(dict(directory, extra=dict(directory[1], code='different')))

    def test_real_permutation_and_rotation_not_shape_guess(self):
        size = dict(globalSplitU=1, LocalSplitU=1, workAssignment='StaticGrid', tileProcessingStrategy='None',
                    adaptiveGemm=False, packBatchDims=False, workGroupMappingXCCGroup=-1, workGroupMappingXCC=1,
                    workGroupMapping=8, staggerUMapping=1, macroTile=[64, 32, 1], staggerU=32,
                    staggerStrideShift=1, depthU=32, PrefetchGlobalRead=2)
        control = dict(version=3, wgm=True, useUniversalArgs=True, useSFC=False, staggerU=True)
        case = dict(sizeMapping=size, internalArgsSupport=control)
        self.assertEqual(classification(case, [65, 33, 1, 64]), 'single')
        self.assertEqual(classification(case, [65, 33, 1, 128]), 'multi')
        self.assertEqual(classification(case, [65, 32, 1, 128]), 'identity')
        self.assertEqual(classification(case, [64, 33, 1, 128]), 'identity')
        self.assertEqual(classification(case, [65, 33, 2, 128]), 'batch_or_degenerate')
        control['useSFC'] = True
        self.assertEqual(classification(case, [65, 33, 1, 128]), 'other_abi')
        size['globalSplitU'] = -1
        self.assertEqual(classification(case, [65, 33, 1, 128]), 'not_stored_static_one')

    def test_old_and_enlarged_envelopes(self):
        self.assertEqual(budget((512, 512, 1, 512), 4), 'original')
        self.assertEqual(budget((512, 512, 1, 256), 4), 'short')
        self.assertEqual(budget((512, 512, 1, 257), 7), 'inexact_reference')
        self.assertEqual(budget((1024, 8192, 1, 8192), 0), 'over_budget')
