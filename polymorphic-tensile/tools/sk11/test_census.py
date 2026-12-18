"""Usage: tools/sk11/cpu.sh test"""

import unittest

from graph_origami.evidence import parse
from sk11 import census


class NativeGrid(unittest.TestCase):
    def test_boundaries(self):
        for tiles, iters, result in [(152, 16, ('tree', 2)), (153, 16, ('whole', 1)),
                                     (76, 64, ('parallel', 4)), (77, 64, ('tree', 3)),
                                     (1, 63, ('tree', 6)), (1, 64, ('parallel', 8)),
                                     (25, 96, ('parallel', 12)), (3, 15, ('whole', 1)),
                                     (1, 2048, ('parallel', 256)), (600, 1000, ('whole', 1))]:
            with self.subTest(tiles=tiles, iters=iters):
                self.assertEqual(census.native(tiles, iters, 2048), result)
                self.assertEqual(census.native(tiles, iters, 2048, 0), ('whole', 1))

    def test_capability_matters(self):
        self.assertEqual(census.native(5, 43, 8192), ('tree', 4))
        self.assertEqual(census.native(5, 43, 8192, per_tile=False), ('whole', 1))
        self.assertEqual(census.native(5, 42, 8192, per_tile=False), ('tree', 3))
        self.assertEqual(census.native(32, 80, 8192, per_tile=False), ('parallel', 9))

    def test_budget_collapse_before_uniform_snap(self):
        amount = 32 * 9 * 8192
        self.assertEqual(census.native(32, 80, 8192, amount), ('parallel', 9))
        self.assertEqual(census.native(32, 80, 8192, amount - 1), ('whole', 1))
        with self.assertRaises(ValueError):
            census.native(0, 1024, 2048)

    def test_non_streamk_and_predicate_vetoes(self):
        state = dict(GlobalSplitU=1, TileProcessingStrategy='None', WorkAssignment='StaticGrid',
                     WorkGroup=[16, 16, 1], InternalSupportParams={'SupportUserGSU': False})
        self.assertEqual(census.capability({}, state), 'unresolved_assignment')
        state.update(TileProcessingStrategy='StreamK')
        self.assertEqual(census.capability({}, state), 'gsu_contract')
        state.update(GlobalSplitU=0, AssertSummationElementMultiple=32)
        reason = census.capability({}, state)
        self.assertEqual(reason, 'static_uso_candidate')
        self.assertEqual(census.cut([2048, 2048, 1, 5560], {}, state, census.DOUBLE, reason, 'tree'),
                         'source_multiple')
        self.assertEqual(census.capability(dict(UseInitialStridesCD=True), state), 'atomic_or_layout')

    def test_population_is_conserved(self):
        record = parse(census.OUTPUT.read_bytes())
        self.assertEqual(census.summarize(record['files']), record['gfx942'])
        self.assertEqual(record['gfx942']['solutions'], 61306)
        self.assertEqual(record['gfx942']['policies'], {'StreamK/StaticGrid': 61305, 'None/StaticGrid': 1})
        for entry in record['files'].values():
            self.assertEqual(sum(entry['cuts'].values()), entry['keys'])
            self.assertEqual(sum(entry['geometry'].values()), entry['keys'])
            self.assertEqual(sum(entry['capability'].values()), entry['solutions'])
        for family in ('Experimental', 'StreamK'):
            self.assertEqual(record['by_family'][family]['keys'], 0)
