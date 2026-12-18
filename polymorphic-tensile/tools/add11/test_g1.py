"""Usage: PYTHONPATH=tools:tools/demand python3 -B -m pytest -q tools/add11/test_g1.py"""

from unittest import TestCase

from add11 import g1
from graph_origami.evidence import parse, sha


SIZE = dict(macroTile=[64, 64, 1], depthU=32, workGroup=[32, 4, 1], globalAccumulation=2, globalSplitU=-1,
            synchronizerSizePerWG=512, workAssignment='StaticGrid', tileProcessingStrategy='None', adaptiveGemm=0,
            packBatchDims=0, LocalSplitU=1, workspaceSizePerElemC=4)


class G1Test(TestCase):
    def test_host_units_are_not_analytical_cus(self):
        self.assertEqual(g1.describe(SIZE, [256, 512, 1, 4096]), (1, 2, 32, 'GA2/auto/add'))
        self.assertEqual(g1.describe(SIZE, [256, 256, 1, 4096]), (2, 1, 16, 'GA2/auto/remove'))
        self.assertEqual(g1.describe(SIZE, [64, 64, 1, 288]), (3, 1, 1, 'GA2/auto/remove'))
        self.assertEqual(g1.describe(dict(SIZE, globalSplitU=1), [64, 64, 1, 288]), (1, 2, 1, 'GA2/one/add'))

    def test_rejections(self):
        support = dict(version=3, gsu=True, staggerU=True, useUniversalArgs=True)

        def check(depth=128, **changes):
            return g1.eligibility(dict(sizeMapping=dict(SIZE, **changes), internalArgsSupport=support),
                                  [64, 64, 1, depth], 2, 1, 0)

        self.assertEqual(check(), 'candidate')
        self.assertEqual(check(32), 'grid_or_split')
        self.assertEqual(check(127), 'inexact_unit_reference')
        self.assertEqual(check(1 << 20), 'work_budget')
        self.assertEqual(check(globalAccumulation=1), 'unsupported_reduction_or_ABI')
        self.assertEqual(check(tileProcessingStrategy='StreamK'), 'not_static')

    def test_census(self):
        record = parse((g1.OUT / 'g1-census.json').read_bytes())
        self.assertEqual(record['host'], g1.geometry())
        self.assertEqual(sum(sum(group.values()) for group in record['counts'].values()), 96096)
        self.assertEqual(sum(sum(group.values()) for key, group in record['counts'].items()
                             if 'auto' in key or 'fixed-split' in key), 24564)
        self.assertEqual(record['distinct_body_supply']['GA3']['all'], 0)
        self.assertGreaterEqual(record['distinct_body_supply']['GA2']['auto_or_split'], 240)

    def test_supported_population(self):
        proof = parse((g1.OUT / 'g1-support.json').read_bytes())
        supply = (g1.OUT / 'g1-supply.jsonl').read_bytes()
        self.assertEqual(sha(supply), proof['supply_sha256'])
        rows = list(map(parse, supply.splitlines()))
        self.assertEqual(len(rows), proof['supported'])
        self.assertEqual(len({row['code'] for row in rows}), proof['bodies'])
        self.assertEqual(len({tuple(row['shape']) for row in rows}), proof['problems'])
        self.assertEqual(3 * len(rows), proof['launches'])
        self.assertEqual(len(rows), proof['schedule_changed'])
        self.assertTrue(all(row['stored'] == -1 and row['ga'] == 2 and row['shape'][2] == 1 and
                            row['parts'] == (1 if row['natural'] > 1 else 2) for row in rows))
