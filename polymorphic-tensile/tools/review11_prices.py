#!/usr/bin/env python3
"""Usage: python3 -B tools/review11_prices.py [REGISTRATION PANEL FORECAST_REVISION PATH] (no labels)."""

from collections import Counter, defaultdict
import json
from math import ceil, isclose, isfinite
from statistics import median
import sys

from review9_clock import blob, require, sha


def controls():
    report = json.loads(blob('ed26ddb0dcc', 'graph/edits/codex-add11-traffic.json'))
    evidence = report['evidence']
    observations = blob('ed26ddb0dcc', 'graph/add11/traffic-observed.jsonl')
    prices = json.loads(blob('e3ea9f4f04e', 'graph/edits/codex-add11-traffic-forecast.json'))['predicted_delta']
    observed = {item['case']: item for item in map(json.loads, observations.splitlines())}
    require(sha(observations) == evidence['sha256'] and observed.keys() == prices.keys() and
            len(observed) == len(observations.splitlines()) == 2648, 'P3 data')
    counts = Counter((prices[key]['ga'], bool(item['invalid'])) for key, item in observed.items())
    launch = [median(control['launch_us']) for run in evidence['runs'].values() for control in run['controls'].values()]
    require(len(launch) == 45 and sum(not row['invalid'] for row in observed.values()) ==
            report['measured_delta']['groups']['all']['valid'], 'control or refusal accounting')
    stream = json.loads(blob('268675db651', 'graph/busyrate9/stream.json'))['stream_us'][-1]
    require(stream['bytes'] == 256 << 20, 'stream size')
    rate = (9 / 4) * stream['bytes'] / (stream['consecutive']['median'] - 2 * stream['control']['median'])
    print('P3 GA/invalid', counts, 'bytes/us', rate, 'launch us', median(launch))
    return rate, median(launch)


def check_pa(rows, price, components, packets):
    rate, launch = controls()
    require((rate, launch, 2100) == tuple(price['rates'][key] for key in
            ('bytes_per_us', 'launch_us', 'cycles_per_us')), 'rate drift')
    require(sha(components) == price['components_sha256'], 'component digest')
    methods = price['methods']
    costs = {item['case']: item for item in map(json.loads, components.splitlines())}
    require(costs.keys() == price['rows'].keys() and len(costs) == len(components.splitlines()), 'component IDs')
    images = defaultdict(list)
    for line in packets.decode().splitlines():
        case, arm, *_, image = line.split()
        images[case, arm].append(sha(bytes.fromhex(image)))
    for case, cost in costs.items():
        row = rows[case]
        before, after = [cost['arms'][arm] for arm in 'ST']
        require(all(cost['arms'][arm]['packet_sha256'] == images[case, arm] for arm in 'ST'), case)
        helper = int(row['ga'] == 2)
        cell = row['cell']
        payload = 4 * cell['M'] * cell['N'] * cell['batch'] * (1 + helper)
        require(cost['PA']['partial_bytes'] == dict(write_main=payload, read_post=payload * helper,
                read_main=payload * (1 - helper), post=helper), case)
        debit = after['epilogue'] + after['post'] - before['epilogue']
        edited = after['fp'] - debit + 2100 * (2 * payload / rate + helper * launch)
        for arm, value in [('S', before['fp']), ('T', edited)]:
            cycles = price['rows'][case]['cycles'][arm]
            require(cost['PA'][arm] == cycles[methods.index('PA')] == value, case)
            if 'Fp' in methods:
                require(cost['arms'][arm]['fp'] == cycles[methods.index('Fp')], case)


