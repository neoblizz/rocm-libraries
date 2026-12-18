"""Usage: tools/model12/cpu.sh test test_pricing.py (or run the whole model12 suite)."""

from functools import lru_cache

import pytest

from graph_origami.evidence import ROOT, parse
from model12 import pricing


@lru_cache(maxsize=None)
def source(group):
    directory = ROOT / 'graph/eval11'
    frame = parse((directory / f'{group}-plan.json').read_bytes())
    kernels = parse((directory / f'{group}-kernels.json').read_bytes())
    return frame, kernels


def route(row, kernel, abi, cap=750, cus=304):
    return pricing.default(row, kernel, abi=abi, power_cap_w=cap, cus=cus)


@pytest.mark.parametrize('group,expected', [
    ('a', 0), ('l3', 0), ('l4', 0), ('l5', 0), ('l6', 0), ('l7', 384), ('l8', 1567), ('l9', 0),
    ('l11', 0), ('l13', 0), ('l14', 0)])
def test_phase11_regimes(group, expected):
    frame, kernels = source(group)
    adopted = 0
    for row in frame['rows']:
        method = route(row, kernels[row['uid']], frame.get('abi'))
        if row['ga'] == 2:
            assert method in (None, 'F2+GA3')
            adopted += int(method is not None)
        elif row['cell']['batch'] != 1:
            assert method is None
        else:
            assert method == ('Fp8' if row['cell']['dtype'] in ('fp8', 'bf8') else 'Fp')
    assert adopted == expected


@pytest.mark.parametrize('group', ['l7', 'l8'])
def test_ga2_negative_guards(group):
    frame, kernels = source(group)
    row = next(entry for entry in frame['rows'] if entry['ga'] == 2)
    kernel, abi = kernels[row['uid']], frame['abi']
    assert route(row, kernel, abi) == 'F2+GA3'
    assert route(row, kernel, 'abi3s') is None
    assert route(row, kernel, abi, cap=700) is None
    assert route(row, kernel, abi, cus=228) is None
    for change in (dict(natural=2, parts=1), dict(swizzle='A'), dict(scale_ab='Vector'), dict(gradient='A'),
                   dict(cell=dict(row['cell'], batch=2))):
        assert route(dict(row, **change), kernel, abi) is None
    for field in ('swizzleA', 'swizzleB'):
        assert route(row, dict(kernel, recipe=dict(kernel['recipe'], **{field: True})), abi) is None
    with pytest.raises(ValueError, match='incumbent'):
        route(dict(row, body='other'), kernel, abi)
