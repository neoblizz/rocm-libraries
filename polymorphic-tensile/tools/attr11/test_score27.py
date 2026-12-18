"""Usage: tools/attr11/cpu.sh python3 -B -m pytest -q tools/attr11/test_score27.py."""

from math import log, sqrt

import pytest

from attr11 import diagnostics, physics, profile27, score27


def test_factor_uses_summed_busy_per_serialized_group():
    sample = [300000, 2400000, 4800000, 4700000, 600000, []]
    arm = dict(post=0, total=909900, tile=900000, grid=4)
    row = profile27.factor(arm, 250000, sample)
    assert row['tile_work'] == pytest.approx(log(1.5))
    assert row['normalized_service'] == pytest.approx(log(2 / 2.1))
    assert row['duty_grid'] == pytest.approx(0)
    assert row['profile'] == pytest.approx(log(1.2))
    assert row['log_level'] == pytest.approx(log(909900 / 525000))
    assert 'ghz_log' not in profile27.factor(arm, 250000, [*sample[:-1], ['range']])
    with pytest.raises(ValueError, match='unsupported'):
        profile27.factor(arm, 250000, [*sample[:-1], ['waves']])


def test_profile_keeps_s_helper_and_unprofiled_gap_distinct():
    arms = dict(S=dict(total=120, post=20), T=dict(total=400, post=0))
    charge = dict(work=log(.5), service=log(6), main=log(3), post=log(2 / 3), full=log(2))
    costs = profile27.relative(arms, charge, log(2.1), log(400 / 120))
    assert costs['main_gap'] == pytest.approx(log(3 / 4))
    assert costs['post_gap'] == pytest.approx(log((2 / 3) / (100 / 120)))
    assert costs['profile_gap'] == pytest.approx(log(1.05))
    with pytest.raises(ValueError, match='post endpoint'):
        profile27.relative(dict(S=arms['T'], T=arms['S']), charge, log(2.1), log(400 / 120))
    with pytest.raises(ValueError, match='identity'):
        profile27.relative(arms, charge, log(2), log(4))


def test_t_only_clock_not_paired_or_conditioned_on_helper():
    arms = dict(S=dict(total=120, post=20, grid=8, waves=8, post_grid=1),
                T=dict(total=400, tile=300, post=0, grid=4, waves=4, post_grid=0))
    entry = dict(arms=arms, kind='parallel', observed=log(2), predicted=log(400 / 120),
                 S=dict(first_ns=150000), T=dict(first_ns=300000))
    valid = [300000, 2400000, 4800000, 4700000, 600000, []]
    short = [100000, 1600000, 1600000, 1550000, 200000, ['duration']]
    visits = [dict(S=short, T=valid, Sp=short) for _ in range(6)]
    for visit in visits[:3]:
        visit['Sp'] = [*short[:-2], None, ['waves']]
    sample = dict(grids=dict(S=[[8, 64], [1, 256]], T=[[4, 64]]), visits=visits, **physics.clock_terms(visits))
    profile27.inspect(entry, sample)
    assert entry['support']['T'] == entry['support']['busy_T'] == 6
    assert entry['support']['valid'] == 3 and entry['support']['paired'] == 0
    assert entry['T']['ghz'] == 2 and 'T_clock' in entry and 'T_busy' in entry
    assert not {'gaps', 'pair', 'split'}.intersection(entry)
    with pytest.raises(ValueError, match='stage order'):
        profile27.inspect(entry, dict(sample, valid=4))


def test_intervals_resample_rows_not_separate_terms(monkeypatch):
    monkeypatch.setattr(diagnostics, 'DRAWS', 250)
    rows = [dict(case=str(index), gaps=dict(main=sqrt(index), post=sqrt(index) + 1, difference=-1),
                 ea_total=index // 2, ea_main_read=-index, residual={'F0': index // 2}) for index in range(10)]
    interval = score27.terms(rows, 'gaps', ['difference'])['terms']['difference']['mean_interval']
    assert interval == dict(draws=250, interval95=[-1., -1.])
    ranks = score27.rank_test([*rows, dict(case='missing')])
    assert ranks['n'] == 10 and ranks['total']['estimate'] == 1 and ranks['main_read']['estimate'] < 0
    assert ranks['total_minus_main']['interval95'][0] > 1
    constant = score27.rank_test([dict(row, ea_total=3) for row in rows])
    assert constant['total']['estimate'] is None and constant['total']['undefined'] == 250
