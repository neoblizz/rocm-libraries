"""Usage: PYTHONPATH=tools:tools/demand python3 -B -m unittest gfx950_11.test_supply"""

import unittest

from gfx950_11 import sk_packets, supply
from graph_origami.evidence import parse, sha
from perfwave9.panel import compact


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

    def test_native_fixed_zero_is_generated_only(self):
        problem = dict(NumIndicesC=3, NumIndicesFree=2, NumIndicesSummation=1)
        state = dict(TileProcessingStrategy='StreamK', WorkAssignment='Hybrid', GlobalSplitU=0, StreamKAtomic=0,
                     KernelLanguage='Assembly', ISA=[9, 5, 0], WorkGroup=[64, 4, 1], _WorkspaceSizePerElemC=4,
                     BufferLoad=True, BufferStore=True, InternalSupportParams=dict(SupportCustomStaggerU=False,
                     SupportUserGSU=False, UseUniversalArgs=True))
        self.assertEqual(supply.obstacle(problem, state), 'missing_control_word')
        self.assertIsNone(supply.obstacle(problem, state, native=True))
        self.assertEqual(supply.obstacle(problem, dict(state, CustomKernelName='frozen'), native=True), 'custom')
        self.assertEqual(supply.obstacle(problem, dict(state, StreamKAtomic=1), native=True), 'not_generated_plain_static_SK')

    def test_registered_capacity_is_not_a_draw(self):
        screen = parse(supply.NATIVE.read_bytes())
        self.assertEqual(screen['exclusion_set_sizes'], dict(body=56, problem=348, symbol=56, uid=56))
        for directory, result in screen['by_directory'].items():
            self.assertEqual(sum(result['first_reason'].values()), result['counts']['GA4'])
            for group in result['frame'].values():
                self.assertEqual(sum(group['singleton_files'].values()), group['singleton_both'])
                self.assertEqual(sum(group['singleton_hints'].values()), group['singleton_both'])
                self.assertEqual(sum(min(supply.FILE_CAP, count) for count in group['singleton_files'].values()),
                                 group['singleton_capped'])
                if directory == 'gfx950_id75a3':
                    self.assertEqual(group['singleton_capped'], 61)

    def test_population_before_draw(self):
        directory = 'gfx950_id75a3'
        source = directory + '/Equality/test.yaml'
        row = dict(source=source, problem='one', uid='0u1', reduction='tree', frame=True)
        other = dict(row, problem='two', uid='0u2', reduction='parallel')
        keep = dict(row, problem='three', uid='0uA')
        raw = b''.join(map(compact, [row, other, dict(other, problem='one'), keep, dict(keep, frame=False),
                                     dict(keep, source='gfx950/Equality/test.yaml')]))
        summary = dict(files={source: dict(source='digest')},
                       frame=dict(tree=dict(singleton_files={source: 1}), parallel=dict(singleton_files={})))
        result = dict(candidates_sha256=sha(raw), by_directory={directory: summary})
        self.assertEqual(parse(supply.population(result, raw)), dict(keep, numeric_uid='10', source_sha256='digest',
                         logic_filter='gfx950/gfx950_id75a3/Equality/test'))
        with self.assertRaisesRegex(ValueError, 'changed native'):
            supply.population(result, raw + b'\n')
