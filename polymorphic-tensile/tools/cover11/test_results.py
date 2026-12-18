"""Usage: tools/cover11/cpu.sh python3 -B -m pytest -q tools/cover11/test_results.py. Synthetic only."""

import pytest

from cover11 import results


def test_measurements_require_matching_case_identity_and_prices():
    identity = dict(uid='key', symbol='entry', body='digest', problem='shape', ga=3)
    item = dict(identity, delta_pct={'gsu_strict': dict(edit=[2., 0.])})
    frame = dict(rows=[dict(identity, id='one')])
    forecast = dict(rows=dict(one=item), methods=['Fp', 'zero'])
    label = dict(identity, case='one', observed=1.5)
    release = dict(rows=dict(one={'Fp': 2., 'zero': 0., 'PA': 3.}))
    groups, observations = results.bind(frame, forecast, [label], release)
    assert observations == {'one': 1.5}
    assert groups['GA3'][0]['predicted_pct'] == {'Fp': 2., 'zero': 0.}
    with pytest.raises(ValueError, match='identity'):
        results.bind(frame, forecast, [dict(label, body='changed')], release)
    with pytest.raises(ValueError, match='projection'):
        results.bind(frame, forecast, [label], dict(rows=dict(one={'Fp': 2.1, 'zero': 0.})))
    with pytest.raises(ValueError):
        results.bind(frame, forecast, [], release)
