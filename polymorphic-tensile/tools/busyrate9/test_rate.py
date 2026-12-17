"""Usage: PYTHONPATH=tools python3 -B -m pytest -q tools/busyrate9. CPU only."""

import math

import pytest

from busyrate9 import acquire, gemm, meter, neighbors, post, reduction, score, score_c, score_d, traffic
from graph_origami.evidence import ROOT, parse, sha, unique


def test_power_pressure_normalization():
    row = dict(cell=dict(dtype='bf16', DU=32, MT0=128, MT1=128, K=47), tiles=4)
    assert reduction.pressure(row, 16384) == 1.
    assert reduction.pressure(row, 0) == 0.
    row['cell']['dtype'] = 'f32'
    assert reduction.pressure(row, 16384) is None


def test_c_nested_service_not_additive():
    document = parse((meter.OUT / 'held-c.json').read_bytes())
    raw = (meter.OUT / 'c-components.jsonl').read_bytes()
    assert sha(raw) == document['components_sha256'] and document['methods'] == ['stock', 'ext', 'F0', 'F1', 'F2', 'zero']
    components = unique((entry['case'], entry['arms']) for entry in map(parse, raw.splitlines()))
    assert len(components) == 512 and components.keys() == document['rows'].keys()
    checked = set()
    for case, row in document['rows'].items():
        for arm, detail in components[case].items():
            _, _, original, f1, f2 = row['cycles'][arm]
            assert original == detail['f1']['original']
            assert (detail['pressure'] is None) == (row['dtype'] == 'f32')
            if detail['pressure'] is None:
                assert f1 == f2
            for label, total in (('f1', f1), ('f2', f2)):
                bill = detail[label]
                assert total == bill['total'] and total > 0
                if 'old' not in bill:
                    assert bill['original'] == total
                    continue
                assert math.isclose(total, bill['original'] - bill['old'] + bill['new'] + bill['store_floor'])
                parts = max(row['natural'], row['parts'])
                checked.add((row['ga'], parts))
                if row['ga'] == 2:
                    assert bill['sync'] == bill['reads'] == bill['adds'] == bill['final_store'] == 0.
                    assert bill['store_floor'] >= 0.
                else:
                    assert bill['store_floor'] == 0. and (bill['final_store'] == 0.) == (parts == 2)
                    assert math.isclose(bill['new'], bill['sync'] + max(bill['reads'], bill['adds']) + bill['final_store'])
    assert checked == {(ga, parts) for ga in (2, 3) for parts in range(2, 9)}
    support = score_c.support(document, raw)
    assert support['GA2']['store_floor_active'] == 251 and support['GA3']['store_floor_active'] == 0
    assert support['GA2']['changed_vs_prior'] == dict(F0=256, F1=256, F2=204)
    assert support['GA3']['changed_vs_prior'] == dict(F0=256, F1=256, F2=136)
    assert support['GA3']['split']['eligible'] == 200
    with pytest.raises(ValueError, match='wrong component'):
        score_c.support(document, raw[:-1])


def test_synchronous_knots_and_refusals():
    profile = parse(neighbors.ARRAY.read_bytes())
    replay = neighbors.replay(profile['receipt']['pin'])
    assert replay['profiles'] == profile['profiles']
    assert len(replay['prior']['invalid']) == 6 and len(replay['prior']['bad_margins']) == 1
    for steps, excluded in profile['rejected'].items():
        assert len(excluded) == 2
        assert all((index in excluded) == (value <= 0 or profile['invalid_groups'][steps][index] > 0)
                   for index, value in enumerate(profile['margin_us'][steps]))
    rates = profile['profiles']
    for entry in rates:
        assert neighbors.rates(rates, entry['pressure']) == entry['ghz']
    assert neighbors.rates(rates, 100) == rates[-1]['ghz']
    assert neighbors.rates(rates, .25)[0] == (rates[0]['ghz'][0] + rates[1]['ghz'][0]) / 2
    for invalid in (-1., math.nan, math.inf):
        with pytest.raises(ValueError, match='pressure'):
            neighbors.rates(rates, invalid)


def test_post_binding_and_no_extrapolation():
    profile = parse(post.PROFILE.read_bytes())
    assert profile == post.replay(profile['receipt']['pin'])
    slots = profile['slots']
    for out, costs in slots.items():
        for parts, control in costs.items():
            symbol = control['symbol']
            for item in control['levels']:
                assert post.estimate(slots, out, int(parts), item['elements'], symbol) == item['event_us']['median']
            for count in (control['levels'][0]['elements'] - 1, control['levels'][-1]['elements'] + 1):
                with pytest.raises(ValueError, match='outside helper'):
                    post.estimate(slots, out, int(parts), count, symbol)
            with pytest.raises(ValueError, match='unrecognized'):
                post.estimate(slots, out, int(parts), control['levels'][0]['elements'], 'other')


