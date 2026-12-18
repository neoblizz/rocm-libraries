"""Usage: tools/sk11/cpu.sh test. Tracked masked witnesses only."""

from collections import Counter
from copy import deepcopy
import unittest

from graph_origami.evidence import parse, sha
from sk11 import packets


class PacketGate(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.proof = parse(packets.REPORT.read_bytes())
        cls.sample = parse(packets.EXPOSED.read_bytes())['rows']

    def test_native_denominator(self):
        counts = self.proof['counts']
        self.assertEqual(counts['predicate_keys'], counts['native_whole'] + sum(counts['native_' + kind]
                                                                               for kind in packets.KINDS))
        for kind in packets.KINDS:
            self.assertEqual(counts['native_' + kind], counts[kind] + counts['validation_budget_' + kind])
        self.assertEqual([counts['tree'], counts['parallel']], [911, 2182])
        self.assertEqual(self.proof['distinct']['all']['body'], 3008)

    def test_roster(self):
        self.assertEqual(sha(packets.EXPOSED.read_bytes()), self.proof['exposed_sha256'])
        self.assertEqual(Counter((row['kind'], row['layout']) for row in self.sample),
                         {(kind, layout): 8 for kind in packets.KINDS for layout in packets.LAYOUTS})
        for key in packets.KEYS:
            self.assertEqual(len({row[key] for row in self.sample}), 64)
        self.assertEqual(packets.draw(reversed(self.sample)), self.sample)
        for row in self.sample:
            self.assertTrue(packets.check_pair(row))

    def test_wire_mutations(self):
        for kind in packets.KINDS:
            test = next(row for row in self.sample if row['kind'] == kind)
            for arm in packets.ARMS:
                for word in (1, 2, 16, 18, 19, 20, 21, 22, 23, 25, 28, 30, 32):
                    broken = deepcopy(test)
                    broken['arms'][arm]['launches'][0]['raw'][word] ^= 1
                    with self.assertRaisesRegex(ValueError, 'packet'):
                        packets.check_pair(broken)
                for key in ('workspace', 'grid', 'uid', 'pick', 'flags', 'gsu', 'budget', 'reduction'):
                    broken = deepcopy(test)
                    broken['arms'][arm][key] = -1
                    with self.assertRaisesRegex(ValueError, 'endpoint'):
                        packets.check_pair(broken)

    def test_missing_or_unbound_helper(self):
        test = next(row for row in self.sample if row['kind'] == 'parallel')
        broken = deepcopy(test)
        broken['arms']['S']['launches'].pop()
        with self.assertRaisesRegex(ValueError, 'endpoint'):
            packets.check_pair(broken)
        with self.assertRaisesRegex(ValueError, 'symbol'):
            packets.check_pair(dict(test, helper='another'))

    def test_control_remainders_and_uso(self):
        self.assertEqual(packets.magic(80), [3435973837, (1 << 29) | 6])
        for label, split in (('bf16', 9), ('f32', 2)):
            row = self.proof['controls'][label]
            for arm, parts in [('S', split), ('T', 1)]:
                endpoint = row['arms'][arm]
                self.assertEqual(endpoint['pick'], row['index'])
                self.assertEqual(endpoint['grid'], parts * row['tiles'])
                self.assertEqual(endpoint['launches'][0]['raw'][20] >> 29, 1)

    def test_refused_dispatch(self):
        for line in ('case S 1 111101 REFUSED', 'case T 1 111111 MAIN_CHANGED', 'case S -1 ------ EXCEPTION'):
            with self.assertRaisesRegex(ValueError, 'refusal'):
                packets.decode(line)
