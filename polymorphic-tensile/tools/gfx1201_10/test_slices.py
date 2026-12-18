#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools python3 -B -m unittest gfx1201_10.test_slices."""

import unittest

from gfx1201_10.slices import Window, assembly_id


class Checks(unittest.TestCase):
    def test_random_barrier_labels_keep_branch_identity(self):
        before = 'label_skipCBPreSignal_0000000000000000'
        after = 'label_skipCBPreSignal_1111111111111111'
        source = f's_branch {before}\n{before}:\n{after}:\n'
        self.assertEqual(assembly_id(source), assembly_id(source.replace('0', 'a')))
        self.assertNotEqual(assembly_id(source), assembly_id(source.replace(before, after, 1)))
        self.assertNotEqual(assembly_id(source), assembly_id(source.replace('s_branch', 's_cbranch_scc1')))

    def test_mask_branch_and_round_up(self):
        window = Window(['s_lshr_b32 s0, s[sgprSizesSum+0], 7', 's_and_b32 s1, s[sgprSizesSum], 127',
                         's_addc_u32 s0, s0, 0', 'label_again:', 's_cmp_ge_u32 s0, s2',
                         's_cbranch_scc1 label_done', 's_lshr_b32 s2, s2, 1', 's_branch label_again', 'label_done:'])
        self.assertEqual(window.run(SizesSum=384, s2=32)['s2'], 2)
        self.assertEqual(window.run(SizesSum=385, s2=32)['s2'], 4)

    def test_vector_correction_only_when_active(self):
        window = Window(['v_cmp_ge_u32 vcc_lo, v1, s1', 's_mov_b32 exec_lo, vcc_lo', 'v_add_nc_u32 v0, 1, v0',
                         'v_sub_nc_u32 v1, v1, s1', 's_mov_b32 exec_lo, -1', 'v_readfirstlane_b32 s2, v1'])
        for dividend in (7, 8):
            got = window.run(v0=0, v1=dividend, s1=8)
            self.assertEqual((got['v0'], got['s2']), divmod(dividend, 8))

    def test_unknown_opcode_or_unbounded_loop_refused(self):
        for lines in (['new_op s0, 0'], ['here:', 's_branch here'], ['s_set_vgpr_msb 1']):
            with self.assertRaises(ValueError):
                Window(lines).run()
