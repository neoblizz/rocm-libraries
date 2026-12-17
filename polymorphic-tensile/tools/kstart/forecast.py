#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools:tools/demand:$BUILD/py python3 -B -m kstart.forecast PANEL GATE_RAW [--write]."""

from collections import Counter
from math import isfinite
import sys

from graph_origami.evidence import GRAPH, ROOT, encode, parse, publish, require, sha, verified
from kstart.admission import preflight
from kstart.frame import PATTERNS
from kstart.gates import BARE_GATE, LOST, checked
from kstart.identify import bitwise
from kstart.model import price
from kstart.register import EDITS, graph
from kstart.registry import BASE, STORE
from kstart.statistics_panel import METHODS
from kstart.worker import IDENTITY


def verify_tranche(combined, original):
    subset = [record for record in combined['attempts'] if record['begin']['pins']['key']['lane'] == 'bare']
    require(len(subset) == 10 and encode(original) == encode(dict(registration=combined['registration'],
                                                                lane='bare', attempts=subset)),
            'changed bare receipts')


def route(panel):
    raw = verified(GRAPH, BASE)
    base = parse(raw)
    existing = {edge['id']: edge for edge in base['edges']}
    links = ['clamp:USO1->StaggerU', 'clamp:USO1->StaggerUMapping', 'clamp:USO1->strideShift',
             'der:StaggerU->SU_eff', 'der:DepthU->SU_eff', 'der:strideShift->SU_eff',
             'der:GlobalSplitU->SU_eff', 'der:SU_eff->K_START_SPREAD', 'der:StaggerUMapping->K_START_SPREAD',
             'der:tiles0->K_START_SPREAD', 'der:tiles1->K_START_SPREAD', 'perf:StaggerU->K_START_SPREAD',
             'breaks:row', 'breaks:col']
    nodes = sorted({existing[link][side] for link in links for side in ('source', 'target')} | {'TIME'})
    candidate = dict(id='perf:K_START_SPREAD->TIME', source='K_START_SPREAD', target='TIME', type='perf',
                     sign='+/-', confidence='unrated', magnitude=dict(form='unpriced'), enabled=False,
                     regime=dict(arch='gfx942', cu=304, dtype='bf16', transpose='TN', batch=1, gsu=1,
                                 buffer_load=True, mapping=[0, 1], static_grid=True, matcher='Equality',
                                 release=panel['device']['libraries']['library/libhipblaslt.so']),
                     hypothesis=dict(form='log(T/ext) = -rate[axis] * Q', rate=panel['rates'],
                                     Q='(floor(K/DU)*DU/K) * (1 - sum(p_start**2))'),
                     null_policy='identity, not physical zero', incremental_log=0.,
                     provenance=[dict(type='code', at='tools/graph_origami/kstart.hpp:estimate_with_kstart'),
                                 dict(type='measurement', at='graph/origami/kstart/constants.json#axes',
                                      commit=panel['constants'], sha256=panel['constants_sha256'])])
    require(candidate['id'] not in existing and sha(raw) == panel['sources'][GRAPH]
            and panel['rates'] == dict(M=None, N=None), 'changed graph or rates')
    return dict(graph=GRAPH, schema=base['schema'], sha256=sha(raw), nodes=nodes, edge_ids=links,
                candidate=candidate, aggregation='joint_once', edit='add_node(USO,mode=1)')


def routed_edit(stage, evidence, prediction, measurement=None):
    path = prediction['route']
    record = graph(stage, evidence, prediction, measurement)
    record.update(nodes=path['nodes'], edges=[*path['edge_ids'], path['candidate']['id']], edit_ops=[path['edit']])
    return record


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
    gates = checked(panel_pin, raw_pin)
    gate_raw = verified(STORE / 'gate-raw.json', raw_pin)
    verify_tranche(parse(gate_raw), parse(verified(STORE / 'gate-bare-raw.json', BARE_GATE)))
    panel_raw = verified(STORE / 'panel.json', panel_pin)
    panel = parse(panel_raw)
    rows = [forecast(row, panel['kernels'][row['uid']], gates[row['id']], panel['rates']) for row in panel['rows']]
    counts = Counter(item['refusal'] or 'priced' for item in rows)
    require(counts[LOST] == 9 and all((item['refusal'] == LOST) == (item['key']['lane'] == 'scheduled')
                                      for item in rows), 'changed T11 exclusions')
    freeze = dict(schema='codex-kstart/forecast/1', panel=panel_pin, plan_sha256=sha(panel_raw), gate=raw_pin,
                  gate_sha256=sha(gate_raw), bare_gate=BARE_GATE, method=panel['method'],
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
    edit = routed_edit('freeze', dict(panel=panel_pin, gates=raw_pin, forecast='graph/origami/kstart/forecast.json',
                                      sha256=sha(encode(freeze)), constants=panel['constants']),
                       dict(path='USO1 -> packed StaggerU=0 -> Q=0; Origami(after)-Origami(before), same body',
                            route=route(panel), signed_log_rate=panel['rates'], pairs=pairs,
                            control='one start to USO1; no spread change'))
    return freeze, edit, gates


if __name__ == '__main__':
    require(len(sys.argv) in (3, 4) and sys.argv[3:] in ([], ['--write']), __doc__)
    freeze, edit, gates = build(*sys.argv[1:3])
    for path, payload in [(STORE / 'forecast.json', freeze), (EDITS / 'codex-kstart-freeze.json', edit)]:
        publish(path, encode(payload), bool(sys.argv[3:]))
    print(freeze['counts'])
    for item in freeze['rows']:
        print(item['key']['index'], item['axis'], item['refusal'] or item['delta_pct'])
