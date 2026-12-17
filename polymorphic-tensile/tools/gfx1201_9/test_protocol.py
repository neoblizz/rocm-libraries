#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools:tools/demand python3 -B -m unittest gfx1201_9.test_protocol. CPU; no private logs."""

from collections import Counter, defaultdict
from copy import deepcopy
from itertools import islice
import math
import unittest

from gfx1201_9.panel import BASE, CASES, OUT, expand, read_lines
from gfx1201_9.predict import METHODS, PRICES, SCREEN, design, transition
from gfx1201_9.receipt import decode, schedule
from gfx1201_9.record import edge_weight
from gfx1201_9.score import difference, metrics, midranks, mirrored, recover, replay, spearman, transcript
from gfx1201_9.worker import RECEIPTS, RULE, forecast
from graph_origami.evidence import GRAPH, parse, sha, verified


class Registration(unittest.TestCase):
    def test_alias_closure_is_transitive(self):
        identities = {1: dict(index=1, uid='alpha', symbol='old', body='first', code='shared'),
                      2: dict(index=2, uid='beta', symbol='middle', body='second', code='shared'),
                      3: dict(index=3, uid='gamma', symbol='middle', body='third', code='last')}
        blocked = defaultdict(set, uid={'gamma'})
        expand(blocked, identities)
        self.assertEqual(blocked['index'], {1, 2, 3})
        self.assertIn('first', blocked['body'])

    def test_registry(self):
        spec = parse(RULE.read_bytes())
        graph = parse(verified(GRAPH, BASE))
        self.assertFalse(set(spec['edges']) - {edge['id'] for edge in graph['edges']})
        self.assertEqual(spec['predicted_delta']['sha256'], sha(PRICES.read_bytes()))
        screen = parse(SCREEN.read_bytes())
        rows = read_lines(CASES)
        self.assertEqual([row['id'] for row in rows if row['id'] not in screen['withheld']], screen['cleared'])
        self.assertEqual(len(screen['cleared']), 224)
        for key in ('code', 'body', 'symbol', 'solution_index', 'uid'):
            self.assertEqual(len(rows), len({row[key] for row in rows}))
        self.assertEqual(screen['archive'], sha((OUT / 'archive.json').read_bytes()))
        self.assertTrue(set(screen['cleared']).isdisjoint(screen['withheld']))

    def test_fixed_incumbent(self):
        for case, price, proof in forecast().values():
            arms, proposal, contrasts = design(case)
            self.assertEqual(price['arms'], arms)
            self.assertEqual(price['proposal'], proposal)
            self.assertEqual(set(price['contrasts']), set(contrasts))
            endpoints = price['ends']
            original, strict = case['words']
            self.assertEqual(original & 65535, strict)
            self.assertEqual(endpoints['remove']['word'], original & 0xff00ffff)
            for tag in arms:
                self.assertEqual(endpoints[tag]['word'] & 65535, strict)
                if tag in ('panel', 'strip'):
                    self.assertEqual(proof['dense']['code'], case['code'])
                    self.assertNotEqual(proof[tag]['code'], case['code'])
                    self.assertEqual(endpoints[tag]['word'], strict)
            for contrast in contrasts:
                self.assertEqual(transition(endpoints, contrast), price['contrasts'][contrast])


