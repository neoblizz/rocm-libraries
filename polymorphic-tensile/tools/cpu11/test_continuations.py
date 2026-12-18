"""Usage: tools/gfx1201_10/cpu.sh -m unittest cpu11.test_continuations. Synthetic s11 transfers."""

from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from cpu11 import continuations
from cpu11.test_instrument import instruction


class ContinuationsTest(unittest.TestCase):
    def test_jump_to_explicit_read_or_write(self):
        code = {0: instruction('s_getpc_b64', 's[6:7]'), 4: instruction('s_add_co_i32', 's8, 0x8, 4'),
                8: instruction('s_setpc_b64', 's[6:7]'), 12: instruction('s_mov_b32', 's11, 0'),
                16: instruction('s_cmp_eq_u32', 's37, s11'), 20: instruction('s_endpgm')}
        targets, returns, unknown = continuations.entries(code)
        self.assertEqual((targets, returns, unknown), ({0: 16}, [], []))
        self.assertEqual(continuations.first(code, [0, 12]), [(12, 's_mov_b32', True)])
        self.assertEqual(continuations.first(code, {0, *targets.values()}), [(16, 's_cmp_eq_u32', False)])
        for operand in ('s8, 0x60, 4', 's8, s8, 4'):
            code[4] = instruction('s_add_co_i32', operand)
            self.assertEqual(continuations.entries(code)[2], [(0, 's_getpc_b64')])
        code[4] = instruction('s_getpc_b64', 's[2:3]')
        code[8] = instruction('s_add_co_i32', 's8, 4, 4')
        self.assertEqual(continuations.entries(code), ({4: 16}, [], [(0, 's_getpc_b64')]))

    def test_return_live_even_if_caller_overwrote(self):
        code = {0: instruction('s_mov_b64', 's[10:11], s[2:3]'), 4: instruction('s_swappc_b64', 's[4:5], s[2:3]'),
                8: instruction('s_mov_b64', 's[10:11], s[10:11]'), 12: instruction('s_endpgm')}
        _, returns, _ = continuations.entries(code)
        self.assertEqual(returns, [8])
        self.assertEqual(continuations.first(code, [0, *returns]), [(0, 's_mov_b64', True), (8, 's_mov_b64', False)])

    def test_diamond_loop_and_missing_control(self):
        code = {0: instruction('s_cbranch_scc1', displacement=1), 4: instruction('s_branch', displacement=-2),
                8: instruction('s_cbranch_scc0', displacement=1), 12: instruction('v_cmp_u_f32_e64', 's11, v0, v1'),
                16: instruction('v_cndmask_b32_e64', 'v2, v3, v2, s11'), 20: instruction('s_rfe_b64', 's[2:3]')}
        self.assertEqual(continuations.first(code, [0]), [(12, 'v_cmp_u_f32_e64', True),
                                                         (16, 'v_cndmask_b32_e64', False)])
        self.assertEqual(continuations.entries(code)[2], [(20, 's_rfe_b64')])
        with self.assertRaisesRegex(ValueError, 'outside'):
            continuations.first(code, [100])
