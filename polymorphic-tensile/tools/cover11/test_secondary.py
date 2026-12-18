"""Usage: tools/cover11/cpu.sh python3 -m pytest -q tools/cover11/test_secondary.py."""

import pytest

from cover11 import secondary


def test_no_new_pricing_arm_or_integer_width_substitution():
    assert secondary.METHODS == ['F0', 'Fp', 'F2', 'F2+GA3', 'zero']
    row = dict(release='Int8', out='i32', ga=2, scale_ab='', scale_cd=False, cell=dict(dtype='i8', dtypeB='i8'))
    cell = dict(arch='gfx942', GA=2, GSU=2, batch=1, bpe_d=4, ws_bpe=4, **row['cell'])
    recipe = dict(size=dict(matrixInstruction=[16, 16, 32, 1]))
    secondary.check_cell(row, recipe, dict(gsu=2), cell)
    for change in (dict(bpe_d=1), dict(ws_bpe=2), dict(dtypeB='fp8'), dict(batch=2), dict(GA=3)):
        with pytest.raises(ValueError, match='integer closure'):
            secondary.check_cell(row, recipe, dict(gsu=2), cell | change)
    with pytest.raises(ValueError, match='outer-scale'):
        secondary.check_cell(dict(row, release='VectorH'), recipe, dict(gsu=2), cell)
