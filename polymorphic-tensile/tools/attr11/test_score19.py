"""Usage: tools/attr11/cpu.sh python3 -B -m pytest -q tools/attr11/test_score19.py."""

import pytest

from attr11 import diagnostics, record19, released, score19, suite19


def test_inline_steps_keep_one_request_mask_and_order():
    rows = [dict(case=str(index), observed=0., ea_total=index) for index in range(4)]
    historical = {row['case']: dict(F0=index, Fp=index, F2=-index, **{'F2+GA3': -index})
                  for index, row in enumerate(rows)}
    result = score19.inline_steps([*rows, dict(case='refused')], historical)
    assert result['n'] == 4 and result['cases_sha256'] == diagnostics.support(rows)
    steps = result['methods']
    assert steps['Fp']['rho_total_ea'] == -1 and steps['F2']['rho_total_ea'] == 1
    assert steps['F2']['rho_ea_shift'] == -1 and steps['F2']['changed'] == 3
    assert steps['F2+GA3']['changed'] == 0 and steps['F2+GA3']['rho_ea_shift'] is None


def test_record_rejects_substituted_pairs_and_misaligned_steps():
    dtype = 'f32/f32/f32'
    prices = {str(index): dict(ga=3, natural=1, dtype=dtype) for index in range(8)}
    reads = {case: dict(invalid=case == '7') for case in prices}
    group = dict(panel='L8', cell='GA3/add', dtype='all', bodies=8)
    pairs = dict(n=7, cases_sha256=diagnostics.support([dict(case=str(index)) for index in range(7)]))
    ranks = {'F0': -.5, 'Fp': -.5, 'F2+GA3': .3}
    row = dict(**group, traffic=dict(**pairs, requests=dict(ea_total=dict(rho=ranks))))
    step = dict(**group, **pairs, methods={name: dict(rho_total_ea=value) for name, value in ranks.items()})
    steps, rows = [step, dict(step, dtype=dtype)], [row, dict(row, dtype=dtype)]
    record19.check_steps(steps, rows, 'L8', prices, reads)
    with pytest.raises(ValueError, match='R support'):
        record19.check_pairs(dict(step, cases_sha256='other'), row)
    for indices in ([], [0], [0, 1, 1]):
        with pytest.raises(ValueError):
            record19.check_steps([steps[index] for index in indices], [rows[index] for index in indices],
                                 'L8', prices, reads)
    with pytest.raises(ValueError, match='misaligned'):
        record19.check_steps([step, step], [row, row], 'L8', prices, reads)
    swapped = {case: dict(invalid=case == '0') for case in prices}
    with pytest.raises(ValueError, match='wrong step cases'):
        record19.check_steps(steps, rows, 'L8', prices, swapped)
    ranks['Fp'] = .5
    with pytest.raises(ValueError, match='rank mismatch'):
        record19.check_steps(steps, rows, 'L8', prices, reads)


def test_supplement_cannot_add_panels_or_change_direction():
    with pytest.raises(ValueError, match='outside T19'):
        released.followup('L4')
    with pytest.raises(ValueError, match='outside T19'):
        suite19.subset({}, 'L9-C-0000-0001')
    with pytest.raises(ValueError, match='unregistered'):
        suite19.subset({'jobs': {}, 'order': [], 'panel': 'L8A'}, 'L8A-R-0000-0001')
    with pytest.raises(ValueError, match='unregistered'):
        released.counters('L3', 'R', {})


def test_joint_ranks_on_common_pairs(monkeypatch):
    monkeypatch.setattr(diagnostics, 'DRAWS', 250)
    rows = [dict(case=str(index), ea_total=index // 2, ea_main_read=-index // 2,
                 residual={'F0': index // 2, 'F2+GA3': index // 2}) for index in range(10)]
    result = score19.paired([*rows, dict(case='missing')])
    assert result['bodies'] == 11 and result['n'] == 10
    assert result['cases_sha256'] == diagnostics.support(rows)
    ranks = result['measures']
    assert ranks['total_F0']['estimate'] == pytest.approx(1.)
    assert ranks['total_F0']['positive'] and ranks['total_minus_main']['positive']
    assert ranks['total_minus_main']['estimate'] == pytest.approx(1. - ranks['main_read_F0']['estimate'])
    assert ranks['F0_minus_F2+GA3']['interval95'] == [0., 0.]
    assert not ranks['F0_minus_F2+GA3']['positive']
    with pytest.raises(ValueError, match='support'):
        score19.paired([*rows, dict(case='unpaired', ea_main_read=42)])
    with pytest.raises(ValueError, match='sort unique'):
        score19.paired(rows[::-1])


def test_missing_or_constant_arms_are_undefined_not_zero(monkeypatch):
    monkeypatch.setattr(diagnostics, 'DRAWS', 250)
    rows = [dict(case=str(index), ea_total=index, ea_main_read=0,
                 residual={'F0': index, 'F2+GA3': -index}) for index in range(9)]
    for subset in ([], rows[:1], rows):
        result = score19.paired(subset)['measures']
        assert result['total_minus_main'] == dict(estimate=None, interval95=None, positive=None, draws=0, undefined=250)
    assert result['F0_minus_F2+GA3']['interval95'] == pytest.approx([2., 2.])
    assert result['F0_minus_F2+GA3']['positive']


def test_receipt_rejects_changed_denominator_or_rank(monkeypatch):
    monkeypatch.setattr(diagnostics, 'DRAWS', 250)
    rows = [dict(case=str(index), ea_total=index, ea_main_read=0,
                 residual={'F0': index, 'F2+GA3': -index}) for index in range(9)]
    rank = score19.paired([*rows, dict(case='invalid')])
    cell = dict(counts=dict(bodies=10, requests=9), ea=dict(rho={'F0': 1., 'F2+GA3': -1.}))
    contract = dict(seed=11114, draws=250)
    record19.check_ranks(rank, cell, contract)
    with pytest.raises(ValueError, match='denominator'):
        record19.check_ranks(dict(rank, n=10), cell, contract)
    with pytest.raises(ValueError, match='rank mismatch'):
        record19.check_ranks(rank, dict(cell, ea=dict(rho={'F0': 0.})), contract)


@pytest.mark.parametrize('panel,operand,active', [('L8', 'f32', False), ('L7', 'bf16', True),
                                                 ('L9', 'fp8', False), ('L9', 'f16', True), ('L11', 'fp8', True)])
def test_pressure_boundary(panel, operand, active):
    price = dict(natural=1, ga=2, dtype=operand + '/' + operand + '/f16', padded=512, partial_each_way=1,
                 arms={arm: dict(grid=2, pressure=0.) for arm in 'ST'}, delta_pct=dict(Fp=0., F0=0.))
    label = dict(observed=2., resolved=False, first=dict(median_us=[1., 1.02]))
    row, = diagnostics.bind(panel, {'case': price}, {'case': label})
    assert row['active'] is active
    if not active or panel == 'L11':
        price['delta_pct']['Fp'] = 1.
        with pytest.raises(ValueError, match='pressure'):
            diagnostics.bind(panel, {'case': price}, {'case': label})
