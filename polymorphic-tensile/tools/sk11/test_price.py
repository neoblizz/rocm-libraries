"""Usage: tools/sk11/cpu.sh test. Native end-to-end replay: tools/sk11/cpu.sh price."""

from copy import deepcopy
import math
import unittest

from graph_origami.evidence import parse, sha
from sk11 import controller, jobs, packets, price


class Pricing(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sample = parse(packets.EXPOSED.read_bytes())['rows']

    def test_rank_guard(self):
        for kind, expected in [('tree', 13), ('parallel', 17)]:
            rows = [row for row in self.sample if row['kind'] == kind]
            self.assertEqual(sum(map(price.rejects_hint, rows)), expected)
            self.assertTrue(all(any(price.hints(row)) for row in rows if price.rejects_hint(row)))
        self.assertTrue(any(any(price.hints(row)) and not price.rejects_hint(row) for row in self.sample))

    def test_refusal(self):
        row = self.sample[0]
        self.assertEqual(price.pair(dict(row, assignment='DynamicWorkQueue'))['abstain'],
                         'dynamic_or_unresolved_assignment')
        self.assertEqual(price.pair(dict(row, arms={}))['abstain'], 'missing_serialized_endpoint')
        self.assertEqual(price.pair(dict(row, parts=1))['abstain'], 'not_a_native_removal')
        broken = deepcopy(row)
        broken['arms']['T']['reduction'] = None
        self.assertEqual(price.pair(broken)['abstain'], 'unresolved_static_region')

    def test_live(self):
        gate = parse(controller.GATE.read_bytes())
        self.assertEqual(gate['jobs_sha256'], sha(jobs.JOBS.read_bytes()))
        self.assertTrue(gate['passed'])
        for row in self.sample:
            record = gate['cases'][row['id']]
            self.assertFalse(record['failed'] or record['pairs'])
            self.assertEqual(record['gates']['S'], record['gates']['A'])
            self.assertEqual(record['gates']['T'][0], record['gates']['S'][0])

    def test_frozen_arithmetic(self):
        freeze = parse(controller.FREEZE.read_bytes())
        self.assertEqual(freeze['gate_sha256'], sha(controller.GATE.read_bytes()))
        self.assertEqual(freeze['prices_sha256'], sha(price.OUTPUT.read_bytes()))
        self.assertEqual(freeze['predictions'].keys(), {row['id'] for row in self.sample})
        for row in self.sample:
            item = freeze['predictions'][row['id']]
            self.assertEqual(item['caveat'], price.CAVEAT)
            self.assertEqual(item['zero']['log_ratio'], 0.0)
            before, after = [item['endpoints'][arm] for arm in packets.ARMS]
            if price.rejects_hint(row):
                self.assertIsNone(item['F0'])
                self.assertEqual(before['sentinel'], after['sentinel'])
                self.assertEqual(item['abstain'], price.HINT_REFUSAL)
                continue
            self.assertEqual(item['F0']['delta_cycles'], after['cycles'] - before['cycles'])
            self.assertAlmostEqual(item['F0']['log_ratio'], math.log(after['cycles'] / before['cycles']))
            writes = row['tiles'] * (row['parts'] - (row['kind'] == 'tree'))
            self.assertEqual(before['partial_writes'], writes)
            self.assertEqual(after['partial_bytes'], 0)
            elements = writes * math.prod(row['tile'][:2]) if row['kind'] == 'tree' else math.prod(row['shape'][:2]) * row['parts']
            self.assertAlmostEqual(before['partial_bytes'], 16 * elements)

    def test_denominators(self):
        prices = parse(price.OUTPUT.read_bytes())
        self.assertEqual(prices['supply']['all']['priced'], 1852)
        self.assertEqual(prices['supply']['all']['no_ab_hints'], 1052)
        for section in ('supply', 'exposed'):
            for entry in prices[section].values():
                self.assertEqual(entry['priced'] + sum(entry['abstain'].values()), entry['cases'])
