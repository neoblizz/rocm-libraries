"""Usage: tools/origami_eval.py extended-score [--write]. CPU-only, no Origami calls."""

from collections import Counter
from datetime import datetime
from statistics import mean, median, stdev

from graph_origami import backend, device, extensions, freeze, outcomes, record, score, switched
from graph_origami.evidence import OUT, ROOT, encode, git, parse, publish, require, sha, verified


MODEL = 'dcc13e3a69bdbe0cf4b8bb1ce095c074caa34df3'
FROZEN = '009712c7438c7b9857aa06fa9eafc743b46530cf'
GATE = '5f7f80c5e924229ea0aced1ca62465c500bf5062'
MEASURE = '3dc76ff81ff847a5aa8d8464b4a980527de31f58'
INTERRUPTION = 'F-6636724d3ff1'
SCORES = OUT / 'switched-scores.json'
RESULT = ROOT / 'graph/edits/codex-origami-measured.json'
MODELS = ('zero', 'p3_structure', *switched.PRIMARY)
IDENTITY = ('id', 'cohort', 'family', 'uid', 'source_index', 'base', 'edit')


def verify_recipe(receipt, panel, stock):
    require(receipt['model_commit'] == MODEL and receipt['source_revision'] == extensions.NATIVE
            and not receipt['calibration'] and receipt['frame_sha256'] == sha(encode(panel))
            and receipt['reference_sha256'] == sha(stock)
            and receipt['reference_model'] == parse(stock)['receipt']['model_commit'], 'wrong model or panel')
    expected = {name: sha(verified(name, MODEL)) for name in switched.CODE}
    trees = {name: git('rev-parse', f'{extensions.NATIVE}:{name}') for name in backend.TREES}
    constants, digest = extensions.constants()
    require(receipt['model_sha256'] == expected and receipt['mapping_sha256'] == expected[switched.MAPPING]
            and receipt['native_trees'] == trees and receipt['native_inputs_sha256'] == digest
            and receipt['native_inputs'] == constants and encode(receipt['switches']) == encode(extensions.SWITCHES),
            'unverified mapping or native model')


def verify_price(case, forecast, stock):
    require(all(case[name] == forecast[name] for name in IDENTITY) and forecast['refusal'] == stock['refusal'],
            'switched identity mismatch')
    methods = set(switched.PRIMARY)
    if case['cell']['arch'] == 'gfx1201':
        methods.add('sliding')
    controls = {'zero', 'p3_structure'} if case['cohort'] == 'F' else set()
    require(set(forecast['delta_cycles']) == methods and set(forecast['delta_pct']) == methods | controls
            and all(forecast['delta_pct'][key] == stock[key] for key in controls)
            and forecast['delta_pct']['stock'] == stock['delta_pct'], 'missing arm or drifted control')
    if case['refusal']:
        require(not {'before', 'after'}.intersection(forecast) and all(
            value is None for field in ('delta_cycles', 'delta_pct') for value in forecast[field].values()),
            'priced excluded case')
        return
    require(forecast['closure'] == stock['closure'] and forecast['changed'] == stock['changed'], 'closure mismatch')
    for side in ('before', 'after'):
        end = forecast[side]
        require(set(end['costs']) == methods and end['costs']['stock'] == stock[side]['cycles']
                and end['input_sha256'] == stock[side]['input_sha256']
                and end.get('stock_launch') == stock[side].get('launch'), 'different stock input or cost')
        for name, value in end['costs'].items():
            require((backend.valid_cost(value) and name not in end['refusals']) or
                    (value is None and end['refusals'].get(name)), 'invalid endpoint or silent refusal')
    for name in methods:
        left, right = (forecast[side]['costs'][name] for side in ('before', 'after'))
        delta = None if left is None or right is None else right - left
        change = None if delta is None else 100 * delta / left
        require(forecast['delta_cycles'][name] == delta and forecast['delta_pct'][name] == change,
                'switched price mismatch')
        if change is not None:
            outcomes.number(change)


