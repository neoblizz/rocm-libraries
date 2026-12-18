"""Usage: tools/sk11/cpu.sh test."""

import unittest

from graph_origami.evidence import parse
from sk11 import fresh, packets


class Exclusions(unittest.TestCase):
    def test_joint_alias_chain(self):
        blocked = {key: set() for key in packets.KEYS}
        blocked['uid'].add('1')
        entries = [('4', 'x', 'four', 'last'), ('3', 'x', 'three', 'trimmed'), ('2', 's', 'two', 'trimmed'),
                   ('1', 's', 'one', 'letters'), ('5', 'y', 'unseen', 'missing')]
        fresh.close(blocked, entries)
        self.assertEqual(blocked['uid'], {'1', '2', '3', '4'})
        self.assertEqual(blocked['body'], {'one', 'two', 'three', 'four'})

    def test_manifest(self):
        supply = parse(fresh.OFFER.read_bytes())
        self.assertEqual(fresh.projection(supply['rows']), supply['eligible'])
        self.assertEqual(supply['after_exposed']['all']['problem'], 375)
        self.assertEqual(supply['eligible']['all']['problem'], 308)
        blocked = {key: set() for key in packets.KEYS}
        fresh.include(blocked, parse(packets.EXPOSED.read_bytes())['rows'])
        self.assertTrue(all(fresh.fresh(row, blocked) for row in supply['rows']))
        self.assertTrue(all('F0' not in row and 'observed' not in row for row in supply['rows']))