def check_fp8(frame, rows, price, revision, components):
    import numpy as np

    raw = blob(revision, components)
    require(price['methods'] == ['F0', 'Fp', 'Fp-reuse', 'Fp8', 'F2', 'F2+GA3', 'zero'] and
            price['calibration'] == frame['calibration'] and sha(raw) == price['components_sha256'], 'FP8 inputs')
    measured = blob('4fc318fa855', 'graph/cover11/fp8-array-rates.json')
    previous = blob('268675db651', 'graph/busyrate9/array-rates.json')
    require(sha(measured) == frame['calibration']['sha256'] and
            sha(previous) == price['profiles']['array-rates.json'], 'profile drift')
    profiles = {name: json.loads(data)['profiles'] for name, data in [('fp8', measured), ('reuse', previous)]}
    bills = {item['case']: item['arms'] for item in map(json.loads, raw.splitlines())}
    require(rows.keys() == bills.keys() and len(rows) == len(raw.splitlines()), 'component coverage')
    for case, row in rows.items():
        cell = row['cell']
        padded = 2 * row['tiles'] * cell['MT0'] * cell['MT1'] * ceil(cell['K'] / cell['DU']) * cell['DU']
        for arm, parts in [('S', row['natural']), ('T', row['parts'])]:
            bill = bills[case][arm]
            cycles = price['rows'][case]['cycles'][arm]
            require(cycles[4] + bill['refill']['cycles'] == cycles[5] and bill['pressure'] is None, case)
            load = 512 * bill['misses'] / padded
            for name, profile in profiles.items():
                curve = [np.interp(load, [0, .5, 1, 4], col) for col in zip(*(knot['ghz'] for knot in profile))]
                rate = np.interp(row['tiles'] * parts, [76, 152, 228, 304], curve)
                require(load == bill[name]['pressure'] and isclose(rate, bill[name]['ghz'], rel_tol=1e-12), case)


def audit(registration='cd3f096fb2b', panel='A', revision='9130e06b68b', path='graph/add11/a-prices.json'):
    prefix = 'graph/eval11/' + panel.lower() + '-'
    plan, packets = [blob(registration, prefix + suffix) for suffix in ('plan.json', 'packets.tsv')]
    frame = json.loads(plan)
    rows = {row['id']: row for row in frame['rows']}
    raw = blob(revision, path)
    price = json.loads(raw)
    registry = json.loads(blob(revision, 'orchestration/ledger/frozen.json'))
    require(registry['polymorphic-tensile/' + path]['sha256'] == sha(raw) and
            price['plan_sha256'] == sha(plan) and price['packets_sha256'] == sha(packets), 'freeze inputs')
    methods = price['methods']
    require(methods[-1] == 'zero' and len(methods) == len(set(methods)), 'method order')
    additions = 'PA' in methods
    expected = {case for case, row in rows.items() if not additions or row['natural'] == 1}
    require(expected == price['rows'].keys() and not price.get('refusals'), 'forecast coverage')
    for case, item in price['rows'].items():
        row = rows[case]
        require(all(item[key] == row[key] for key in ('uid', 'symbol', 'body', 'problem', 'ga', 'natural', 'parts')), case)
        left, right = [item['cycles'][arm] for arm in 'ST']
        for values in (left, right):
            require(len(values) == len(methods) - 1 and all(isfinite(value) and value > 0 for value in values), case)
            if panel == 'L13':
                require(row['extension'] == 'x4m' and {row['cell'][side] for side in ('dtype', 'dtypeB')} ==
                        {'fp8', 'f16'} and (row['ga'], row['natural'], row['parts']) == (2, 1, 2), case)
            elif row['cell']['dtype'] in ('fp8', 'bf8', 'i8', 'f32') and 'Fp' in methods:
                require(values[methods.index('Fp')] == values[methods.index('F0')], case)
        vector = [100 * (after / before - 1) for before, after in zip(left, right, strict=True)] + [0.]
        require(vector == item['delta_pct']['gsu_strict']['edit'], case)
    if additions:
        check_pa(rows, price, blob(revision, path.replace('-prices.json', '-components.jsonl')), packets)
    if panel in ('L4', 'L11', 'L12'):
        check_fp8(frame, rows, price, revision, path.rsplit('/', 1)[0] + '/' + panel.lower() + '-components.jsonl')
    if panel in ('L5', 'L6', 'L8', 'L9', 'L13'):
        require(methods == ['F0', 'Fp', 'F2', 'F2+GA3', 'zero'], 'unexpected five-arm forecast')
    print(panel, sha(raw), len(expected), methods)
    return price


if __name__ == '__main__':
    audit(*sys.argv[1:])