def test_mixed_traffic_and_bounds():
    profile = parse(traffic.TRAFFIC.read_bytes())
    assert profile == traffic.replay(profile['receipt']['pin'])
    samples = profile['stream_us']
    for lane in traffic.LANES:
        for row in samples:
            assert traffic.interpolate(samples, lane, row['bytes']) == row[lane]['median']
    midpoint = (samples[0]['bytes'] + samples[1]['bytes']) / 2
    assert traffic.interpolate(samples, 'write', midpoint) == sum(row['write']['median'] for row in samples[:2]) / 2
    for size in (0, samples[-1]['bytes'] + 1):
        with pytest.raises(ValueError, match='outside probe support'):
            traffic.interpolate(samples, 'reduce', size)
    with pytest.raises(ValueError, match='mixed order'):
        traffic.mixed(['MIX 0 76 1.0'])
    with pytest.raises(ValueError, match='streaming sample'):
        traffic.stream(['STREAM 0 65536 1 2 nan 4'])


def test_confirmed_sample_required(monkeypatch):
    monkeypatch.setattr(acquire.time, 'sleep', lambda _: None)
    attempts = iter([None, 1, 0])

    def poll(_):
        reading = next(attempts)
        if reading is None:
            raise ValueError('unknown process ownership')
        return reading

    monkeypatch.setattr(acquire, 'idle', poll)
    assert acquire.confirm_idle('7') == (0, 3)
    monkeypatch.setattr(acquire, 'idle', lambda _: 1)
    with pytest.raises(ValueError, match='no confirmed idle'):
        acquire.confirm_idle('7')
    monkeypatch.setattr(acquire, 'output', lambda *_: '4 5 6 7')
    monkeypatch.setattr(acquire, 'use', lambda: [0] * 7 + [2])
    with pytest.raises(ValueError, match='no confirmed free'):
        acquire.admission(['4', '5', '6', '7'])


def test_window_is_not_the_event():
    item = dict(duration_ns=1000, event_ns=2000, grbm=[3000] * 8, busy=[2400] * 8, cu=[38000] * 8)
    values = meter.rates(item, [1000] * 8)
    assert values['corrected_cycles'] == 2000
    assert (values['ghz'], values['scope'], values['duty']) == (2, .5, .5)
    assert values['busy_event'] == pytest.approx(values['gui'] * values['raw_ghz'] * values['scope'])
    assert not gemm.classify(values, 2000)
    assert gemm.classify(values, 2001) == ['duration']
    assert gemm.classify(meter.rates(item, [3001] * 8), 1) == ['window', 'duration', 'range', 'duty']
    assert gemm.classify(dict(values, ghz=math.nan), 1) == ['range']
    assert gemm.classify(dict(values, duty=1.051), 1) == ['duty']


def test_wave_overcount_is_not_a_clock():
    raw = ROOT / 'orchestration/ledger/busyrate9-replicate.jsonl'
    capture, = [item for item in map(parse, raw.read_bytes().splitlines()) if item.get('id') == 's8-3930aa83d5c9c235']
    line, = [line for line in capture['stdout'] if line.startswith('COUNT 4 2 0 17 ')]
    with pytest.raises(ValueError, match='counter guard'):
        meter.dispatch(line, 17)
    _, refused = gemm.counter(line, 17, {}, capture['gpu'])
    assert refused['refusals'] == ['waves'] and 'ghz' not in refused and 'duty' not in refused
    assert refused['observed_waves'] == 2 * refused['expected_waves'] == 1216
    with pytest.raises(ValueError, match='unbound'):
        gemm.counter(line, 18, {}, capture['gpu'])


def test_partial_pair_fails_closed():
    profile = dict(clock_ghz=2., nominal_fill=.25)
    prediction = dict(main=dict(off=profile, uso1=profile))
    values = {key: [dict(block=block, ghz=1.75, duty=.25, event_scope=False, refusals=[])
                    for block in range(6)] for key in ('off', 'uso1')}
    pair = gemm.pair(values, prediction, 'off', 'uso1')
    assert pair['measured_delta']['clock_pct']['median'] == 0 and not pair['both_scopes']
    values['off'][-1]['refusals'] = ['duration']
    assert gemm.pair(values, prediction, 'off', 'uso1')['measured_delta'] is None
    values['off'].reverse()
    with pytest.raises(ValueError, match='unpaired'):
        gemm.pair(values, prediction, 'off', 'uso1')


