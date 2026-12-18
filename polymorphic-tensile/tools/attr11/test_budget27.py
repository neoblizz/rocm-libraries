"""Usage: tools/attr11/cpu.sh python3 -B -m pytest -q tools/attr11/test_budget27.py."""

from datetime import datetime, timedelta, timezone

import pytest

from attr11 import accounting, budget34
from attr11.budget27 import spent


def clock(seconds):
    return datetime(2026, 12, 18, tzinfo=timezone.utc) + timedelta(seconds=seconds)


def span(start, end):
    return clock(start).isoformat(), clock(end).isoformat()


def test_tree_reserve_is_independent_complete_and_ordered():
    clock_mode, read_mode, write_mode = budget34.MODES
    prior = [(clock(0).isoformat(), clock_mode), (clock(170).isoformat(), read_mode)]
    assert budget34.reserve(clock_mode, [], [], clock(0)) == 0
    assert budget34.reserve(write_mode, prior, [span(0, 170), span(170, 300)], clock(300)) == 300
    with pytest.raises(ValueError, match='reserve'):
        budget34.reserve(write_mode, prior, [span(0, 170), span(170, 301)], clock(302))
    for wrong in [clock_mode, write_mode]:
        with pytest.raises(ValueError, match='out-of-order'):
            budget34.reserve(wrong, prior[:1], [span(0, 42)], clock(43))
    with pytest.raises(ValueError, match='cutoff'):
        budget34.reserve(clock_mode, [], [], budget34.CUTOFF)
    for mode in ['L15P-C-0000-0168', 'L15T-C-0000-0008', 'L15T-R-0001-0088']:
        with pytest.raises(ValueError, match='not a complete'):
            budget34.subset({}, mode)


@pytest.mark.parametrize('invalid', [[(0, 210), (212, 211)], [(0, 301), (307, 305)], [(2, 2)],
                                     [(0, 300)], [(15, 100), (2, 16)]])
def test_bad_prior_cannot_be_offset(invalid):
    for before in (None, clock(400)):
        with pytest.raises(ValueError):
            spent([span(*pair) for pair in invalid], before)


def test_reserve_and_final_read():
    prior = [span(170, 300), span(0, 170)]
    assert spent(prior, clock(300)) == 300
    with pytest.raises(ValueError, match='overlap'):
        spent(prior, clock(299))
    with pytest.raises(ValueError, match='reserve'):
        spent([*prior, span(300, 300.000001)], clock(400))
    final = [*prior, span(310, 510), span(550, 650)]
    assert spent(final) == 600
    with pytest.raises(ValueError, match='cumulative'):
        spent([*final, span(650, 650.000001)])


def test_replay_checks_every_actual_dispatch_and_unreleased_time():
    def receipt(kind, start, end):
        begin, finish = span(start, end)
        return dict(run=f'L15P-{kind}-0000-0168-1', metadata=dict(start=dict(started=begin, gpus=list(range(8))),
                    end=dict(ended=finish), elapsed_s=clock(end).timestamp() - clock(start).timestamp()))

    runs = [receipt('C', 2, 102.123), receipt('R', 103, 302.877)]
    report = accounting.window(runs, [])
    assert report['budget_seconds_used'] == 300 and report['intervals'][1]['prior_s'] == 100.123
    attempt = dict(run='refused', released=False, start=dict(started=clock(0).isoformat()),
                   end=dict(ended=clock(1).isoformat()))
    with pytest.raises(ValueError, match='reserve'):
        accounting.window([*runs, receipt('W', 310, 320)], [attempt])
    with pytest.raises(ValueError, match='overlap'):
        accounting.window([*runs, receipt('W', 302, 311)], [])
    with pytest.raises(ValueError, match='order'):
        accounting.window(list(reversed(runs)), [])


def test_optional_tree_requires_complete_parallel_and_budget_reason():
    runs = [dict(run=f'L15P-{kind}-0000-0168-1', metadata=dict(elapsed_s=value))
            for kind, value in zip('CRW', (84.745, 85.57, 10), strict=True)]
    assert accounting.tree_reserve(runs, [])['projected_prior_to_last_s'] == pytest.approx(345.097619)
    with pytest.raises(ValueError, match='incomplete'):
        accounting.tree_reserve(runs[:2], [])
    runs[1]['metadata']['elapsed_s'] = 20
    with pytest.raises(ValueError, match='shortfall'):
        accounting.tree_reserve(runs, [])
