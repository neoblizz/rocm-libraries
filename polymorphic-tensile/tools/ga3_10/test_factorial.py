"""Usage: PYTHONPATH=tools python3 -B -m pytest -q tools/ga3_10."""

import pytest

from ga3_10.factorial import deltas, factorial, replay, resolve


def test_pressure_keeps_native_post_even_if_the_floor_moves():
    fill = dict(original=100, total=150, old=25, new=60, store_floor=15)
    mixed = dict(original=125, total=170, old=25, new=60, store_floor=10)
    cells = factorial([75, 80, 100, 150, 170], dict(pressure=1, f1=fill, f2=mixed))
    assert cells == dict(F0=100, Fp=125, F1=150, F2=170)
    one = dict(original=50, total=50)
    pressure = dict(original=80, total=80)
    anchor = factorial([30, 45, 50, 50, 80], dict(pressure=.25, f1=one, f2=pressure))
    assert deltas(anchor, cells)['Fp'] == 56.25
    assert deltas(cells, anchor)['Fp'] == -36


def test_no_pressure_fallback_and_guards():
    term = dict(original=100, total=150, old=25, new=60, store_floor=15)
    values = [70, 80, 100, 150, 150]
    bill = dict(pressure=None, f1=term, f2=term)
    assert factorial(values, bill) == dict(F0=100, Fp=100, F1=150, F2=150)
    with pytest.raises(ValueError, match='clock-only'):
        factorial(values, dict(bill, f2=dict(term, original=105, store_floor=10)))
    with pytest.raises(ValueError, match='unaccounted'):
        factorial(values, dict(bill, f2=dict(term, new=61)))
    with pytest.raises(ValueError, match='ladder'):
        factorial([70, 80, 101, 150, 150], bill)


def test_inline_credit_tracks_the_live_epilogue_not_a_fixed_native_post():
    fill = dict(original=100, total=93, old=20, new=13, store_floor=0, epilogue=25,
                sync=5, reads=6, adds=1, final_store=2)
    mixed = dict(fill, original=126, total=121, old=18, epilogue=22)
    values = [70, 80, 100, 93, 121]
    bill = dict(pressure=1., f1=fill, f2=mixed)
    assert factorial(values, bill, inline=True) == dict(F0=100, Fp=126, F1=93, F2=121)
    with pytest.raises(ValueError, match='clock-only'):
        factorial(values, bill)
    with pytest.raises(ValueError, match='clock-only'):
        factorial(values, dict(bill, f2=dict(mixed, adds=3)), inline=True)
    with pytest.raises(ValueError, match='invalid inline credit'):
        factorial(values, dict(bill, f2=dict(mixed, epilogue=16)), inline=True)


def test_repeat_needed_below_three_and_never_pooled():
    row = dict(observed=-2, floor=.5)
    assert not resolve(row, None, 0.)
    assert not resolve(row, dict(observed=2, floor=.5), 0.)
    assert not resolve(row, dict(observed=-2, floor=3), 0.)
    assert not resolve(row, row, .03)
    assert resolve(row, row, .01)
    assert resolve(dict(row, observed=3), None, .01)


def test_every_exposed_ga2_strict_pair_including_aliases():
    results = replay(False)
    assert results['C']['n'] == 256 and results['D']['n'] == 186
    for group in ('C', 'D'):
        assert results[group]['n'] == results[group + '_add']['n'] + results[group + '_remove']['n']
        assert all(not method['enable'] for method in results[group]['methods'].values())
