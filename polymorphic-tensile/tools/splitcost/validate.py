"""Usage: imported by splitcost.protocol; verify both the frozen units and the numerical graph contracts."""

import math

from graph_origami.evidence import ROOT, encode, require, sha
from splitcost.trace import hashes
from splitx.protocol import read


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
    if role == 'test':
        constants = read(ROOT / 'graph/splitcost/constants.json')
        require(freeze['support'].keys() == ids and sha(encode(constants)) == freeze['constants_sha256']
                and freeze['primary'] == frame['primary'] and freeze['controls'] == frame['methods']
                and freeze['secondary'] == 'ext+cost minus ext only after primary passes'
                and freeze['comparator'] == 'ext+round descriptive only'
                and freeze['resamples'] == frame['resamples'] and freeze['seed'] == frame['seed']
                and freeze['timing_lanes'] == {'gfx942': 'bare', 'gfx1201': 'local'}, 'wrong test scope')
    for row in rows:
        case = row['id']
        if case in accepted:
            check(row, frame, gate['passed'][case], accepted[case])
        if role == 'test':
            test_support(row, freeze, constants)


def test_support(row, freeze, constants):
    case = row['id']
    calibration = constants['arches'][row['arch']]
    elements = row['cell']['M'] * row['cell']['N']
    fields = dict(dense_bytes=row['workspace'], post_bytes=row['workspace'] + 2 * elements,
                  excess_bytes=row['workspace'] - 2 * elements)
    ranges = calibration['coverage']['admitted']['exact' if row['exact'] else 'transfer']['ranges']
    reasons = []
    for field, value in fields.items():
        low, high = ranges[field]['probe']
        if not low <= value <= high:
            reasons.append(field + (':below' if value < low else ':above'))
    require(freeze['support'][case] == dict(extrapolated=bool(reasons), outside=reasons, layout=row['layout'],
                                           K=row['cell']['K'], macro=row['macro'])
            and row['layout'] in calibration['layouts'] and row['lane'] == freeze['timing_lanes'][row['arch']],
            'incorrect byte support or placement')
    if case in freeze['refused']:
        return
    prices = freeze['forecasts'][case]
    rates = calibration['rates']
    after = prices['after']
    fields['extra_rounds'] = math.ceil(row['parts'] * row['tiles'] / row['slots']) - math.ceil(row['tiles'] / row['slots'])
    require(encode(fields) == encode(prices['features']) and rates['arch'] == row['arch'], 'wrong cost inputs')
    partial = after['cycles']['ext'] - after['native_post'] + rates['F'] + rates['R'] * fields['post_bytes']
    for method, key, field in [('ext+cost', 'W', 'excess_bytes'), ('ext+round', 'round', 'extra_rounds')]:
        if rates[key] is not None:
            require(math.isclose(after['cycles'][method], partial + rates[key] * fields[field], rel_tol=1.e-14)
                    and prices['before']['cycles'][method] == prices['before']['cycles']['ext'],
                    'wrong split service or comparator')
