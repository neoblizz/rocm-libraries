"""Usage: PYTHONPATH=tools python3 -B -m pytest -q tools/ga3_10/test_confirm.py."""

from copy import deepcopy

import pytest

from ga3_10 import confirm, frontier
from graph_origami.evidence import parse
from perfwave9.forecast import delta


@pytest.mark.parametrize('natural,after,tiles', [(1, 2, 190), (4, 1, 60), (1, 4, 240), (1, 8, 310)])
def test_append_only_uses_the_identical_endpoint_increment(natural, after, tiles):
    constant = parse(frontier.PROFILE.read_bytes())['refill_us']
    arms, cycles = {}, {}
    for arm, parts in [('S', natural), ('T', after)]:
        bill = dict(original=20000 / parts, total=15000 / parts)
        term = frontier.price(bill['total'], tiles, 1, tiles * parts, parts, constant)
        arms[arm] = dict(f2=bill, refill=term)
        cycles[arm] = [12000, 16000, 16000, bill['original'], 18000, bill['total'], term['total']]
    original = delta(cycles['S'], cycles['T'])
    price = dict(natural=natural, parts=after, tiles=tiles, cycles=cycles, delta_pct=dict(gsu_strict=dict(edit=original)))
    before = deepcopy(price)
    result = confirm.compose(price, arms, constant)
    assert price == before
    for arm, values in result['cycles'].items():
        assert values[:-1] == cycles[arm]
        assert values[-1] == values[3] + arms[arm]['refill']['cycles']
    assert result['delta_pct']['gsu_strict']['edit'][:-2] == original[:-1]
    assert delta(*[result['cycles'][arm] for arm in 'ST']) == result['delta_pct']['gsu_strict']['edit']
    if natural == 1:
        with pytest.raises(ValueError, match='different refill'):
            confirm.compose(price, arms, constant + 1)


def test_confirmation_comparators_are_fixed():
    comparisons = [confirm.primary(), *confirm.secondaries()]
    assert [(test['method'], test['comparator']) for test in comparisons] == [
        ('Fp', 'F0'), ('F2+GA3', 'F2'), ('Fp+M', 'Fp')]
    assert all(test['inference'] == dict(seed=10032, draws=10000) for test in comparisons)
    assert confirm.METHODS == ['stock', 'ext', 'F0', 'Fp', 'F1', 'F2', 'F2+GA3', 'Fp+M', 'zero']
