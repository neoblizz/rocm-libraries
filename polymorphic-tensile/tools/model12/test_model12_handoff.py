"""Usage: tools/model12/cpu.sh test -k model12_handoff (invented Double shapes, no outcome files)."""

import pytest

from model12 import handoff
from sk11 import price


def pair(height=16, width=96, depth=128, layout='NN', hints=(4, 0)):
    size = dict(nonTemporalA=hints[0], nonTemporalB=hints[1], hasTemporalHint=False)
    row = dict(recipe=dict(size=size), shape=[height, width, 1, depth], tile=[32, 32, 16], layout=layout)
    if price.rejects_hint(row):
        endpoints = {arm: dict(cycles=None, stock_cycles=None, sentinel='DBL_MAX', abstain=price.HINT_REFUSAL)
                     for arm in 'ST'}
        return row, dict(endpoints=endpoints, hints=list(hints), F0=None, abstain=price.HINT_REFUSAL)
    endpoints = {arm: dict(cycles=cost, stock_cycles=cost) for arm, cost in [('S', 200), ('T', 150)]}
    return row, dict(endpoints=endpoints, hints=list(hints), F0=dict(delta_pct=-25.))


@pytest.mark.parametrize('kwargs, expected', [
    ({}, 'finite_hinted'), (dict(width=95), 'stock_refusal'), (dict(depth=127), 'stock_refusal'),
    (dict(layout='NT'), 'stock_refusal'), (dict(height=65, width=390), 'stock_refusal'),
    (dict(height=96, width=16, layout='TN', hints=(0, 4)), 'finite_hinted'),
    (dict(height=96, width=16, layout='NN'), 'stock_refusal'),
    (dict(depth=127, hints=(0, 0)), 'zero_hint'),
])
def test_double_hint_domain(kwargs, expected):
    assert handoff.classify(*pair(**kwargs))[0] == expected


def test_abstention_is_paired_and_never_a_delta():
    row, bill = pair(layout='NT')
    with pytest.raises(ValueError):
        handoff.classify(row, dict(bill, F0=dict(delta_pct=0.)))
    bill['endpoints']['S']['cycles'] = 200.
    with pytest.raises(ValueError):
        handoff.classify(row, bill)


def test_cannot_erase_hint_or_reprice_a_finite_pair():
    row, bill = pair()
    with pytest.raises(ValueError):
        handoff.classify(row, dict(bill, hints=[0, 0]))
    with pytest.raises(ValueError):
        handoff.classify(row, dict(bill, F0=dict(delta_pct=0.)))
