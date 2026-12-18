"""Usage: PYTHONPATH=tools:tools/demand python3 -B -m unittest gfx950_11.test_packets"""

from copy import deepcopy
import unittest

from cover11 import wire
from gfx950_11 import release, sk_packets
from graph_origami.evidence import parse, sha


class Packets(unittest.TestCase):
    def test_main_aliases_cover_both_releases(self):
        table = parse(release.ALIASES.read_bytes())
        aliases = deepcopy(table['by_body'])
        for path in (release.EXPOSURE, sk_packets.EXPOSURE):
            self.assertEqual(table['sources'][path.name], sha(path.read_bytes()))
            for item in parse(path.read_bytes())['identities']:
                record = aliases.pop(item['body'])
                self.assertEqual(record['symbol'], item['symbol'])
                self.assertEqual(record['numeric_uid'], item['numeric_uid'])
                self.assertEqual(record['code'] == item['body'], record['trailing_zeros'] == 0)
        self.assertFalse(aliases)

    def test_exclusions(self):
        for module, count, keys in ((release, 6, 6), (sk_packets, 50, 343)):
            excluded = parse(module.EXPOSURE.read_bytes())
            identities = excluded['identities']
            self.assertEqual(len({item['uid'] for item in identities}), count)
            self.assertEqual(len({item['body'] for item in identities}), count)
            self.assertEqual(sum(len(item['problems']) for item in identities), keys)
            self.assertEqual(sha(module.PLAN.read_bytes()), excluded['packets'])
            self.assertEqual(sha(module.BUILD.read_bytes()), excluded['build'])

    def test_wire_and_gradient_workspace(self):
        frame = parse(release.PLAN.read_bytes())
        for row in frame['rows']:
            kernel = frame['kernels'][row['uid']]
            wire.identity(row, kernel)
            item = frame['packets'][row['id']]['T']
            main, post = item['launches']
            wire.validate(row, kernel, 'T', item, main, post)
            with self.assertRaisesRegex(ValueError, 'allocation'):
                wire.validate(row, kernel, 'T', item, dict(main, space=main['space'] - row['bias_workspace']), post)

    def test_static_and_queue_are_not_gsu(self):
        frame = parse(sk_packets.PLAN.read_bytes())
        for uid, arms in frame['packets'].items():
            kernel = frame['kernels'][uid]
            for arm, item in arms.items():
                parts = 4 if kernel['key'][3] == 8192 and arm != 'zero' else 1
                decoded = sk_packets.check_words(item['raw'], arm, kernel, item['grid'], item['workspace'])
                self.assertEqual(decoded['parts'], parts)
                self.assertEqual(item['natural'], 0)
                self.assertEqual(item['calls'], 1)
                for offset in (1, 3, 16, 18, 20, 21, 26):
                    raw = deepcopy(item['raw'])
                    raw[offset] ^= 1
                    with self.assertRaises(ValueError):
                        sk_packets.check_words(raw, arm, kernel, item['grid'], item['workspace'])