def archive(fresh):
    require(git('rev-parse', FROZEN + '^') == MODEL and git('merge-base', MEASURE, 'HEAD') == MEASURE,
            'unpublished forecast chronology')
    if fresh:
        frame = device.frame()
        stock = verified(switched.CONTROLS, MODEL)
        raw = verified(device.PREDICTIONS, FROZEN)
        device.verify_plan(parse(raw), frame, verified(device.BUILD, FROZEN))
        edit = parse(verified(record.FROZEN_EDIT, FROZEN))
        require(record.graph_record(raw, edit['frozen_at']) == edit and
                device.commit_time(MODEL) < datetime.fromisoformat(edit['frozen_at']) < device.commit_time(FROZEN),
                'graph record chronology or price mismatch')
    else:
        frame, _ = freeze.inputs()
        stock = verified(freeze.STOCK, outcomes.FROZEN)
        raw = verified(switched.SWITCHED, FROZEN)
    estimates, controls = parse(raw), parse(stock)['rows']
    verify_recipe(estimates['receipt'], frame, stock)
    outcomes.forecast_join(frame['rows'], controls)
    for case, forecast, control in zip(frame['rows'], estimates['rows'], controls, strict=True):
        verify_price(case, forecast, control)
    return frame, estimates['rows'], controls, sha(raw)


def floor_and_delta(blocks, host):
    require(len(blocks) == 10 and len(host) == 40 and all(len(pair) == 2 and all(len(arm) == 2 for arm in pair)
            for pair in blocks), 'incomplete mirrored blocks')
    ratios = [mean(on) / mean(off) for off, on in blocks]
    nulls = [median(100 * abs(pair[axis][1] - pair[axis][0]) / mean(pair[axis]) for pair in blocks)
             for axis in (0, 1)]
    return dict(observed=100 * (median(ratios) - 1), ratios=ratios, sd_pct=100 * stdev(ratios), floor=max(nulls),
                mirror_null_pct=nulls, median_us=[median(mean(pair[axis]) for pair in blocks) for axis in (0, 1)],
                host_over_event_median=median(host), host_over_event_max=max(host),
                host_at_least_event=sum(value >= 1 for value in host), noise='repeat')


def fresh_rows(frame, controls):
    raw = verified(device.MEASURE, MEASURE)
    trace = parse(raw)
    device.validate(trace, 'measure', FROZEN, GATE, publication=MEASURE)
    specs = device.plan(frame)
    rows = []
    for case, control in zip(frame['rows'], controls, strict=True):
        key = case['id']
        attempt = trace['cases'][key]
        require(attempt['passed'], 'registered acquisition no longer complete')
        lines = attempt['lines']
        outcomes_by_axis = {axis: [int(line.split()[3]) for line in lines if line.startswith('GATE ' + axis + ' ')]
                            for axis in ('rows', 'cols')}
        data = floor_and_delta(*device.verify(lines, specs[key], True))
        data.update({name: case[name] for name in ('id', 'uid', 'cohort', 'family', 'edit_id')})
        data.update(problem=outcomes.problem(case), arch=case['cell']['arch'], pinned=True,
                    refusal=control['refusal'], grid_match=control['grid_compatible'], strict_match=control['compatible'],
                    prices={name: control[name] for name in ('p3_structure', 'zero')} | {'stock': control['delta_pct']},
                    evidence=f'graph/origami/fresh-measure.json:cases.{key}', differences=outcomes_by_axis,
                    interrupted_attempt=key == INTERRUPTION)
        rows.append(data)
    return rows, sha(raw)


def support(row, name):
    value = row['prices'][name]
    if value is None:
        return 'unsupported.' + (row['refusal'] or 'native_rejected')
    if row['arch'] == 'gfx950':
        return 'unsupported.off_mode'
    flags = set(row['flags'])
    if 'unverified_local_auto_gsu' in flags:
        return 'unsupported.auto_gsu'
    if flags.intersection(('kring_work_unpriced', 'panel_b_unpriced')):
        return 'unsupported.coordinate'
    if not row['grid_match'] and 'fixup' not in extensions.SWITCHES[name]:
        return 'unsupported.schedule'
    return 'projected_tie' if value == 0 else 'priced_grid_proxy'


def attach(rows, forecasts):
    for row, forecast in zip(rows, forecasts, strict=True):
        require(row['id'] == forecast['id'] and row['uid'] == forecast['uid'] and
                row['prices']['stock'] == forecast['delta_pct']['stock'], 'wrong prediction for observation')
        row['flags'] = sorted({flag for side in ('before', 'after') for flag in forecast.get(side, {}).get('flags', [])})
        row['prices'].update({name: forecast['delta_pct'][name] for name in switched.PRIMARY})
        row['support'] = {name: support(row, name) for name in switched.PRIMARY}
        if row['arch'] == 'gfx1201':
            row['sliding'] = forecast['delta_pct']['sliding']


