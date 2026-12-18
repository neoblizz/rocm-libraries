"""Usage: PYTHONPATH=tools python3 -B -m pytest -q tools/ga3_10/test_score.py."""

import math

import pytest

from ga3_10 import confirm, released, score, support
from graph_origami.evidence import parse


def test_secondary_with_no_changed_price_is_not_a_test():
    rows = [dict(observed=value, delta_pct=dict(before=10, after=10)) for value in (0, 1, 3)]
    result = score.paired(rows, 10030, [('after', 'before')])['after minus before']
    assert result['interval95'] == [0, 0] and result['upper_below_zero'] is None
    assert score.paired([], 10030, [('after', 'before')]) == {}


def test_paired_draws_subtract_medians_not_individual_losses():
    rows = [dict(observed=0, delta_pct=dict(before=left, after=right))
            for left, right in [(0., 15.), (10., 20.), (80., 0.)]]
    result = score.paired(rows, 10030, [('after', 'before')])['after minus before']
    assert result['difference'] == pytest.approx(math.log(1.15 / 1.1))
    assert result['improved'] == 1 and result['worse'] == 2
    assert result['interval95'][0] < 0 < result['interval95'][1]


def test_leave_one_out_repeat_confirmation_and_missing_replica():
    first = {case: dict(observed=-2, floor=.2) for case in range(4)}
    repeat = {case: dict(observed=value, floor=.2) for case, value in enumerate((-2., -2., 1.))}
    floors = released.noise(first, repeat)
    assert floors[2]['between_pp'] == 0 and floors[0]['between_pp'] > 0
    assert [term['resolved'] for term in floors.values()] == [True, True, False, False]
    with pytest.raises(ValueError, match='replicas'):
        released.noise(first, {0: repeat[0]})


def test_only_exact_cell_can_pass_and_unresolved_calls_miss():
    rows = [dict(case=index, observed=-5, delta_pct=dict(test=-2 if index == 0 else -5), natural=1,
                 between_pp=1, resolved=index < 16) for index in range(20)]
    assert not score.performance(rows, 'test')['qualified']
    assert not score.performance(rows[:-1], 'test', exact=True)['qualified']
    result = score.performance(rows, 'test', exact=True)
    assert result['gains']['precision'] == .8 and result['qualified'] == list(range(1, 20))
    assert result['gains']['unresolved'] == 4 and result['above_two_floors']['calls'] == 19


def test_structural_zero_for_all_removals_and_hash_replica_counts():
    evidence = parse(support.SUPPORT.read_bytes())
    for group, count, repeats in [('E', 103, 52), ('F', 84, 15)]:
        frame, _, _ = support.frozen(group)
        assert len(released.replicas(group, frame['rows'])) == repeats
        cells = support.screen(group)
        assert cells == evidence['panels'][group]
        assert sum(item['affected'] for item in cells.values()) == count
        assert all(not item['affected'] for key, item in cells.items() if not key.endswith('/g1'))
        assert not any(item['s94_enough_calls'] for item in cells.values())


def test_confirmation_keeps_forced_cells_separate_and_preserves_order():
    frame, held, bills = released.confirmation()
    assert len(confirm.replicas(frame['rows'])) == 77
    records = []
    for row in frame['rows']:
        case = row['id']
        price = held['rows'][case]
        term = support.activation(row, frame['kernels'][row['uid']]['recipe'], price, bills[case])
        delta = dict(zip(confirm.METHODS, price['delta_pct']['gsu_strict']['edit'], strict=True))
        released.composition(price, bills[case], delta, term['extra'] > 0)
        records.append(dict(row, cell=confirm.category(row), extra=term['extra']))
    primary, movers = score.populations(records)
    assert [item['id'] for item in primary] == [row['id'] for row in frame['rows'] if row['stratum'] == 'primary']
    assert [len(movers[key]) for key in ('primary', 'forced4', 'forced8')] == [113, 128, 128]
    assert all(item['natural'] == 1 and item['parts'] == 2 for item in movers['primary'])
    with pytest.raises(ValueError, match='intervention'):
        score.populations([dict(movers['forced4'][0], cell='GA3/g1'), *records])
    with pytest.raises(ValueError, match='population'):
        score.populations(primary)


def test_confirmation_rejects_composition_drift_even_with_identical_support():
    price = dict(cycles={arm: [1., 1., 1., 12., 1., 10., 13., 15.] for arm in 'ST'})
    arms = {arm: dict(f2=dict(original=12., total=10.), refill=dict(cycles=3.)) for arm in 'ST'}
    delta = {'Fp+M': 0., 'Fp': 0.}
    released.composition(price, arms, delta, False)
    with pytest.raises(ValueError, match='mover'):
        released.composition(price, arms, delta, True)
    price['cycles']['S'][-1] = 14.
    with pytest.raises(ValueError, match='same additive'):
        released.composition(price, arms, delta, False)
