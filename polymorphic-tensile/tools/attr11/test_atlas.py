"""Usage: PYTHONPATH=tools python3 -m pytest -q tools/attr11/test_atlas.py."""

from math import log

import pytest

from attr11 import accounting, asymmetry, diagnostics, mechanisms, record, released, report, traffic


def test_graph_record_keeps_the_two_ga2_supports(monkeypatch):
    terms = dict(shift_main=dict(mean=.03), shift_post=dict(mean=-.01))
    rows = [dict(dtype='all', cell=cell, n=4, methods={'Fp8': dict(terms=terms)})
            for cell in ('GA2/add', 'GA2/remove')]
    monkeypatch.setattr(record, 'table', lambda panel, name: rows)
    cells = {row['cell']: dict(counts=dict(profile=4, bodies=5), median_abs_log_error=dict(Fp8=.12, F0=.1))
             for row in rows}
    atlas = dict(panels={'L4': dict(cells=cells)})
    result = record.attribution(atlas)['GA2/add']
    assert result['all_bodies'] == 5 and result['profile_n'] == 4 and result['error_difference'] == .02
    rows[1]['n'] = 5
    with pytest.raises(ValueError, match='profile support drift'):
        record.attribution(atlas)


def test_profile_gain_partition():
    rows = [dict(category='win'), dict(category='unresolved'), dict(category='win', bill_full=0),
            dict(category='win', bill_full=-.1, bill_main=.2, bill_post=-.3, ea_total=-1)]
    for work, service in [(-1, 0), (0, -1), (-1, -1)]:
        rows.append(dict(category='win', bill_full=work + service, bill_main=work + service, bill_work=work,
                         bill_service=service, split_clock=-1, split_duty=0))
    result = report.confirmed_wins(rows)
    assert all(result[key] == 1 for key in ('work_only', 'service_only', 'both_better', 'needs_post',
                                            'no_profile', 'discordant', 'confirmed_r', 'confirmed_less_ea'))
    assert result['confirmed_split'] == result['confirmed_faster_clock'] == 3
    assert result['confirmed_better_duty'] == 0
    with pytest.raises(ValueError, match='full gain'):
        report.confirmed_wins([dict(rows[3], bill_post=0)])


def test_utilization_uses_lane_samples_and_unique_ranges():
    snapshot = dict(sku='M3000100', skus=['M3000100'] * 8, power_cap_w=[750] * 8,
                    clocks=';'.join(f'GPU[{index}]' for index in range(8)) * 2)

    def chunk(mode, lanes, samples, busy):
        start = dict(mode=mode, jobs=lanes, started='start', gpus=list(range(lanes)), rocm='7.2.0',
                     hold=False, initial=[0] * lanes, before=snapshot)
        end = dict(ended='end', codes=[0] * lanes, final=[0] * lanes, after=snapshot)
        info = dict(start=start, end=end, elapsed_s=10, usage_samples=samples, mean_use_pct=busy,
                    zero_use_fraction=float(not busy))
        return dict(run=mode + '-1', metadata=info, controls={str(key): dict(bytes_ok=True) for key in range(lanes)})

    runs = [chunk('A-R-0000-0001', 1, 2, 0), chunk('A-R-0001-0003', 2, 3, 50)]
    plan = {'A': dict(bodies=3, passes='R')}
    result = accounting.coverage(runs, plan, True)['A-R']
    assert result['mean_use_pct'] == 37.5 and result['zero_use_fraction'] == .25
    assert result['lane_samples'] == 8 and result['lane_seconds'] == 30
    with pytest.raises(ValueError, match='missing passes'):
        accounting.coverage(runs[:1], plan, True)
    with pytest.raises(ValueError, match='duplicate range'):
        accounting.coverage(runs + runs, plan, False)
    runs[1]['metadata']['start']['hold'] = True
    with pytest.raises(ValueError, match='chunk gates'):
        accounting.coverage(runs, plan, True)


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


def test_request_only_rank_uses_paired_changes_without_a_width():
    rows = [dict(case=str(case), ea_total=0, input_S=0, input_T=case, input_change=case,
                 main_requests_S=1., main_requests_T=case, ea_main_read=-case) for case in range(4)]
    result = traffic.request_alignment([*rows, dict(case='invalid')])
    assert result['n'] == 4 and result['S']['at_zero']['median'] == 1.
    assert result['S']['rho'] is None and 'gap' not in result['S']
    assert result['T']['rho'] == pytest.approx(1.) and result['change']['rho'] == pytest.approx(-1.)


