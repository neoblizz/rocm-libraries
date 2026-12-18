"""Usage: PYTHONPATH=tools python3 -m pytest -q tools/attr11/test_atlas.py."""

import pytest

from attr11 import diagnostics, released, traffic


def test_scorecard_denominators():
    rows = [dict(predicted={'F0': -1, 'Fp': model}, residual={'F0': observed + 1, 'Fp': observed - model},
                 observed=observed, category=sign, resolved=sign != 'unresolved')
            for observed, model, sign in [(-2, -2, 'win'), (2, 1, 'loss'), (-1, -1, 'unresolved'), (2, 0, 'loss')]]
    result = diagnostics.prices(rows)
    assert result['wins'] == 1 and result['resolved'] == 3 and result['always_slower'] == 2
    assert result['methods']['Fp']['hits'] == 2
    assert result['methods']['Fp']['gains'] == dict(calls=2, wins=1, losses=0, unresolved=1, precision=.5)
    assert result['methods']['Fp']['delta_error'] == -1.5


def test_ties_missing_support_and_resampled_ranks(monkeypatch):
    monkeypatch.setattr(diagnostics, 'DRAWS', 250)
    rows = [dict(case=str(key), first=key // 2, second=-(key // 2), constant=0) for key in range(10)]
    result = diagnostics.bootstrap_rho(rows, 'first', ['second', 'constant'])
    assert result['second']['interval95'] == pytest.approx([-1., -1.])
    assert result['constant'] == dict(draws=0, interval95=None)
    assert diagnostics.agreement([], [])['rho'] is None
    assert diagnostics.agreement([1, 1], [3, 0])['rho'] is None
    assert diagnostics.agreement([1, 1, 2], [1, 2, 2])['rho'] == pytest.approx(.5)
    with pytest.raises(ValueError, match='sort unique'):
        diagnostics.bootstrap_rho(rows[::-1], 'first', ['second'])


def test_separate_pass_denominators_and_pressure():
    row = dict(case='one', panel='L4', padded=1024, input_S=0, input_T=1, input_change=1, active=True,
               residual={'F0': .01})
    counts = {'S': [0] * 8, 'Tp': [1] * 8, 'T': [2] * 8}
    sample = dict(invalid=[], change=[1, 1, 0, 0, 2, 1], counts=counts, sizes={'S': 1, 'T': 4, 'Tp': 5})
    traffic.read(row, sample)
    traffic.write(row, dict(invalid=['waves']))
    result = traffic.summary([row])
    assert result['pressure']['S']['at_zero']['median'] == .5
    assert result['change']['read_gap']['median'] == .5
    assert result['change']['full_change']['n'] == 0
    assert result['requests']['ea_total']['median'] == 1e6 / 1024
    traffic.write(row, sample)
    assert row['full_change'] == 8 and 'hit_change' not in row
    assert traffic.summary([row])['change']['full_change']['n'] == 1
    uncalibrated = dict(panel='L4', padded=1024)
    traffic.read(uncalibrated, dict(sample, sizes=None))
    assert 'read_change' not in uncalibrated and 'ea_total' in uncalibrated


def test_out_of_scope_or_duplicate():
    with pytest.raises(ValueError, match='outside'):
        released.prices('unknown')
    with pytest.raises(ValueError, match='duplicate'):
        released.keyed(b'{"case":"a"}\n' * 2, 2)
