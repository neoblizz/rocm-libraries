"""Usage: PYTHONPATH=tools:tools/demand python3 -B -m pytest -q tools/add11/test_g1.py"""

from unittest import TestCase

from add11 import g1, g1_pilot, g1_run, g1_wire
from graph_origami.evidence import parse, sha
from perfwave9.panel import compact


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


class WireTest(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.document = parse(g1_pilot.PILOT.read_bytes())
        cls.frame = cls.document['frame']
        cls.text = g1_pilot.PACKETS.read_text()

    def test_preserves_wire(self):
        record = parse(g1_pilot.PREDICTION.read_bytes())
        self.assertEqual(sha(self.text.encode()), self.document['packets_sha256'])
        bound = g1_wire.bind(self.frame, self.text)
        self.assertEqual(len(bound), 12)
        self.assertEqual(self.document['jobs'], g1_wire.jobs(self.frame, bound))
        for case, arms in bound.items():
            self.assertEqual(sha(compact(arms)), record['predicted_delta'][case]['packets_sha256'])
            self.assertEqual([item['mask'] for item in arms.values()], [3, 3])
            self.assertEqual(sum(len(item['launches']) for item in arms.values()), 3)

    def test_corrupt_main_and_helper(self):
        original = self.text.splitlines()
        self.assertEqual([line.split()[4] for line in original[:3]], ['0', '1', '0'])
        for index, offset in ((0, 4), (0, 8), (0, 104), (1, 24), (1, -28), (2, 72)):
            lines = original.copy()
            parts = lines[index].split()
            image = bytearray.fromhex(parts[-1])
            image[offset] ^= 1
            lines[index] = ' '.join(parts[:-1] + [image.hex()])
            with self.assertRaises(ValueError):
                g1_wire.bind(self.frame, '\n'.join(lines))
        with self.assertRaises(ValueError):
            g1_wire.bind(self.frame, '\n'.join(original[:1] + original[2:]))

    def test_gate_parser_requires_protected_checks(self):
        with self.assertRaises(ValueError):
            g1_run.audit(self.document['jobs']['g1-00'], b'DEVICE gfx1201 32 70226015 70226015 2520000\n', b'')