def test_out_of_scope_or_duplicate():
    with pytest.raises(ValueError, match='outside'):
        released.prices('unknown')
    with pytest.raises(ValueError, match='duplicate'):
        released.keyed(b'{"case":"a"}\n' * 2, 2)


def test_profile_and_clock_support_are_separate():
    arms = {arm: dict(ghz={'F0': ghz}) for arm, ghz in zip('ST', [1.5, 2.], strict=True)}
    row = dict(panel='L4', cell='GA2/remove', case='one', category='win', observed=-.1, first_us=[30, 27],
               active=True, natural=2, arms=arms, residual={'F0': .1})
    counter = dict(valid=6, paired=2, both=2, S=dict(n=4, ghz=1.5, duty=.5), T=dict(n=4, ghz=1.6, duty=.5),
                   Sp=dict(n=0), refused=dict(S={'duration': 2}, T={'duration': 2}, Sp={'duration': 6}),
                   bill=dict(work=-.3, service=.4, main=.1, post=-.2, full=-.1))
    mechanisms.attach(row, counter)
    result = mechanisms.clocks([row])
    assert result['primary']['S']['n'] == 1 and result['primary']['pair']['n'] == 0
    assert result['all_six']['S']['n'] == 0 and result['refused_visits']['Sp'] == 6
    assert result['primary']['pair']['methods']['F0']['change']['abs_gap'] is None
    signs = mechanisms.signs([row])
    assert signs['matching'] == signs['main_not_faster_on_profile_gain'] == 1
    assert signs['split']['n'] == 0 and signs['bill']['n'] == 1
    with pytest.raises(ValueError, match='shared visits'):
        mechanisms.attach(row, dict(counter, pair=dict(S=1.5, T=1.6)))


def test_clock_changes_have_frequency_not_cost_sign():
    arms = {arm: dict(ghz={'F0': ghz}) for arm, ghz in zip('ST', [1.5, 2.], strict=True)}
    row = dict(panel='L4', cell='GA3/add', case='one', active=True, natural=1, arms=arms,
               first_us=[200., 150.], observed=-.2)
    counter = dict(valid=4, paired=4, both=4, S=dict(n=4, ghz=1.5, duty=.5), T=dict(n=4, ghz=2., duty=.5),
                   refused=dict(S={'duration': 2}, T={'duration': 2}), pair=dict(S=1.5, T=2.),
                   bill=dict(work=.1, service=-.3, main=-.2, post=0, full=-.2),
                   split=dict(work=.1, clock=-.28, duty=-.02, main=-.2, post=0, full=-.2))
    mechanisms.attach(row, counter)
    methods = mechanisms.clocks([row])['primary']['pair']['methods']
    assert methods['F0']['change']['hits'] == 1 and methods['F0']['change']['abs_gap'] == 0
    assert methods['nominal']['change']['ties'] == 1 and methods['nominal']['change']['hits'] == 0
    assert row['ghz_change'] > 0 > row['split_clock']
    with pytest.raises(ValueError, match='accounting'):
        mechanisms.attach(row, dict(counter, split=dict(counter['split'], main=.2)))


def test_native_main_and_charge_have_opposite_shifts():
    record = dict(S=dict(total=dict.fromkeys(asymmetry.METHODS, 100.), post=0),
                  T=dict(total={'F0': 150., 'Fp-reuse': 135., 'Fp8': 120.}, post=30.))
    prices = {method: log(value / 100) for method, value in record['T']['total'].items()}
    row = dict(cell='GA2/add', natural=1, predicted=prices, residual={key: .4 - value for key, value in prices.items()},
               bill_full=.3, bill_main=.1, bill_post=.2, profile_gap=-.1)
    asymmetry.attach(row, record)
    costs = row['Fp8_costs']
    assert costs['shift_post'] > 0 > costs['shift_main']
    assert costs['shift_main'] + costs['shift_post'] == pytest.approx(prices['Fp8'] - prices['F0'])
    assert costs['residual'] == pytest.approx(costs['main_error'] + costs['post_error'] + .1)
    with pytest.raises(ValueError, match='residual identity'):
        asymmetry.attach(dict(row, profile_gap=.1), record)