def test_scoring_keeps_unresolved_and_ties():
    rows = [dict(body=str(index), floor=1., sd_pp=2., observed=effect,
                 prices=dict(stock=0., zero=0., ext=10., rate=effect))
            for index, effect in enumerate((-5., 1., 3.))]
    measures = score.metrics(rows, dict(seed=9304, draws=100))
    assert measures['n'] == 3 and measures['mirror']['direction'] == measures['mirror']['size'] == 2
    assert measures['conservative']['size'] == 1
    assert measures['methods']['zero']['spearman'] is None
    assert measures['methods']['rate']['median_abs_log'] == 0
    assert measures['mirror']['methods']['stock']['sign_calls'] == 0
    assert measures['rate_minus']['stock'] == measures['rate_minus']['zero']
    with pytest.raises(ValueError, match='one pair'):
        score.metrics(rows + rows[:1])
    with pytest.raises(ValueError, match='invalid pair'):
        score.metrics([dict(rows[0], observed=-100.)])


def test_c_orientation_and_paired_draws():
    rows = [dict(body=str(index), pair=pair, natural=natural, observed=observed, floor=1., sd_pp=2.,
                 host_at_least_event=0, prices=dict(stock=0., ext=0., zero=0., F0=0., F1=observed, F2=observed))
            for index, (pair, natural, observed) in enumerate([('ST', 1, 25.), ('AG', 2, -20.), ('ST', 1, .5)])]
    result = score_c.metrics(rows, dict(draws=100, seed=9315))
    assert result['n'] == 3 and result['mirror']['direction'] == 2
    assert result['methods']['F0']['optimistic'] == 3 and result['methods']['F0']['optimistic_by_floor'] == 2
    assert result['methods']['F0']['split_signed_log'] == pytest.approx(-math.log(1.25))
    assert result['mirror']['methods']['F2']['sign_hits'] == 2
    assert result['paired']['F2-F0']['ci95'][1] < 0
    assert result['paired']['F2-F1']['ci95'] == [0., 0.]
    with pytest.raises(ValueError, match='one observation'):
        score_c.metrics(rows + rows[:1])
    with pytest.raises(ValueError, match='invalid comparison'):
        score_c.metrics([dict(rows[0], observed=-100)])


def test_c_sensitivity_excludes_self_and_requires_confirmation():
    rows = [dict(case=str(index), gpu=index, pair='AG', observed=2., floor=.1, labels=['gsu.edit'],
                 prices=dict.fromkeys(score_c.METHODS, 0.)) for index in range(3)]
    repeats = [dict(row, observed=value) for row, value in zip(rows, (12., 2.), strict=False)]
    diagnostic = score_c.sensitivity(rows, repeats)
    checks = diagnostic['checks']['gsu.edit']
    assert diagnostic['drift']['gsu']['uids'] == 2
    assert checks['mirror'] == 3 and checks['retained'] == checks['small_confirmed'] == 1
    repeats[0]['observed'] = -12.
    assert score_c.sensitivity(rows, repeats)['checks']['gsu']['retained'] == 0
    repeats[1]['gpu'] = 0
    with pytest.raises(ValueError, match='replica GPU'):
        score_c.sensitivity(rows, repeats)


def test_c_recovery_requires_proposal_loss_and_incremental_gain():
    jobs = {case: dict(action={'gsu': action}, pairs={'gsu': dict(edit='AG', repaired='AH', incremental='GH')})
            for case, action in (('first', 'propose'), ('second', 'propose'), ('third', 'no_recovery_needed'))}
    rows = [dict(case=case, pair=pair, observed=cost, floor=1.) for case in jobs
            for pair, cost in [('AG', 5.), ('AH', 1.), ('GH', -1. if case == 'first' else -4.)]]
    assert score_c.recovery(rows, jobs)['gsu'] == dict(proposals=2, hits=2, parity=2, losses=2, rescues=2,
                                                        verified_gain=1)


def test_published_c_decision_without_external_peer_modules():
    report = parse(score_c.EDIT.read_bytes())
    pairs, replicas = score_c.PAIRS.read_bytes(), score_c.REPEATS.read_bytes()
    evidence = report['evidence']
    assert sha(pairs) == evidence['pairs_sha256'] and sha(replicas) == evidence['replica_sha256']
    assert sha((meter.OUT / 'held-c.json').read_bytes()) == evidence['held'] == score_c.HELD
    records = list(map(parse, pairs.splitlines()))
    repeats = list(map(parse, replicas.splitlines()))
    rows = [row for row in records if 'gsu_strict.edit' in row['labels']]
    assert len(records) == 3230 and len(repeats) == 359
    assert len(rows) == len({row['uid'] for row in rows}) == report['submitted'] == 512
    assert sum(row['pair'] == 'AG' for row in rows) == 152
    assert len({row['case'] for row in repeats}) == 52
    assert report['primary']['inference'] == dict(seed=9315, draws=10000)
    replay = score_c.metrics(rows, report['primary']['inference'])
    for contrast, result in report['metrics']['gsu_strict.edit']['paired'].items():
        assert replay['paired'][contrast]['gap'] == pytest.approx(result['gap'])
        assert replay['paired'][contrast]['ci95'] == pytest.approx(result['ci95'])
    assert (replay['paired']['F2-F0']['ci95'][1] < 0) == report['passed'] is False
    assert score_c.sensitivity(records, repeats)['checks'] == report['sensitivity']['checks']


