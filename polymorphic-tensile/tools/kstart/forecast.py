#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools:tools/demand:$BUILD/py python3 -B -m kstart.forecast PANEL GATE_RAW [--write]."""

from collections import Counter
from math import isfinite
import sys

from graph_origami.evidence import ROOT, encode, parse, publish, require, sha, verified
from kstart.admission import preflight
from kstart.dispatch import checked
from kstart.frame import PATTERNS
from kstart.identify import bitwise
from kstart.model import price
from kstart.register import EDITS, graph
from kstart.registry import STORE
from kstart.statistics_panel import METHODS
from kstart.worker import IDENTITY


def validation(row, data):
    outputs = data['outputs']
    require(data['packets'] == row['packets'] and not data['blocks'] and not data['host']
            and all(outputs[f'{pattern}:0'] == outputs[f'{pattern}:2']
                    and outputs[f'{pattern}:1'] == outputs[f'{pattern}:3'] for pattern in PATTERNS),
            'gate, incumbent or control changed')
    off, on, control = (bitwise(outputs, arm) for arm in (0, 1, 3))
    require(on == control == dict(rows=0, cols=0), 'USO or control is not bitwise clean')
    return dict(off=off, on=on, control=control, control_matches_on=True, spread_matches_off=True,
                general_changed=outputs['general:0']['digest'] != outputs['general:1']['digest'])


def forecast(row, kernel, data, rates):
    item = dict(key={key: row[key] for key in IDENTITY}, axis=row['axis'], starts=row['starts'],
                refusal=data['refusal'])
    if data['refusal'] is not None:
        return item
    item.update(identity=data['identity'], version=data['version'], validation=validation(row, data))
    axes = price(row, kernel, data['packets'], rates)
    require(list(axes) == [row['axis']], 'not the registered OFF axis')
    pair = axes[row['axis']]
    endpoints = pair['endpoints']
    require(len(endpoints['spread']['starts']) == row['starts'] >= 2 and all(
        len(endpoints[key]['starts']) == 1 and endpoints[key]['starts'][0][0] == 0 for key in ('control', 'on')),
        'wrong start support')
    item.update(pair)
    if pair['refusal'] is not None:
        require(pair['refusal'] == 'stock_rejected', 'unexpected price failure')
        return item
    prices = pair['delta_pct']
    require(set(prices) == set(METHODS) and all(isfinite(value) and value > -100 for value in prices.values())
            and prices['zero'] == 0 and prices['kstart'] == prices['ext'] and all(
                endpoint['rate'] is None and endpoint['cycles']['kstart'] == endpoint['cycles']['ext']
                for endpoint in endpoints.values()), 'null term drift')
    item.update(sham_pct=dict.fromkeys(METHODS, 0.), zero_normalized=dict(before=1., after=1.))
    return item


def build(panel_pin, raw_pin):
    gates = checked('gate', panel_pin, raw_pin)
    panel_raw = verified(STORE / 'panel.json', panel_pin)
    panel = parse(panel_raw)
    rows = [forecast(row, panel['kernels'][row['uid']], gates[row['id']], panel['rates']) for row in panel['rows']]
    counts = Counter(item['refusal'] or 'priced' for item in rows)
    freeze = dict(schema='codex-kstart/forecast/1', panel=panel_pin, plan_sha256=sha(panel_raw), gate=raw_pin,
                  gate_sha256=sha(verified(STORE / 'gate-raw.json', raw_pin)), method=panel['method'],
                  constants=panel['constants'], rates=panel['rates'], constants_sha256=panel['constants_sha256'],
                  sources={name: sha((ROOT / name).read_bytes()) for name in
                           ('tools/kstart/forecast.py', 'tools/kstart/score.py')},
                  counts=dict(counts), rows=rows)
    require(len(preflight(panel, 'measure', freeze)) == counts['priced'], 'wrong timed support')
    pairs = []
    for item in rows:
        key = dict(item['key'], axis=item['axis'], starts=item['starts'], refusal=item['refusal'])
        if item['refusal'] is None:
            key.update(spread=item['endpoints']['spread']['spread'], active_pct=item['delta_pct'],
                       sham_pct=item['sham_pct'], identity=item['identity'])
        pairs.append(key)
    edit = graph('freeze', dict(panel=panel_pin, gates=raw_pin, forecast='graph/origami/kstart/forecast.json',
                                sha256=sha(encode(freeze)), constants=panel['constants']),
                 dict(path='USO1 -> packed StaggerU=0 -> Q=0; Origami(after)-Origami(before), same body',
                      signed_log_rate=panel['rates'], pairs=pairs, control='one start to USO1; no spread change'))
    return freeze, edit, gates


if __name__ == '__main__':
    require(len(sys.argv) in (3, 4) and sys.argv[3:] in ([], ['--write']), __doc__)
    freeze, edit, gates = build(*sys.argv[1:3])
    for path, payload in [(STORE / 'forecast.json', freeze), (EDITS / 'codex-kstart-freeze.json', edit)]:
        publish(path, encode(payload), bool(sys.argv[3:]))
    print(freeze['counts'])
    for item in freeze['rows']:
        print(item['key']['index'], item['axis'], item['refusal'] or item['delta_pct'])
