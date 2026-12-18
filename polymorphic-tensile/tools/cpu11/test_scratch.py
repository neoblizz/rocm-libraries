"""Usage: tools/gfx1201_10/cpu.sh -m unittest cpu11.test_scratch. Synthetic post-join code."""

from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from cpu11 import scratch
from cpu11.test_instrument import instruction


class ScratchTest(unittest.TestCase):
    def test_register_ranges_and_banks(self):
        self.assertEqual(scratch.operands('s[15:17], v[8:11], s6, v11, s110, v69'), {'s16', 's17', 'v8', 'v9'})

    def test_diamond_and_back_edge(self):
        code = {0: instruction('s_cbranch_scc1', displacement=1), 4: instruction('s_mov_b32', 's11, 0'),
                8: instruction('s_mul_i32', 's11, s11, 16'), 12: instruction('s_cbranch_scc1', displacement=-2),
                16: instruction('s_endpgm')}
        self.assertEqual(scratch.first(code), ([(4, 's11', 's_mov_b32', True), (8, 's11', 's_mul_i32', False)], []))
        code[0] = instruction('s_branch', displacement=1)
        self.assertEqual(scratch.first(code), ([(8, 's11', 's_mul_i32', False)], []))
        code[8] = instruction('s_setpc_b64', 's[2:3]')
        self.assertIn((8, 's11', 's_setpc_b64'), scratch.first(code)[1])

    def test_carry_output_and_source_alias(self):
        code = {0: instruction('v_add_co_u32', 'v7, vcc_lo, v1, v7'),
                4: instruction('s_mov_b64', 's[16:17], s[10:11]'), 8: instruction('s_endpgm')}
        touches, frontier = scratch.first(code)
        self.assertEqual(frontier, [])
        self.assertEqual(touches, [(0, 'v7', 'v_add_co_u32', False), (0, 'vcc_lo', 'v_add_co_u32', True),
                                   (4, 's11', 's_mov_b64', False), (4, 's16', 's_mov_b64', True),
                                   (4, 's17', 's_mov_b64', True)])

    def test_indirect_path_retained_alongside_direct_write(self):
        code = {0: instruction('s_mov_b32', 's18, 1'), 4: instruction('s_cbranch_scc1', displacement=1),
                8: instruction('s_mov_b32', 's11, 0'), 12: instruction('s_getpc_b64', 's[28:29]')}
        touches, frontier = scratch.first(code)
        self.assertIn((8, 's11', 's_mov_b32', True), touches)
        self.assertEqual({name for _, name, _ in frontier}, scratch.TRACK - {'s18'})
