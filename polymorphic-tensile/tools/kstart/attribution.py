#!/usr/bin/env python3
"""Usage: python3 -B -m kstart.attribution [--write] (CPU-only explanation of K7; no timings)."""

from collections import Counter
from math import isfinite
import sys

from demand.forecast import capture_launch
from demand.roofs import reader
from graph_origami import backend, extensions
from graph_origami.evidence import GRAPH, encode, parse, publish, require, sha, verified
from kstart.admission import preflight
from kstart.gates import LOST
from kstart.registry import BASE, STORE


FREEZE = 'b812956bfa6c4f1524f549c2f8323bcd8ca6ff6d'


def explain():
    forecast = verified(STORE / 'forecast.json', FREEZE)
    freeze = parse(forecast)
    plan = verified(STORE / 'panel.json', freeze['panel'])
    require(sha(plan) == freeze['plan_sha256'], 'different panel')
    panel = parse(plan)
    support = preflight(panel, 'measure', freeze)
    graph = parse(verified(GRAPH, BASE))
    for suffix in ('py', 'cpp'):
        verified('tools/demand/roofs.' + suffix, BASE)
    api = backend.binding(BASE)
    trace = reader(api)
    rows = []
    for case, item in zip(panel['rows'], freeze['rows'], strict=True):
        row = dict(id=case['id'], uid=case['uid'], index=case['index'], refusal=item['refusal'])
        rows.append(row)
        if case['id'] not in support:
            require(item['refusal'] == LOST and 'endpoints' not in item, 'not a T11 exclusion')
            continue
        recipe = panel['kernels'][case['uid']]['recipe']
        cells = backend.close(recipe, case['cell'], case['base'], case['edit'], graph, revision=BASE)
        for role, cell, packet in zip(('spread', 'on'), cells[:2], case['packets'][:2], strict=True):
            endpoint = item['endpoints'][role]
            decoded, physical, launch = capture_launch(packet, case['launch'], recipe, cell)
            inputs = backend.arguments(physical, cell)
            require(sha(encode(inputs)) == endpoint['arguments_sha256'] and decoded == endpoint['packet']
                    and launch == endpoint['launch'] and sha(bytes.fromhex(packet)) == endpoint['packet_sha256'],
                    'frozen launch or inputs changed')
            args = backend.native(inputs, revision=BASE)
            result = api.estimate_with_mechanisms(*args, extensions.options(api, launch, 'all'))
            require(result.cycles == endpoint['cycles']['ext'] and result.stock_cycles == endpoint['cycles']['stock']
                    and extensions.observations(result, cell, 'all', launch) == endpoint['observables'], 'price drift')
            values = trace.terms(*args, result)
            require(all(isfinite(value) and value >= 0 for value in values) and values[3] == max(values[:3]) > 0,
                    'unexplained native service')
            row[role] = dict(zip(('l2', 'mall', 'dram', 'service'), values, strict=True))
    return dict(freeze=FREEZE, forecast_sha256=sha(forecast), native=BASE,
                units='Origami memory cycles per K iteration, not hardware measurements', rows=rows)


if __name__ == '__main__':
    require(sys.argv[1:] in ([], ['--write']), __doc__)
    report = explain()
    admitted = [row for row in report['rows'] if not row['refusal']]
    print('dominant', Counter(name for row in admitted for role in ('spread', 'on')
                              for name in ('l2', 'mall', 'dram') if row[role][name] == row[role]['service']))
    print('changed', [(row['index'], name) for row in admitted for name, value in row['spread'].items()
                      if value != row['on'][name]])
    publish(STORE / 'attribution.json', encode(report), bool(sys.argv[1:]))