class Transcript(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.items = forecast()
        with RECEIPTS.open('rb') as stream:
            cls.rows = {row['id']: row for row in map(parse, islice(stream, 24))}

    def test_first_and_packed(self):
        for name in ('r000', 'r001', 'r027'):
            replay(self.rows[name], *self.items[name])

    def test_packet_and_gate_mutations(self):
        case, price, proof = self.items['r027']
        row = self.rows['r027']
        stdout, stderr = transcript(row, case, price)
        mutations = [(stdout.replace(b'GATE rows 1 0 ', b'GATE rows 1 1 '), stderr),
                     (stdout.replace(b'SLOT 0 0 0 ', b'SLOT 0 0 1 '), stderr),
                     (stdout.replace(proof['strip']['image'].encode(), proof['panel']['image'].encode()), stderr),
                     (stdout.replace(b'END\n', b''), stderr), (stdout, b'unknown diagnostic\n')]
        for offset in (4, 8, 16, 32, 104):
            changed = deepcopy(row)
            packet = bytearray.fromhex(changed['normalized'])
            packet[offset] ^= 1
            changed['normalized'] = packet.hex()
            if offset == 4:
                with self.assertRaises(ValueError):
                    replay(changed, case, price, proof)
            else:
                mutations.append(transcript(changed, case, price))
        for changed, error in mutations:
            with self.assertRaises(ValueError):
                decode(case, price, proof, changed, error, True)

    def test_changed_slot(self):
        record = deepcopy(self.rows['r000'])
        record['event_us'][2] *= 1.1
        with self.assertRaisesRegex(ValueError, 'transcript hash'):
            replay(record, *self.items['r000'])


class Statistics(unittest.TestCase):
    def test_edge_weight_is_absolute_percentage_not_log(self):
        rows = [dict(deltas={'strict/on': dict(log_ratio=math.log(value))}) for value in (0.75, 1.5)]
        weight = edge_weight(rows, 'strict/on')
        self.assertAlmostEqual(weight['median_abs_pct'], 37.5)
        self.assertAlmostEqual(weight['p90_abs_pct'], 47.5)
        self.assertAlmostEqual(weight['signed_median_pct'], 12.5)

    def test_mirror_cancels_log_linear_drift(self):
        for width in (5, 6, 7):
            order = list(schedule(width))
            for block in range(2 * width):
                labels = [arm for cycle, _, arm in order if cycle == block]
                self.assertEqual(labels, labels[::-1])
                self.assertEqual(Counter(labels), {arm: 2 for arm in range(width)})
            samples = [math.exp(0.007 * slot + (arm % (width - 1)) * 0.03) for _, slot, arm in order]
            arms = ['on', 'strict'] + [str(index) for index in range(width - 3)]
            centers, _ = mirrored(dict(event_us=samples), arms)
            for delta in difference(centers, 'strict/on'):
                self.assertAlmostEqual(delta, 0.03)
            for delta in difference(centers, 'clone/on'):
                self.assertAlmostEqual(delta, 0)

    def test_constant_sign_and_midranks(self):
        self.assertEqual(midranks([4, 2, 2, 0]), [4, 2.5, 2.5, 1])
        self.assertIsNone(spearman([0, 1], [0, 0]))
        self.assertAlmostEqual(spearman([4, 2, 2, 0], [1, 3, 3, 7]), -1)
        row = dict(id='test', deltas={'pair': dict(log_ratio=-0.08, floor=0.02, resolved=True, magnitude=True)})
        forecasts = dict(zero=0, **{method: -0.1 for method in METHODS})
        estimate = metrics([row], {'test': dict(contrasts={'pair': dict(log_ratio=forecasts)})}, 'pair')
        self.assertEqual(estimate['methods']['zero']['sign_hits'], 0)
        self.assertEqual(estimate['methods']['traffic']['sign_hits'], 1)
        self.assertAlmostEqual(estimate['methods']['traffic']['gap_vs_zero'], -0.06)

    def test_parity_and_nonregression_are_distinct(self):
        deltas = {pair: dict(log_ratio=value, floor=0.02) for pair, value in
                  [('strict/on', 0.02), ('col/on', -0.02), ('col/strict', -0.04)]}
        row = dict(id='test', deltas=deltas, null_median=0)
        self.assertIsNone(recover(row, 'col'))
        deltas['strict/on']['log_ratio'] = 0.03
        self.assertTrue(recover(row, 'col')['parity'])
        deltas['col/on']['log_ratio'] = -0.021
        self.assertTrue(recover(row, 'col')['faster'])
        self.assertFalse(recover(row, 'col')['parity'])
        self.assertTrue(recover(row, 'col')['strict_check'])
        row['null_median'] = 0.011
        self.assertFalse(recover(row, 'col')['strict_check'])


if __name__ == '__main__':
    unittest.main()
