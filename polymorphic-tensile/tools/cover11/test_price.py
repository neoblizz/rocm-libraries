"""Usage: tools/cover11/cpu.sh python3 -m pytest -q tools/cover11/test_price.py."""

import pytest

from cover11 import price


def test_refill_after_native_fallback_not_on_adopted_arm():
    row = dict(ga=2, tiles=304)
    item = dict(gsu=2, launches=[dict(groups=608)])
    ladder = dict(F0=3700, Fp=3700, F2=3700)
    values, term = price.costs(row, item, ladder, dict(pressure=None), 1, 1.)
    assert values[:3] == [3700] * 3 and values[3] > values[2] and term['extra'] == 1
    for pressure, replacement in [(0., {}), (None, dict(Fp=3701)), (None, dict(F2=3699))]:
        with pytest.raises(ValueError):
            price.costs(row, item, ladder | replacement, dict(pressure=pressure), 1, 1.)


def test_fallback_requires_helper_identity_not_just_output_type():
    profiles = {'f16': {'2': dict(symbol='profiled')}}
    arms = {'S': dict(gsu=2, launches=[{}, dict(symbol='unseen')]), 'T': dict(gsu=1, launches=[{}])}
    assert price.fallback(dict(ga=2, out='f16'), arms, profiles) == 'different_helper'
    assert price.fallback(dict(ga=2, out='bf8'), arms, profiles) == 'unprofiled_output'
    arms['S']['launches'][1]['symbol'] = 'profiled'
    with pytest.raises(ValueError, match='review fallback'):
        price.fallback(dict(ga=2, out='f16'), arms, profiles)


def test_cannot_omit_operand_b_or_destination_width():
    recipe = dict(size=dict(matrixInstruction=[16, 16, 32, 1]))
    row = dict(cell=dict(dtype='bf8', dtypeB='fp8'), out='f16', ga=3)
    cell = dict(arch='gfx942', batch=1, bpe_d=2, ws_bpe=4, GA=3, GSU=2, **row['cell'])
    price.check_cell(row, recipe, dict(gsu=2), cell)
    for change in (dict(dtypeB='bf8'), dict(bpe_d=1), dict(ws_bpe=2), dict(GA=2)):
        with pytest.raises(ValueError, match='closure'):
            price.check_cell(row, recipe, dict(gsu=2), cell | change)


def test_pressure_transfer_only_changes_the_dtype_gate():
    cell = dict(dtype='fp8', dtypeB='bf8', batch=1, MT0=64, MT1=128, K=129, DU=128)
    row = dict(cell=cell, tiles=11)
    assert price.reduction.pressure(row, 10000) is None
    equivalent = dict(row, cell=dict(cell, dtype='bf16', dtypeB='bf16'))
    assert price.pressure(row, 10000) == price.reduction.pressure(equivalent, 10000)
    assert price.pressure(row, 2 * 11 * 64 * 128 * 256 // 512) == 1.
    with pytest.raises(ValueError, match='FNUZ'):
        price.pressure(equivalent, 10000)
