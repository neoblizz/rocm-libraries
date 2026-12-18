"""Usage: bash tools/gfx950_11/cpu.sh test (fresh masked replay included)."""

from copy import deepcopy
import subprocess
import unittest

from gfx950_11 import price, release, sk_packets
from graph_origami.evidence import ROOT, parse, sha


class Price(unittest.TestCase):
    def test_masked_replay(self):
        result = subprocess.check_output(['bash', 'tools/gfx950_11/cpu.sh', 'price'], cwd=ROOT, text=True)
        self.assertEqual(result.strip().splitlines()[-1], sha(price.OUTPUT.read_bytes()))

    def test_differences_and_explicit_refusals(self):
        prices = parse(price.OUTPUT.read_bytes())
        self.assertEqual(price.edit(prices), parse(price.EDIT.read_bytes()))
        ratios = prices['memory_ratios']
        self.assertEqual(ratios['0x75a3'], ratios['0x75a0'])
        self.assertNotEqual(ratios['0x75a3'], ratios['0x75a8'])
        for case, row in prices['rows'].items():
            self.assertEqual(row['zero']['delta_pct'], 0)
            for method in ('Fp', 'F2', 'F2+GA3'):
                self.assertIsNone(row[method])
                self.assertTrue(prices['unavailable'][method])
            for bill in row['F0'].values():
                before, after = [bill['endpoints'][arm] for arm in price.CASES[row['regime']]]
                self.assertEqual(after['cycles'] - before['cycles'], bill['delta_cycles'])
                self.assertAlmostEqual(100 * (after['cycles'] / before['cycles'] - 1), bill['delta_pct'])
                if row['regime'] == 'GA2':
                    self.assertEqual(bill['raw_stock_delta_cycles'], 0)
                    self.assertEqual(after['grid'], 2 * before['grid'])
                self.assertEqual(bill['delta_cycles'] == 0, case == 'ga4-37')
            self.assertEqual(row['pci_shift_pp'] == 0, case == 'ga4-37')

    def test_wrong_mode_or_packet_refused(self):
        frame = parse(sk_packets.PLAN.read_bytes())
        for uid, arms in frame['packets'].items():
            with self.assertRaisesRegex(ValueError, 'static tree only'):
                price.ga4(frame['kernels'][uid], 'ample', arms['queue'])
        frame = parse(release.PLAN.read_bytes())
        row = frame['rows'][0]
        packet = deepcopy(frame['packets'][row['id']]['T'])
        packet['launches'][1]['sha'] = '0' * 64
        with self.assertRaisesRegex(ValueError, 'packet digest'):
            price.ga2(row, frame['kernels'][row['uid']], 'T', packet)