def additional_panels(rows, panels):
    support_counts = {}
    for cohort in ('E', 'STRUCT', 'M4', 'F'):
        ledger = [row for row in rows if row['cohort'] == cohort]
        paired = [row for row in ledger if all(row['prices'][name] is not None for name in MODELS)]
        support_counts[cohort] = {name: Counter(row['support'][name] for row in ledger) for name in switched.PRIMARY}
        for name in switched.PRIMARY:
            comparable = [row for row in ledger if not row['support'][name].startswith('unsupported.')]
            movers = [row for row in comparable if row['support'][name] == 'priced_grid_proxy']
            for label, group in [('proxy', comparable), ('moving', movers)]:
                panels[f'{cohort}.{label}.{name}'] = score.evaluation(group, ['zero', 'p3_structure', name])
        local = [dict(row, prices=dict(row['prices'], sliding=row['sliding'])) for row in paired
                 if row['arch'] == 'gfx1201' and row['sliding'] is not None]
        panels[cohort + '.sliding'] = score.evaluation(local, [*MODELS, 'sliding'])
        if cohort == 'E':
            panels['E.paired.no950'] = score.evaluation([row for row in paired if row['arch'] != 'gfx950'], MODELS)
            for family, group in [('local', local), ('static', [row for row in paired if row['edit_id'].startswith('sk_')]),
                                  ('queue', [row for row in paired if row['edit_id'].startswith('ws_')])]:
                relevant = 'traffic' if family == 'local' else 'all'
                eligible = [row for row in group if not row['support'][relevant].startswith('unsupported.')]
                panels[f'E.proxy.{relevant}.{family}'] = score.evaluation(eligible, MODELS)
                panels[f'E.moving.{relevant}.{family}'] = score.evaluation(
                    [row for row in eligible if row['support'][relevant] == 'priced_grid_proxy'], MODELS)
        if cohort == 'F':
            panels['F.paired'] = score.evaluation(paired, MODELS)
            for label in ('active', 'inactive'):
                panels['F.paired.' + label] = score.evaluation([row for row in paired if row['family'] == label], MODELS)
            panels['F.uninterrupted'] = score.evaluation([row for row in paired if not row['interrupted_attempt']], MODELS)
    return support_counts


def document():
    _, forecasts, _, historical_hash = archive(False)
    frame, blind, controls, blind_hash = archive(True)
    rows, receipt = outcomes.rows_and_receipt()
    attach(rows, forecasts)
    fresh, measure_hash = fresh_rows(frame, controls)
    attach(fresh, blind)
    data = score.document(rows, receipt, list(switched.PRIMARY))
    data['rows'].extend(fresh)
    support_counts = additional_panels(data['rows'], data['panels'])
    data['receipt'].update(switched_model=MODEL, switched_freeze=FROZEN, switched_sha256=historical_hash,
                           fresh_sha256=blind_hash, gate=GATE, gate_sha256=sha(verified(device.GATE, GATE)),
                           measure=MEASURE, measure_sha256=measure_hash, support=support_counts,
                           projections='paired includes schedule mismatches; proxy and moving apply §9 restrictions',
                           fresh='fixed S3(b) diagnostic, 1 guard interruption, no power for magnitude success')
    return data


def measured(data):
    frozen = verified(record.FROZEN_EDIT, FROZEN)
    result = parse(frozen)
    rows = [row for row in data['rows'] if row['cohort'] == 'F']
    for prediction, row in zip(result['predictions'], rows, strict=True):
        require(prediction['id'] == row['id'] and prediction['pred_pct'] == row['prices']['traffic'], 'F edit mismatch')
        prediction.update(measured_delta=row['observed'], floor_pct=row['floor'], bitwise_differences=row['differences'],
                          measured_evidence=row['evidence'], interrupted_attempt=row['interrupted_attempt'])
    return dict(result, id='codex-origami-measured', status='diagnostic; not a deployment rule',
                forecast_commit=FROZEN, forecast_sha256=sha(frozen), gate_commit=GATE, measurement_commit=MEASURE,
                costs='same kernel and launch; no extra memory, code object or packing; descriptor/API time excluded',
                score_sha256=sha(SCORES.read_bytes()))


def run(write):
    data = document()
    score.report(SCORES, data, write)
    publish(RESULT, encode(measured(data)), write)
