"""Usage: tools/sk11/cpu.sh test"""

import unittest

from graph_origami.evidence import parse
from perfwave9 import trace
from sk11 import jobs, packets


class Commands(unittest.TestCase):
    def test_staging(self):
        pinned = parse(jobs.JOBS.read_bytes())
        sample = parse(packets.EXPOSED.read_bytes())['rows']
        self.assertEqual(jobs.bind(sample, pinned['build']), pinned)
        for row in sample:
            case, arms, pairs = trace.decode(pinned['jobs'][row['id']]['command'])
            self.assertEqual(case, row['id'])
            self.assertEqual(list(arms), ['S', 'T', 'A'])
            self.assertEqual(set(pairs), {'SA', 'ST'})
            self.assertEqual(arms['S'][0][1:], arms['A'][0][1:])
            self.assertEqual(arms['S'][1], arms['A'][1])
            self.assertEqual(arms['S'][2], [line.replace('PACK A ', 'PACK S ') for line in arms['A'][2]])
            self.assertEqual(arms['T'][1], '0')
            self.assertEqual(arms['S'][0][1:], arms['T'][0][1:])
            self.assertEqual(trace.decode(jobs.command(row, aa=False))[2], ['ST'])
