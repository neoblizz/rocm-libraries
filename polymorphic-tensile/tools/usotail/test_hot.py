"""Usage: PYTHONPATH=tools:tools/demand python3 -B -m unittest usotail.test_hot."""

import unittest

from guard import read
from usotail import hot


class HotTests(unittest.TestCase):
    def test_prices(self):
        _, cases = hot.inputs()
        key = next(iter(cases.values()))[0]
        price = read(hot.ROOT / hot.PRE)['rows'][0]
        for damaged in [price | {'key': key | {'uid': ''}}, price | {'key': key | {'index': True}},
                        {'capture_sha256': '0' * 64}, price | {'delta_cycles': {}},
                        price | {'delta_pct': price['delta_pct'] | {'ext': 1.}}]:
            with self.assertRaises((KeyError, ValueError)):
                hot.price(damaged, key, ('stock', 'ext'))

    def test_arms_and_identity(self):
        _, cases = hot.inputs()
        _, launch, gate, _ = next(iter(cases.values()))
        calls = launch[9]
        prefix = read(hot.ROOT / hot.RAW)['attempts'][0]['stdout'].removesuffix('END\n')
        slots = ''.join(f'SLOT {block} {slot} {int(slot in (1,2)) ^ (block % 2)} {calls} 1.000000000 1.000000000\n'
                        for block in range(10) for slot in range(4))
        raw = prefix + slots + 'END\n'
        self.assertEqual(len(hot.matched(raw, 'measure', launch, gate)['slots']), 40)
        for bad in (prefix + 'END\n', raw.replace('SLOT 9 3 1', 'SLOT 9 3 0'), raw + 'END\n',
                    raw.replace('GATE rows 1 0', 'GATE rows 1 1'), raw.replace('SLOT 1 1', 'SLOT 1 2')):
            with self.assertRaises(ValueError):
                hot.matched(bad, 'measure', launch, gate)
        with self.assertRaises(ValueError):
            hot.matched(raw, 'measure', launch, gate | {'outputs': {}})
