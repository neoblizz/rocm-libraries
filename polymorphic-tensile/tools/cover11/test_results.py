"""Usage: tools/cover11/cpu.sh python3 -B -m pytest -q tools/cover11/test_results.py. Synthetic only."""

import pytest

from cover11 import results


def test_measurements_require_matching_case_identity_and_prices():
    identity = dict(uid='key', symbol='entry', body='digest', problem='shape', ga=3, natural=1, parts=2)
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
    with pytest.raises(ValueError, match='identity'):
        results.bind(frame, forecast, [dict(label, natural=2, parts=1)], release)
    with pytest.raises(ValueError, match='projection'):
        results.bind(frame, forecast, [label], dict(rows=dict(one={'Fp': 2.1, 'zero': 0.})))
    with pytest.raises(ValueError):
        results.bind(frame, forecast, [], release)


def test_direction_replay_uses_first_pass_and_exact_cell_qualification():
    methods = ['F0', 'Fp', 'F2+GA3', 'zero']
    rows = [dict(case=str(index), natural=1, predicted_pct=dict(zip(methods, [-3., -3., -5., 0.])),
                 observed=-5.1, floor_pp=1., between_pp=.2, resolved=index < 16) for index in range(20)]
    held = dict(cohort='L5', primary=dict(seed=11005), methods=methods)
    summary = results.score.describe(rows, methods, eligible=True)
    summary['comparisons'] = results.score.paired(rows, methods, 11005,
                                                 [('F2+GA3', key) for key in ('F0', 'Fp', 'zero')])
    replay = results.comparisons('GA2', rows, held, summary, direction=True)
    assert replay['n'] == 20 and replay['resolved'] == 16 and replay['methods']['F2+GA3']['s94']['passed']
    summary['comparisons']['F2+GA3 minus Fp']['difference'] = 5.
    with pytest.raises(ValueError, match='bootstrap drift'):
        results.comparisons('GA2', rows, held, summary, direction=True)


def test_d18_empty_cells_must_be_declared_untested():
    held = dict(cohort='L7', primary=dict(seed=11017))
    empty = dict(n=0, reason='untested: no supply')
    cells = {name: empty for name in ('GA2/g>1', 'GA3/g1', 'GA3/g>1')}
    for unexpected in [cells, cells | {'GA2/g1': {}, 'GA2/g>1': dict(n=1)},
                       cells | {'GA2/g1': {}, 'GA3/g1': dict(n=0, reason='dropped')}]:
        with pytest.raises(ValueError, match='empty gradient cell'):
            results.compare({'GA2': []}, held, dict(cells=unexpected))
