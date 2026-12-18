#!/usr/bin/env python3
"""Usage: tools/gfx1201_10/cpu.sh -m unittest gfx1201_10.test_issue."""

from copy import deepcopy
from statistics import median
import unittest

from gfx1201_9.panel import read_lines
from gfx1201_10.issue_decode import VALU, WINDOWS, target, window
from gfx1201_10.issue_score import comparison, score
from gfx1201_10.single import COUNT, INVENTORY, PRICES, RULE
from gfx1201_10.traversal_predict import PAIR
from graph_origami.evidence import parse


class SetupPath(unittest.TestCase):
    def test_branch_target_uses_the_following_pc_and_word_units(self):
        self.assertEqual(target(20, ('s_cbranch_scc1', '', bytes.fromhex('5900a2bf'))), 380)
        for payload in ('ffffa2bf', '5900a1bf', '0000a2bf', '5900'):
            with self.assertRaises(ValueError):
                target(20, ('s_cbranch_scc1', '', bytes.fromhex(payload)))

    def test_window_rejects_other_predicates_instructions_and_bytes(self):
        payload = bytes(4)
        sequence = [('s_sext_i32_i16', 's2, s4', payload), ('s_cmp_gt_i32', 's2, 1', payload),
                    ('s_cbranch_scc1', '', bytes.fromhex('0300a2bf')), ('s_cmp_ge_i32', 's2, 0', payload),
                    ('s_cbranch_scc1', '', bytes.fromhex('2200a2bf')), ('s_abs_i32', '', payload)]
        sequence += [(opcode, '', payload) for opcode, count in VALU.items() for _ in range(count)]
        sequence.append(('s_wait_alu', '', payload))
        code = b''.join(entry[2] for entry in sequence)
        instructions = {4 * index: entry for index, entry in enumerate(sequence)}
        self.assertEqual(window(code, 0, instructions)['valu_slots'], 33)
        for offset, change in [(4, ('s_cmp_gt_i32', 's2, 2', payload)), (12, ('s_cmp_ge_i32', 's3, 0', payload)),
                               (24, ('s_branch', '', payload)), (28, ('v_mul_lo_u32', '', payload))]:
            with self.assertRaises(ValueError):
                window(code, 0, {**instructions, offset: change})
        with self.assertRaisesRegex(ValueError, 'different dispatch text'):
            window(code[:42] + b'\x01' + code[43:], 0, instructions)

    def test_registered_geometry_and_delta(self):
        for proof, forecast in zip(read_lines(WINDOWS), read_lines(PRICES), strict=True):
            natural, edited = (forecast['ends'][name] for name in ('on', 'wgm1'))
            self.assertEqual(proof['window'], forecast['window'])
            self.assertEqual(proof['valu_slots'], 33)
            terms = natural['issue']
            self.assertEqual(terms['batches'], (terms['waves'] + 1) // 2)
            self.assertEqual(terms['valu_cycles'], 1)
            stock = natural['cycles']['stock']
            expected = stock + 33 * terms['batches'] * terms['rounds']
            self.assertEqual(natural['cycles']['issue'], expected)
            self.assertEqual(terms['additive'], expected - stock)
            self.assertEqual(edited['issue']['additive'], 0)
            self.assertEqual(natural['cycles']['stock'], edited['cycles']['stock'])
            self.assertLess(forecast['contrasts'][PAIR]['log_ratio']['issue'], 0)


class PairedScore(unittest.TestCase):
    def test_only_first_32_set_floor_but_all_can_confirm(self):
        prices = {row['id']: row for row in read_lines(PRICES)}
        order = parse(INVENTORY.read_bytes())['replicas']
        contract = dict(between_ids=order[:32], secondary=parse(RULE.read_bytes())['secondary'])
        primary = {key: dict(id=key, cohort='single', deltas={PAIR: dict(log_ratio=-.025, floor=.001)})
                   for key in prices}
        repeat = {key: deepcopy(primary[key]) for key in order}
        for index, entry in enumerate(repeat.values()):
            entry['deltas'][PAIR]['log_ratio'] = -.02 if index < 32 else -.14
        repeat[order[-1]]['deltas'][PAIR]['log_ratio'] = .06
        rows, summary = score(primary, repeat, prices, contract)
        self.assertAlmostEqual(summary['between']['floor'], .005)
        self.assertAlmostEqual(summary['full_between_diagnostic']['floor'], .115)
        self.assertEqual(summary['confirmation']['full'], COUNT - 1)
        self.assertEqual(summary['confirmation']['opposite'], 1)
        self.assertEqual(summary['confirmation']['first_alone'], 0)
        self.assertTrue(all(row['deltas'][PAIR]['log_ratio'] == -.025 for row in rows))
        contract['between_ids'] = order[1:33]
        with self.assertRaisesRegex(ValueError, 'wrong between'):
            score(primary, repeat, prices, contract)

    def test_flat_tie_is_not_a_strict_pass(self):
        guesses = [-.01] * COUNT
        result = comparison([-.05] * COUNT, guesses, [median(guesses)] * COUNT, 'flat_issue')
        self.assertEqual(result['paired_gap_ci95'], [0., 0.])
        with self.assertRaises(ValueError):
            comparison(guesses[:-1], guesses, guesses, 'zero')
