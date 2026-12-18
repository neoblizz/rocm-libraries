"""Usage: tools/cover11/cpu.sh python3 -B -m pytest -q tools/ga2r12/test_exposed.py."""

from math import log

import pytest

from ga2r12 import arms, bounds, decision, exposed, probe
from graph_origami.evidence import parse, verified


def test_charge_is_replacement_not_addition():
    paid = dict(fp=17000., post=4000., epilogue=2000., tree=0.)
    assert arms.replace(paid, None) == 17000
    assert arms.replace(paid, dict(post=6000., write=1200.)) == 19000
    assert arms.replace(paid, dict(post=6000., write=3200.)) == 20200
    assert arms.delta(17000., 18000.) > 0 > arms.delta(19000., 18000.)
    with pytest.raises(ValueError):
        arms.replace(dict(paid, tree=100.), None)


@pytest.mark.parametrize('output,vector,count,reason', [
    ('fp8', 4, 1 << 22, 'unprofiled_output'), ('bf8', 4, 1 << 22, 'unprofiled_output'),
    ('f16', 2, 1 << 22, 'not_vw4'), ('bf16', 4, (1 << 17) - 1, 'outside_profile'),
    ('f32', 4, (1 << 24) + 1, 'outside_profile'), ('f16', 4, 1 << 17, None), ('bf16', 4, 1 << 24, None)])
def test_post_support(output, vector, count, reason):
    service, abstain = arms.transfer(output, dict(vector=vector, elements=count))
    assert abstain == reason
    assert (service is None) == bool(reason)


def test_allocation_is_not_wire():
    row = dict(wire='x1', stratum='X1-F/GA2', scale_ab='Scalar')
    for prefix in ('X1-F/GA2', 'GA2'):
        assert exposed.cell_name(dict(row, stratum=prefix, allocation='X1-F'), dict(allocation='X1-F')) == 'X1-F'
    with pytest.raises(ValueError):
        exposed.cell_name(row, {})
    assert exposed.cell_name(dict(row, stratum='GA2'), {}) == 'X1'
    assert exposed.cell_name(dict(wire='x4p'), {}) == 'X4p'


def test_distinct_estimators():
    row = dict(cycles={'P1': [2100, 6300]}, median_us=[2., 3.], observed=100., predicted_pct={'P1': 200.})
    errors = exposed.errors(row, 'P1')
    assert errors['S'] == pytest.approx(-log(2))
    assert errors['T'] == 0
    assert errors['T_minus_S'] == pytest.approx(log(2))
    assert errors['signed'] == pytest.approx(log(1.5))


def test_sign_denominators_and_matched_rows():
    def sample(observed, resolved, forecast):
        quotes = dict.fromkeys(exposed.METHODS, forecast)
        quotes['P1'] = 0.
        return dict(site='pool', observed=observed, resolved=resolved, predicted_pct=quotes,
                    cycles={key: [2100, 2100 * (1 + value / 100)] for key, value in quotes.items()},
                    median_us=[1, 1 + observed / 100], post_abstain='unprofiled_output', clock_abstain=None)

    rows = [sample(-9, True, -9), sample(5, True, -5), sample(-1, False, -1), sample(-8, True, 0)]
    result = exposed.describe(rows)
    assert result['n'] == 4 and result['resolved'] == 3 and result['gains'] == 2
    clock = result['methods']['B']
    assert (clock['calls'], clock['wins'], clock['losses'], clock['unresolved']) == (3, 1, 1, 1)
    assert clock['precision'] == 1 / 3 and clock['recall'] == .5 and clock['net'] == 0
    assert result['methods']['P1']['precision'] is None
    with pytest.raises(ValueError):
        exposed.describe([*rows, dict(rows[0], site='slurm')])


def test_exposed_only():
    with pytest.raises(ValueError):
        exposed.load('pool', 'P99')


def test_clock_and_post_require_independent_support():
    sites = parse(verified(exposed.OUT / 'h0.json', probe.H0))['sites']
    assert decision.qualify(sites, True)['choice'] == 'C'
    assert decision.qualify(sites, False)['choice'] == 'B'
    with pytest.raises(ValueError, match='missing H1'):
        decision.qualify(sites, None)
    joint = sites['slurm']['support']['AB']['methods']
    joint['C']['absolute'] = joint['B']['absolute']
    assert decision.qualify(sites, True)['choice'] == 'B'
    eligible = sites['pool']['matched']['B']['methods']
    eligible['B']['net'] = eligible['P1']['net'] - 1
    with pytest.raises(ValueError, match='clock premise'):
        decision.qualify(sites, True)


def test_clock_constants_come_from_preexisting_receipts():
    inputs = decision.anchors()
    assert inputs['P1'] == exposed.P1 and inputs['cycles_per_us'] == 2100
    assert len(inputs['F0_ghz']) == len(inputs['grid_groups']) == 4
    assert all(len(profile['ghz']) == 4 for profile in inputs['Fp8_ghz'])
    assert inputs['Fp8_ghz'][2]['ghz'][-1] < inputs['Fp8_ghz'][3]['ghz'][-1]
    assert inputs['Fp8_revision'].startswith('4fc318fa855')


def test_limit_distinguishes_shared_and_independent_endpoints():
    row = dict(cycles={'P1': [2100, 4200], 'B': [6300, 8400]}, median_us=[2., 1.])
    assert bounds.envelope(row) == (2100, -2100)
    assert bounds.arm_limit([row], 'P1')['blocked_even_at_best_S'] == 1
    assert bounds.arm_limit([row], 'P1')['measured_T_below_predicted_S'] == 0


def test_screen_includes_all_rows_and_bounds_area_ties():
    predictions = dict.fromkeys(exposed.METHODS, 0.)
    rows = [dict(elements=area, observed=-1, resolved=resolved, predicted_pct=predictions)
            for area, resolved in [(1, True), (2, False), (2, True), (3, True)]]
    summary = bounds.screen(rows, 50)
    assert summary == dict(pairs=2, captures=dict.fromkeys(predictions, 1), area=1, area_tie_range=[1, 2])


def test_no_convex_endpoint_repair_in_exposed_panel():
    panels = bounds.report()['sites']
    assert panels['pool']['arms']['P1']['blocked_even_at_best_S'] == 92
    assert panels['pool']['max_wins_shared_weights'] == 3
    assert panels['pool']['max_wins_independent_weights'] == 5
    for site in panels.values():
        assert site['max_wins_independent_weights'] < site['needed_for_recall']


def test_verification_counts_are_not_arm_precision():
    data = bounds.supplement()
    for site, expected, budget, gains, total in [('pool', (33, 41, 38), 82, 94, 815),
                                                 ('slurm', (15, 15, 15), 24, 45, 239)]:
        queue = data['sites'][site]['budgets']['10']
        assert queue['area'] == queue['structural']
        assert (queue['structural'], queue['captures']['P1'], queue['captures']['B']) == expected
        assert queue['random_expected'] == budget * gains / total
    pool = data['sites']['pool']['measured_T_below_predicted_S']['B']
    assert pool['precision'] == 92 / 193 and pool['unresolved'] == 21
    with pytest.raises(ValueError):
        bounds.verification([dict(natural=4)], ['P1'])
    with pytest.raises(ValueError, match='mixed verification site'):
        bounds.verification([dict(site=name, natural=2) for name in ('pool', 'slurm')], ['P1'])
