"""Usage: PYTHONPATH=tools python3 -B -m pytest -q tools/eval11/test_calibration.py"""

import pytest

from eval11 import calibration as profile


def example():
    digest = profile.sha(b'ledger')
    return dict(schema='cover11/fp8-array-rates/1', fills=[76, 152, 228, 304], pressure_knots=[0, .5, 1, 4],
                gpus=['6', '7'], arch='gfx942', power_cap_w=750, sku='M3000100', units='GHz in fills order',
                receipt_sha256=digest, receipt=dict(sha256=digest, post={'6': 0, '7': 0}, seconds=85),
                profiles=[dict(pressure=knot, ghz=[1.6] * 4) for knot in profile.PRESSURE],
                coverage=[dict(pressure=knot, steps=steps, attempted_per_fill=15, valid_per_fill=[7, 15, 7, 14])
                          for knot, steps in zip(profile.PRESSURE, (0, 8, 4, 1))])


def test_no_other_calibration_or_receipt():
    profile.verify_fields(example(), b'ledger')
    for change in (dict(schema='cover11/coverage/1'), dict(fills=[76]), dict(pressure_knots=[0, .5, 1]),
                   dict(receipt_sha256='forged'), dict(coverage=[]), dict(profiles=[]), dict(power_cap_w=700)):
        with pytest.raises(ValueError):
            profile.verify_fields(dict(example(), **change), b'ledger')
    with pytest.raises(ValueError):
        profile.verify_fields(example(), b'ledger ')


@pytest.mark.parametrize('rate', [0, -1., 2.2, True, float('inf'), float('nan')])
def test_each_rate_is_bounded(rate):
    data = example()
    data['profiles'][3]['ghz'][1] = rate
    with pytest.raises(ValueError):
        profile.verify_fields(data, b'ledger')


def test_insufficient_repeats_in_one_fill_invalidates_the_profile():
    data = example()
    data['coverage'][2]['valid_per_fill'][3] = 6
    with pytest.raises(ValueError):
        profile.verify_fields(data, b'ledger')


def test_no_user_chosen_fallback_after_publication(monkeypatch, tmp_path):
    monkeypatch.setattr(profile, 'OBSERVATION', tmp_path / 'fp8-observed.json')
    monkeypatch.setattr(profile, 'live', lambda: {'revision': 'live'})
    monkeypatch.setattr(profile, 'publication', lambda tip: None)
    assert profile.decision()['primary'] == 'Fp-reuse'
    monkeypatch.setattr(profile, 'publication', lambda tip: 'first')
    with pytest.raises(FileNotFoundError):
        profile.decision()


def test_never_replace_an_observation(monkeypatch, tmp_path):
    monkeypatch.setattr(profile, 'OBSERVATION', tmp_path / 'fp8-observed.json')
    monkeypatch.setattr(profile, 'live', lambda: {'revision': 'first'})
    monkeypatch.setattr(profile, 'publication', lambda tip: 'published')
    monkeypatch.setattr(profile, 'validate', lambda pin: {'primary': 'Fp8'})
    assert profile.observe()['first_observed']['revision'] == 'first'
    with pytest.raises(ValueError, match='immutable'):
        profile.observe()
