"""Usage: tools/gfx1201_10/cpu.sh -m unittest cpu11.test_forecast. No native calls."""

from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from cpu11.forecast import CHAIN, combine
from cpu11.wire import PAIRS, TRAVERSAL


def fixture(issue):
    case = dict(grid=65, threads=128)
    ends, work = {}, {}
    for side, label, charge, misses in (('on', 'N', issue, 100), ('wgm1', 'B', 0, 125)):
        work[side] = dict(live=32, requested=[600, 900], distinct=[600, 300], extra_cycles=charge)
        ends[side] = dict(word=1, traversal=TRAVERSAL[label], axes=['rows', 'cols'], input_sha256=label,
                          traffic=dict(l2_miss_bytes=misses, dram_read_bytes=2 * misses),
                          cycles=dict(stock=5000, traffic=5300 + misses, issue=5000 + charge))
    return case, ends, work


class ForecastTest(unittest.TestCase):
    def test_shadow_separates_work_and_traffic(self):
        decision = combine(*fixture(132))
        self.assertEqual(CHAIN, 462)
        self.assertEqual(decision['setup_cycles'], 3 * 462)
        self.assertEqual(decision['arms']['H']['order'], 1)
        self.assertEqual(decision['arms']['H']['traversal'], 0x08010018)
        comparisons = decision['contrasts']
        self.assertEqual(tuple(comparisons), PAIRS)
        self.assertEqual(comparisons['B/N']['delta_cycles']['total'], 25 - 3 * 462)
        self.assertEqual(comparisons['H/G']['delta_cycles']['total'], 25)
        self.assertEqual(comparisons['J/H']['delta_cycles']['total'], -3 * 462)
        self.assertEqual(comparisons['J/H']['delta_work']['valu_instructions'], -65 * 4 * 33)
        self.assertEqual(comparisons['H/G']['delta_work']['valu_instructions'], 0)
        for pair in ('G/N', 'J/B', 'U/N'):
            self.assertEqual(set(comparisons[pair]['log_ratio'].values()), {0})

    def test_larger_issue_not_double_charged(self):
        self.assertEqual(combine(*fixture(1980))['setup_cycles'], 1980)
        case, ends, work = fixture(132)
        work['wgm1']['live'] += 1
        with self.assertRaises(ValueError):
            combine(case, ends, work)
