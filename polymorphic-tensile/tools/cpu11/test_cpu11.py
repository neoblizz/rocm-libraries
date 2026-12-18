"""Usage: python3 -B -m unittest discover -s tools/cpu11. Pure CPU contracts."""

from copy import deepcopy
from pathlib import Path
import sys
import unittest

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from cpu11.attribute import association, counterfactual, ranks
from cpu11.panels import footprint, sectors
from gfx1201_9.score import midranks
from graph_core import wgm_tile


CASE = dict(M=53, N=38, K=79, mt=[16, 16, 16], grid=12, dtype='bf16', layout='TN',
            su=8, shift=0, pgr=1, sum=1, effective=4, threads=128, code='bound')


def tick_oracle(case, mapping, live):
    """Direct enumeration for the 4×3, four-full-steps-plus-tail test fixture."""
    gross, unique = [0, 0], [0, 0]
    for start in range(0, 12, live):
        for tick in range(5):
            seen = set()
            for rank in range(start, min(start + live, 12)):
                tile = wgm_tile(rank, 4, 3, mapping)
                phase = tile[case['sum']] if case['effective'] else 0
                step = (tick + phase) % 4 if tick < 4 else 4
                for side, index in enumerate(tile):
                    outer = case['M'] if side == 0 else case['N']
                    inner = case['layout'][side] == ('T' if side == 0 else 'N')
                    addresses = set()
                    for coord in range(index * 16, min(outer, (index + 1) * 16)):
                        for offset in range(step * 16, min(case['K'], (step + 1) * 16)):
                            address = coord * case['K'] + offset if inner else offset * outer + coord
                            addresses.add((coord if inner else offset, address * 2 // 64))
                    gross[side] += len(addresses) * 64
                    key = side, index, step
                    if key not in seen:
                        unique[side] += len(addresses) * 64
                        seen.add(key)
    return gross, unique


class PanelTest(unittest.TestCase):
    def test_periodic_sector_alignment(self):
        for stride in (32, 64, 70):
            expected = sum(64 * (1 + ((58 + offset * stride) % 64 + 13) // 64) for offset in range(67))
            self.assertEqual(sectors(58, stride, 67, 14), expected)

    def test_same_tick_accounting_including_tail_short_band_and_edge_panels(self):
        for layout, driver, effective in [('TN', 1, 4), ('NT', 0, 4), ('TT', 0, 0), ('NN', 1, 0)]:
            case = dict(CASE, layout=layout, sum=driver, effective=effective, su=8 if effective else 0)
            for mapping in (1, 8):
                result = footprint(case, mapping, 5)
                self.assertEqual((result['requested'], result['distinct']), tick_oracle(case, mapping, 5))

    def test_full_cohort_order_is_not_a_locality_treatment_for_this_proxy(self):
        left, right = [footprint(CASE, mapping, 12) for mapping in (8, 1)]
        self.assertNotEqual(left['dispatch'], right['dispatch'])
        self.assertEqual(left['distinct'], right['distinct'])
        self.assertEqual(left['requested'], right['requested'])

    def test_refuse_wrong_clamp_grid_or_type(self):
        for change in [dict(effective=0), dict(grid=8), dict(dtype='f64')]:
            with self.assertRaises(ValueError):
                footprint({**CASE, **change}, 1, 12)

    def test_only_natural_endpoint_pays_and_work_is_checked(self):
        arms = {'on': footprint(CASE, 8, 12), 'wgm1': footprint(CASE, 1, 12)}
        work = dict(code='bound', valu_slots=33, steps=1, live=12, issue_cycles=-66,
                    requested=arms['on']['requested'], distinct={arm: result['distinct'] for arm, result in arms.items()})
        before = dict(cycles=dict(stock=66, traffic=50),
                      traffic=dict(l2_miss_bytes=20, dram_read_bytes=0, concentration=0))
        after = deepcopy(before)
        after['traffic']['l2_miss_bytes'] = 10
        contrast = dict(log_ratio=dict(serial_l2=0), delta_cycles=dict(serial_l2=0))
        price = dict(ends=dict(on=before, wgm1=after), dispatch_sha256=[arm['dispatch'] for arm in arms.values()],
                     contrasts={'wgm1/on': contrast})
        row = counterfactual(CASE, price, work)
        self.assertAlmostEqual(row['issue'], np.log(.5))
        self.assertEqual((row['distinct'], row['misses']), (0, -10))
        for change in (dict(steps=2), dict(valu_slots=32), dict(issue_cycles=66), dict(live=0),
                       dict(code='unbound'), dict(requested=[1, 2])):
            with self.assertRaises(ValueError):
                counterfactual(CASE, price, {**work, **change})

    def test_frozen_issue_subtraction_need_not_be_an_integer(self):
        from cpu11.panels import ARCHIVE
        from graph_origami.evidence import parse

        directory = ARCHIVE / 'single'
        case, price = (parse((directory / (name + '.jsonl')).read_bytes().splitlines()[50])
                       for name in ('panel', 'predictions'))
        self.assertEqual(case['id'], 's050')
        arms = {tag: footprint(case, mapping, 32) for tag, mapping in [('on', 8), ('wgm1', 1)]}
        work = dict(code=case['code'], valu_slots=33, steps=(case['grid'] + 63) // 64, live=32,
                    window=price['window'], issue_cycles=-858, requested=arms['on']['requested'],
                    distinct={tag: arm['distinct'] for tag, arm in arms.items()})
        contrast = price['contrasts']['wgm1/on']
        self.assertNotEqual(contrast['delta_cycles']['issue'], work['issue_cycles'])
        self.assertEqual(counterfactual(case, price, work)['issue'], contrast['log_ratio']['issue'])
        price['ends']['on']['cycles']['issue'] += 1
        with self.assertRaisesRegex(ValueError, 'issue freeze'):
            counterfactual(case, price, work)


class RankTest(unittest.TestCase):
    def test_repeated_ids_are_tied_in_each_bootstrap_draw(self):
        values = [5, 3, 2, 2, 6]
        draws = np.array([[2, 1, 4, 1, 3], [0, 1, 2, 3, 4], [2, 2, 2, 2, 2]])
        actual = ranks(values, draws)
        for row, sample in zip(actual, draws, strict=True):
            expected = np.array(midranks([values[index] for index in sample]))
            np.testing.assert_array_equal(row, 2 * (expected - expected.mean()))
        self.assertEqual(association(values, values, draws), dict(rho=1, ci95=[1, 1], valid_draws=2))
        self.assertIsNone(association([4] * 5, values, draws)['rho'])
