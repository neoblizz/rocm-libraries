"""Usage: tools/sk11/cpu.sh test"""

import math
import unittest

from graph_origami.evidence import parse, sha
from sk11 import audit, controller, effects, price


class K3(unittest.TestCase):
    def test_contrast_sign_and_drift(self):
        events = [entry for block in range(8) for entry in ([1, 2, 2, 1] if block % 2 == 0 else [2, 1, 1, 2])]
        drift = [value * math.exp(0.05 * index) for index, value in enumerate(events)]
        result = effects.contrast([drift, [1] * 32])
        self.assertAlmostEqual(result['pct'], 100)
        self.assertAlmostEqual(result['sd_log'], 0)
        with self.assertRaisesRegex(ValueError, 'incomplete'):
            effects.contrast([events[:-1], events])

    def test_freshness_and_scope(self):
        results = parse(effects.OUTPUT.read_bytes())
        self.assertEqual(results['freeze'], sha(controller.FREEZE.read_bytes()))
        self.assertEqual(results['timed'], sha(audit.TIMED.read_bytes()))
        self.assertEqual(parse(price.EDIT.read_bytes())['measured_delta'], effects.observed(results))
        self.assertEqual(len(results['cases']), 64)
        self.assertEqual(results['by_kind']['all']['paired']['n'], 34)
        self.assertEqual(results['zero_hint']['all']['paired']['n'], 19)

    def test_zero_hint_rule(self):
        results = parse(effects.OUTPUT.read_bytes())
        eligible = [row for row in results['cases'].values() if row['no_ab_hints']]
        for row in eligible:
            own = [abs(peer['SA']['log_ratio']) for peer in results['cases'].values() if peer['gpu'] == row['gpu']]
            self.assertEqual(len(own), 8)
            self.assertEqual(row['resolved'], abs(row['ST']['log_ratio']) > max(own))
        self.assertEqual(results['propose'], all(sum(row['resolved'] for row in eligible if row['kind'] == kind) > size / 2
                                                 for kind, size in [('tree', 12), ('parallel', 7)]))
