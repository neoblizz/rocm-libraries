"""Usage: tools/cover11/cpu.sh python3 -m pytest -q tools/cover11/test_admit.py."""

from collections import defaultdict

import pytest

from cover11 import admit, census
from graph_origami.evidence import parse


@pytest.mark.parametrize('field', admit.IDENTITY)
def test_duplicate_and_historical_hits_are_distinct_refusals(field):
    rows = parse((census.OUT / 'x1a-plan.json').read_bytes())['rows']
    first = rows[0]
    other = next(row for row in rows if row['problem'] != first['problem'])
    blocked = defaultdict(set)
    assert not any(admit.disjoint([first, other], blocked)['hits'].values())
    with pytest.raises(ValueError, match='exposed ' + field):
        admit.disjoint([first, other | {field: first[field]}], blocked)
    blocked[field].add(admit.token(first, field))
    with pytest.raises(ValueError, match='exposed ' + field):
        admit.disjoint([first, other], blocked)


def test_repeat_set_is_predeclared_by_uid():
    rows = [dict(id=str(index), uid=str(index + 17), noise_cell='one' if index < 31 else 'two') for index in range(34)]
    repeats = admit.replicas(rows, 'L3')
    assert len(repeats) == 6 and repeats == admit.replicas(reversed(rows), 'L3')


def test_registration_fixes_primary_and_calibration_eligibility():
    control = dict(primary='Fp8', profile='graph/cover11/fp8-array-rates.json')
    fallback = dict(primary='Fp-reuse', profile=None)
    assert admit.primary('L3', None) == dict(seed=11003, draws=10000, GA3=['Fp', 'zero'])
    assert admit.primary('L4', control) == dict(seed=11004, draws=10000, GA3=['Fp8', 'F0'])
    assert admit.primary('L4', fallback)['GA3'] == ['Fp-reuse', 'F0']
    for group, case in [('L3', control), ('L4', None), ('L4', dict(control, profile=None)),
                        ('L4', dict(control, profile='graph/cover11/other.json')), ('L4', dict(control, primary='Fp'))]:
        with pytest.raises(ValueError):
            admit.primary(group, case)


@pytest.mark.parametrize('group,seed', [('L5', 11005), ('L6', 11006)])
def test_x2_primaries_have_separate_seeds_and_no_pressure(group, seed):
    assert admit.primary(group, None) == dict(seed=seed, draws=10000, GA3=['Fp', 'zero'])
    with pytest.raises(ValueError, match='no pressure calibration'):
        admit.primary(group, dict(primary='Fp8', profile='graph/cover11/fp8-array-rates.json'))


def test_gradient_does_not_rewrite_earlier_exposure_sets_or_transfer_an_fp8_profile():
    assert admit.proof_set('L3') == ('x1',)
    for group in ('L4', 'L5', 'L6'):
        assert set(admit.proof_set(group)) == {'x1', 'x2i', 'x2v'}
    assert set(admit.proof_set('L7')) == {'x1', 'x2v', 'x2i', 'x2g'}
    assert admit.primary('L7', None) == dict(seed=11017, draws=10000, GA2=['F2+GA3', 'Fp'])
    with pytest.raises(ValueError, match='no new pressure'):
        admit.primary('L7', dict(primary='Fp8'))


def test_gradient_needs_both_outputs_and_the_original_price_definition():
    contract = dict(secondary_definition=admit.SECONDARY, gradient_definition=admit.GRADIENT,
                    gradient_sha256='fbd2e368182bb2f7cb4d555f6fb6d1490b5f259326772fa17c69e6c120913c9f')
    frame = dict(extension='x2g', cover_revision=admit.GRAD_RELEASE, outputs=['D', 'dBias(B)'],
                 forecasts={'codex-cover11': 'all'}, prerequisite=contract, rows=[dict(ga=2, natural=1, parts=2)])
    admit.check_gradient(frame)
    for changed in [dict(outputs=['D']), dict(rows=[dict(ga=2, natural=2, parts=1)]),
                    dict(prerequisite=dict(contract, gradient_sha256='0' * 64))]:
        with pytest.raises(ValueError, match='D18 gradient contract'):
            admit.check_gradient(frame | changed)