def test_c_regime_decisions_keep_the_measured_prices():
    raw = score_c.EDIT.read_bytes()
    report = parse(raw)
    decision = parse((score_c.EDITS / 'codex-busyrate9-c-decision.json').read_bytes())
    assert decision['evidence']['score_sha256'] == sha(raw)
    assert not decision['enable'] and not decision['structural_changes'] and not decision['primary']['passed']
    for operation in decision['ops']:
        regime = operation['condition'].split(',')[0]
        for direction in ('add', 'remove'):
            summary = report['primary_strata'][regime + '_' + direction]
            cell = operation[direction]
            assert cell['measured_delta'] == round(summary['median_observed_pct'], 5)
            for field, name in [('predicted_delta', 'median_predicted_pct'), ('median_abs_log', 'median_abs_log')]:
                assert [round(summary['methods'][method][name], 5) for method in decision['price_order']] == cell[field]
            baseline, service, mixed = cell['median_abs_log']
            assert (service > baseline and mixed > baseline) if regime == 'GA3' else (mixed < service < baseline)


def test_confirmatory_forecast_reuses_c_model():
    raw = (meter.OUT / 'held-d.json').read_bytes()
    assert sha(raw) == score_d.PANEL.digest
    forecast = parse(raw)
    release = dict(predictor_commit=score_c.PIN)
    score_d.same_model(forecast, release)
    with pytest.raises(ValueError, match='different model'):
        score_d.same_model(dict(forecast, reference_ghz=2.0), release)
    assert forecast['primary']['inference'] == dict(draws=10000, seed=9327)
    bodies = {row['body'] for row in forecast['rows'].values()}
    prior = parse((meter.OUT / 'held-c.json').read_bytes())
    assert len(bodies) == 186 and bodies.isdisjoint(row['body'] for row in prior['rows'].values())
    assert all(row['ga'] == 2 and row['comparisons']['gsu_strict']['edit'] == 'ST'
               for row in forecast['rows'].values())
    assert sum(row['natural'] == 1 for row in forecast['rows'].values()) == 105
    assert sha((meter.OUT / 'd-components.jsonl').read_bytes()) == forecast['components_sha256']


def test_d_always_slower_and_unresolved_gains():
    rows = [dict(case=case, observed=observed, floor=1., prices=dict.fromkeys(score_c.METHODS, predicted))
            for case, (observed, predicted) in enumerate([(-3., -1.), (4., -2.), (1., -5.), (-5., 0.)])]
    result = score_d.directions(rows)
    assert result['resolved'] == 3 and result['observed_gains'] == 2 and result['always_slower_hits'] == 1
    assert result['F2'] == dict(predicted=3, wins=1, losses=1, unresolved=1, missed_wins=1)


def test_d_result_is_separate_and_not_an_enable_rule():
    raw = score_d.EDIT.read_bytes()
    report = parse(raw)
    decision = parse((score_c.EDITS / 'codex-busyrate9-c-decision.json').read_bytes())
    assert sha(raw) == decision['follow_up']['sha256']
    assert report['passed'] and not report['enable'] and not report['pooled_C_passed']
    pairs, replicas = score_d.PAIRS.read_bytes(), score_d.REPEATS.read_bytes()
    assert sha(pairs) == report['evidence']['pairs_sha256'] and sha(replicas) == report['evidence']['replica_sha256']
    records = list(map(parse, pairs.splitlines()))
    repeats = list(map(parse, replicas.splitlines()))
    assert len(records) == 1428 and len(repeats) == 144 and len({row['case'] for row in repeats}) == 20
    selected = [row for row in records if 'gsu_strict.edit' in row['labels']]
    assert len(selected) == len({row['body'] for row in selected}) == 186
    assert all(row['ga'] == 2 and row['pair'] == 'ST' and not row['novel'] for row in selected)
    replay = score_c.metrics(selected, dict(draws=10000, seed=9327), score_d.CONTRASTS)
    for key, result in report['metrics']['gsu_strict.edit']['paired'].items():
        assert replay['paired'][key]['gap'] == pytest.approx(result['gap'])
        assert replay['paired'][key]['ci95'] == pytest.approx(result['ci95'])
    assert replay['paired']['F2-F0']['ci95'][1] < 0 < replay['paired']['F1-F0']['ci95'][1]
    assert score_d.directions(selected) == report['directions']['gsu_strict.edit']
    assert replay['mirror']['methods']['F2']['sign_hits'] < replay['mirror']['slower'] == 186
