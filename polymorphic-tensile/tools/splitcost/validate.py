"""Usage: imported by splitcost.protocol; verify both the frozen units and the numerical graph contracts."""

import math

from graph_origami.evidence import encode, require, sha
from splitcost.trace import hashes


def positive(value):
    return type(value) in (float, int) and math.isfinite(value) and value > 0


def check(row, frame, gate, forecast):
    expected = hashes(frame, row)
    require(all(forecast.get(field) == gate[field] == row[field] for field in ('uid', 'index', 'symbol', 'body'))
            and isinstance(forecast.get('index'), int) and not isinstance(forecast['index'], bool)
            and forecast['index'] >= 0 and forecast['packets'] == expected
            and gate['packets'] == expected and forecast['capture_sha256'] == sha(encode(gate))
            and all(gate[key] == row[key] for key in ('id', 'lane', 'source', 'problem', 'padded')), 'identity mismatch')
    before, after = forecast['before'], forecast['after']
    baseline, edited = before['cycles'], after['cycles']
    arms = {'stock', 'ext'} if row['role'] == 'probe' else set(frame['methods']) - {'zero'}
    if row['role'] == 'test' and 'ext+round' in baseline:
        arms.add('ext+round')
    require(baseline.keys() == edited.keys() == forecast['delta_cycles'].keys() == arms
            and forecast['delta_pct'].keys() == arms | {'zero'} and encode(forecast['delta_pct']['zero']) == encode(0.),
            'missing or unknown forecast arm')
    for method in arms:
        require(positive(baseline[method]) and positive(edited[method]), 'invalid price')
        difference = edited[method] - baseline[method]
        change = 100 * difference / baseline[method]
        require(math.isfinite(change) and change > -100 and forecast['delta_cycles'][method] == difference
                and forecast['delta_pct'][method] == change, 'unpaired price')
    for endpoint, parts in ((before, 1), (after, row['parts'])):
        launch = endpoint['launch']
        require(launch['parts'] == parts and launch['grid'] == row['tiles'] * parts and launch['warm'] is True
                and not any(launch['stagger'].values()) and not launch['dynamic'] and not launch['work_stealing']
                and launch['reduction'] == ('parallel' if parts > 1 else None), 'wrong physical path')
    require(before['native_post'] == 0 and positive(after['native_post']) and edited['ext'] > after['native_post'],
            'invalid native post')
    if row['role'] == 'probe':
        components = dict(D=baseline['ext'], M=edited['ext'] - after['native_post'], C=edited['ext'])
        scale = {'gfx942': 2100., 'gfx1201': 2970.}[row['arch']]
        require(encode(components) == encode(forecast['component_cycles']) and
                encode({key: value / scale for key, value in components.items()}) == encode(forecast['predicted_us']),
                'invalid D/M/C prices')
    else:
        require(baseline['ext'] == baseline['ext+cost'], 'charged direct endpoint')


def forecast_set(frame, role, gate, freeze):
    require(freeze['schema'] == 'splitcost/freeze/1' and freeze['role'] == role == gate['role']
            and gate['plan_sha256'] == freeze['plan_sha256'] and freeze['gate_sha256'] == sha(encode(gate)),
            'forecast/gate digest mismatch')
    accepted, denied = freeze['forecasts'], freeze['refused']
    rows = [row for row in frame['rows'] if row['role'] == role]
    ids = {row['id'] for row in rows}
    require(len(ids) == len(rows) and ids == accepted.keys() | denied.keys() == gate['passed'].keys() | gate['refused'].keys()
            and accepted.keys().isdisjoint(denied) and gate['passed'].keys().isdisjoint(gate['refused'])
            and accepted.keys() <= gate['passed'].keys() and all(denied.get(key) == reason for key, reason in gate['refused'].items())
            and all(denied[key] in ('stock_rejected', 'no-admitted-probe-fit') for key in denied.keys() - gate['refused'].keys()),
            'missing, extra, duplicate or conflicting outcomes')
    for row in rows:
        case = row['id']
        if case in accepted:
            check(row, frame, gate['passed'][case], accepted[case])
