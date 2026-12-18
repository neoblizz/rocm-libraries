"""Usage: tools/gfx1201_10/cpu.sh -m unittest cpu11.test_instrument."""

from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from cpu11.instrument import MERGE, WORK, assembler, branch, liveness, registers, replace


def instruction(opcode, operands='', displacement=0):
    return opcode, operands, displacement.to_bytes(2, 'little', signed=True) + b'\xa2\xbf'


class PathsTest(unittest.TestCase):
    def test_live_saves_follow_both_edges_and_loops(self):
        code = {0: instruction('v_mov_b32_e32', 'v6, v0'), 4: instruction('s_and_b32', 's16, s46, 0x8000'),
                8: instruction('s_cbranch_scc1', displacement=-2), 12: instruction('s_mov_b32', 's22, 0'),
                16: instruction('s_mov_b32', 's23, s22'), 20: instruction('s_endpgm')}
        self.assertEqual(liveness(code, 0), [4, 12, 16])
        for offset, corrupt in ((4, instruction('s_cselect_b32', 's5, s3, 1')),
                                (8, instruction('s_cbranch_scc1', displacement=1)),
                                (12, instruction('s_mov_b32', 's22, s23')),
                                (12, instruction('buffer_load_b32', 'v1, v2, s[20:23], null offen')),
                                (12, instruction('s_setpc_b64', 's[20:21]'))):
            with self.subTest(corrupt=corrupt), self.assertRaises(ValueError):
                liveness({**code, offset: corrupt}, 0)

    def test_range_and_scalar_not_vector(self):
        self.assertEqual(registers('s2, v22, s[20:23], s222'), {2, 20, 21, 22, 23, 222})

    def test_assembled_branch_targets_and_size(self):
        prologue, nop, selectors = assembler()
        self.assertEqual(branch(24, prologue[24:28]), WORK)
        self.assertEqual(branch(32, prologue[32:36]), MERGE)
        self.assertEqual(len(nop), 4)
        self.assertEqual(MERGE + len(selectors), 728)
        with self.assertRaises(ValueError):
            replace(bytes(728), 0)
