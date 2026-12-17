"""Usage: PYTHONPATH=tools:tools/demand python3 -B -m unittest usotail.test_channel."""

import unittest

from usotail import address, channel, reader


class ChannelTests(unittest.TestCase):
    def test_post_hoc_offsets(self):
        from usotail import readout, ticket
        rows = ticket.controller(reader.STEP, readout.REGISTRATION, 'check', readout.PUBLICATION)
        result = channel.recover(rows)
        self.assertFalse(result['identified'])
        self.assertIsNone(result['columns'])
        masks = result['diagnostics']['xor_hypothesis']
        for pool, first in enumerate((24 << 20, 2 << 20)):
            sites = rows[480 * pool:480 * (pool + 1)]
            self.assertEqual(sum(offset < 2 << 20 for offset, _ in sites), 193)
            for domain in range(8):
                origin = sites[0][1][0][domain]
                baseline = origin.index(max(origin))
                wrong = [offset for offset, (reads, _) in sites
                         if reads[domain].index(max(reads[domain])) ^ baseline != address.channel(masks, offset)]
                self.assertEqual(min(wrong), first)

    def test_tagged(self):
        totals = [int(line.split()[-1]) for line in reader.outputs().splitlines() if line.startswith('CHECK ')]
        self.assertEqual(totals, list(range(512, 961 * 512, 512)))

    def test_reader(self):
        columns = [(1 << bit) >> 7 & 15 for bit in reader.BITS]
        records = []
        for offset in reader.offsets() * 2:
            index = address.channel(columns, offset)
            values = [[100 * int(slot == (index ^ domain)) for slot in range(16)] for domain in range(8)]
            records.append((offset, [values, values]))
        self.assertEqual(channel.recover(records)['columns'], columns)
        with self.assertRaises(ValueError):
            channel.recover(records[:-1])
        records[-1][1][0][3].reverse()
        self.assertFalse(channel.recover(records)['identified'])
        records[-1][1][0][3] = [100] * 16
        self.assertEqual(channel.recover(records)['dominance_failures'], 1)

    def test_interaction(self):
        natural = dict(off=4, on=8)
        self.assertFalse(address.interaction(natural, dict(off=2, on=4))['eligible'])
        self.assertFalse(address.interaction(natural, dict(off=8, on=8))['eligible'])
        self.assertTrue(address.interaction(natural, dict(off=4, on=4))['eligible'])

    def test_tail(self):
        self.assertEqual(address.tile(278, 9, 31, 1), (8, 30))
        self.assertEqual(address.tile(272, 9, 31, 1), (2, 30))
        self.assertEqual(address.tile(1, 9, 31, 1), (7, 3))
        self.assertEqual(address.pitches(1984, 2048, 64), (2112, 2112))

    def test_matrix(self):
        line = 'TCC_READ' + ''.join(f' {domain}:{channel_id}:10' for domain in range(8) for channel_id in range(16))
        self.assertEqual(reader.matrix(line, 'TCC_READ', 0), [[10] * 16] * 8)
        for damaged in [line.replace(' 0:1:', ' 0:0:'), line.replace(' 0:1:', ' 0:16:'), line[:-3]]:
            with self.assertRaises(ValueError):
                reader.matrix(damaged, 'TCC_READ', 0)
