"""Usage: PYTHONPATH=tools python3 -B -m pytest -q tools/add11/test_price.py"""

import unittest

from add11 import pa_audit
from add11.price import bandwidth, price


class PriceTest(unittest.TestCase):
    def fixture(self, ga=3, batch=1, dtype='f16'):
        cell = dict(M=128, N=32, K=256, batch=batch, dtype=dtype)
        row = dict(arch='gfx942', natural=1, parts=2, ga=ga, cell=cell)
        before = dict(fp=20000, epilogue=3000, post=0, packet_sha256=['main1'])
        after = dict(fp=23000, epilogue=5000, post=4000 if ga == 2 else 0,
                     packet_sha256=['main2', 'helper'] if ga == 2 else ['main2'])
        return row, dict(S=before, T=after), dict(cycles_per_us=2100, bytes_per_us=16384, launch_us=2.5)

    def test_fixed_last(self):
        result = price(*self.fixture())
        self.assertEqual((result['S'], result['T']), (20000, 23000 - 2000 + 2100 * 2))
        self.assertEqual(result['launch_us'], 0)
        self.assertEqual(result, price(*self.fixture(dtype='fp8')))
        self.assertEqual(price(*self.fixture(batch=3))['T'], 21000 + 2100 * 6)

    def test_post_once(self):
        result = price(*self.fixture(ga=2))
        self.assertEqual((result['read_us'], result['write_us'], result['launch_us']), (2, 2, 2.5))
        self.assertEqual(result['T'], 23000 - 6000 + 2100 * 6.5)
        self.assertEqual(price(*self.fixture(ga=2, batch=4))['T'], 17000 + 2100 * 18.5)

    def test_debit_is_not_a_second_charge(self):
        row, bills, rates = self.fixture(ga=2)
        first = price(row, bills, rates)
        for field in ('epilogue', 'post'):
            bills['T'][field] += 800
            bills['T']['fp'] += 800
            self.assertEqual(first['T'], price(row, bills, rates)['T'])

    def test_refuse_mismatch(self):
        row, bills, rates = self.fixture()
        for key, value in (('arch', 'gfx950'), ('parts', 4), ('ga', 2)):
            with self.assertRaises(ValueError):
                price(dict(row, **{key: value}), bills, rates)
        bids = [dict(rates, cycles_per_us=1234), dict(rates, bytes_per_us=0), dict(rates, launch_us=float('nan'))]
        for bid in bids:
            with self.assertRaises(ValueError):
                price(row, bills, bid)

    def test_stream_debits_two_launches(self):
        level = dict(bytes=256 << 20, consecutive=dict(median=104), control=dict(median=2))
        self.assertEqual(bandwidth(level), 2.25 * (256 << 20) / 100)

    def test_audit_separates_credit_from_padding(self):
        row, arms, rates = self.fixture(batch=3)
        row.update(id='case', tiles=3)
        row['cell'].update(MT0=128, MT1=64)
        arms['T'].update(fp=21000, epilogue=8200)
        rates['bytes_per_us'] *= 4
        paid = price(row, arms, rates)
        bill = dict(case='case', arms=arms, PA=paid)
        prediction = dict(Fp=100 * (21000 / 20000 - 1), PA=100 * (paid['T'] / 20000 - 1))
        label = dict(case='case', ga=3, predicted_pct=prediction, observed=-1., resolved=False, between_pp=1.)
        call = pa_audit.decompose(row, label, bill, rates)
        self.assertFalse(call['from_native'])
        self.assertTrue(call['strong'])
        self.assertEqual((call['other_us'], call['charge_us'], call['delta_us']), (-2., 1.5, -.5))
        self.assertEqual(call['padding_headroom_us'], 1.5)
        summary = pa_audit.summarize([call])
        self.assertEqual(summary['padded_increment_covers_predicted_gain'], 1)
        self.assertEqual(summary['outcomes']['unresolved'], 1)
        self.assertEqual(summary['outcomes']['wins'], 0)
        prediction['PA'] += 1.e-9
        with self.assertRaisesRegex(ValueError, 'wrong reference'):
            pa_audit.decompose(row, label, bill, rates)
        paid['debit_cycles'] += 1
        with self.assertRaisesRegex(ValueError, 'changed components'):
            pa_audit.decompose(row, label, bill, rates)
