"""Usage: PYTHONPATH=tools python3 -B -m pytest -q tools/ga3_10/test_forecast.py."""

import pytest

from ga3_10 import conditional, forecast, roster
from graph_origami.evidence import parse


def test_s7_does_not_switch_primaries_after_the_exposed_replay():
    for group, target, candidate, seed in [('E', 'F2+GA3', 'F2+GA3', 10030), ('F', 'F2', 'F2+M', 10031)]:
        first = forecast.primary(group)
        second = forecast.primary(group, True)
        assert (first['method'], first['comparator']) == (target, 'F0')
        assert (second['method'], second['comparator']) == (candidate, 'F2')
        assert first['inference'] == second['inference'] == dict(seed=seed, draws=10000)
        assert forecast.methods(group) == ['stock', 'ext', 'F0', 'Fp', 'F1', 'F2', candidate, 'zero']
    cells = forecast.expectation()['P20']
    assert len(cells) == 4 and all(item['F2+GA3'] > item['F0'] for item in cells.values())


def test_service_is_never_extrapolated_or_inferred_from_a_name():
    helpers = {'f32': {'2': dict(symbol='matched', levels=[dict(elements=1024), dict(elements=2048)])}}

    def reason(count, groups, symbol='matched', batch=1):
        row = dict(ga=2, out='f32', cell=dict(M=count, N=1, batch=batch))
        helper = dict(width=256, groups=groups, symbol=symbol, raw=[0] * 24 + [batch, 2])
        return roster.fallback(row, dict(gsu=2, launches=[{}, helper]), helpers)

    assert reason(1024, 1) is None and reason(2048, 2) is None
    assert reason(1023, 1) == reason(2049, 3) == 'outside_profile'
    assert reason(1024, 4, 'unmatched') == 'different_helper'
    assert reason(1024, 2, batch=2) == 'batch'
    with pytest.raises(ValueError, match='geometry'):
        reason(2048, 1)


def test_two_bit_orders_must_match_the_incumbent_and_packet():
    row = dict(tiles=4)
    for flags in (0, 0xc000):
        recipe = dict(size=dict(globalSplitUCoalesced=bool(flags), globalSplitUWorkGroupMappingRoundRobin=bool(flags)))
        main = dict(raw=[1, flags | 2], groups=8)
        item = dict(launches=[main], control=flags | 2, gsu=2, mask=3, mode=1, effective=0, wgm=0)
        forecast.protected(row, recipe, item, 8)
        with pytest.raises(ValueError, match='protected'):
            forecast.protected(row, recipe, dict(item, control=2 | (flags ^ 0xc000)), 8)


def test_admission_keeps_unsupported_rows_and_identifies_all_inline_schedules():
    panels = parse(roster.PROOF.read_bytes())['panels']
    assert len(panels['E']['mbsk']) == 506 and set(panels['E']['mbsk'].values()) == {0}
    assert len(panels['F']['native_fallback']) == 50
    for group, (count, _, _) in roster.COUNTS.items():
        assert sum(panels[group]['cells'].values()) == count


def test_only_the_exact_dispatched_batch_can_use_conditional_accounting():
    frame = parse(roster.blob('graph/eval10/f-plan.json'))
    eligible = [row for row in frame['rows'] if conditional.eligible(row, frame['kernels'][row['uid']]['recipe'])]
    row, = eligible
    recipe = frame['kernels'][row['uid']]['recipe']
    assert row['id'] == conditional.CASE and conditional.REFUSAL == {'S': 'DBL_MAX', 'T': 'DBL_MAX'}
    assert not conditional.eligible(dict(row, id='different'), recipe)
    assert not conditional.eligible(row, dict(recipe, size=dict(recipe['size'], nonTemporalB=0)))
    for stock in (dict(cycles=1.), dict(cycles=None, refusal='invalid_latency')):
        with pytest.raises(ValueError, match='unregistered'):
            conditional.refusal(row, recipe, None, None, stock)
