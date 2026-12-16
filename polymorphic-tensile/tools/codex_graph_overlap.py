#!/usr/bin/env python3
"""Usage: python3 tools/codex_graph_overlap.py [--footprint | --interval] [--check] (freeze only).

Only geometry and action reach the predictor. These historical panels have
already been seen; committing before reduction is not a blind experiment.
"""

import argparse
import hashlib
import json
from collections import Counter
from dataclasses import asdict

from codex_graph_evidence import OUT, ROOT, Regime, check, csv_rows, publish, table
from codex_graph_model import envelope, overlap
from codex_graph_schema import EDGES, edge, links


LEDGER_SHA = 'ffa844cb8fd661507afa745279dd591fe25028f2b1e242da65bad4a91ee2398d'
PLAN = OUT / 'overlap-plan.csv'
RECORD = ROOT / 'graph/edits/codex-graph-overlap.json'
FOOTPRINT_PLAN = OUT / 'footprint-plan.csv'
FOOTPRINT_RECORD = ROOT / 'graph/edits/codex-graph-footprint.json'
INTERVAL_PLAN = OUT / 'interval-plan.csv'
INTERVAL_RECORD = ROOT / 'graph/edits/codex-graph-interval.json'


def forecast(footprint=False, interval=False):
    source = OUT / 'measurements.csv'
    raw = source.read_bytes()
    check(hashlib.sha256(raw).hexdigest() == LEDGER_SHA, 'unexpected problem set')
    for row in csv_rows(source.name, raw):
        if row['scope'] not in ('test', 'control'):
            continue
        fields = {name: row[name] for name in ('mt', 'dtype', 'layout', 'arch')}
        fields.update({name: int(row[name]) for name in ('rows', 'cols', 'depth', 'cu', 'batch', 'stagger',
                                                         'mapping', 'shift', 'gsu', 'grid', 'ws_bytes')})
        cell = Regime(**fields, auto_gsu=row['auto_gsu'] == 'True')
        path = envelope(cell, row['edit']) if interval else overlap(cell, row['edit'], footprint=footprint)
        yield dict(key='/'.join(row[name] for name in ('study', 'cell', 'edit')), line=row['_line'],
                   case=row['case'], scope=row['scope'], action=row['edit'], **asdict(path), predicted_pct=path.delta())


def extension(actions):
    names = dict(MathIssue='Padded math issue time', MemoryService='Contended read service',
                 PhaseWindow='Shared K interval', CriticalResource='Exposed concurrent service')
    nodes = [dict(id=name, kind='mechanism', label=label) for name, label in names.items()]
    regime = 'gfx1201 single-batch TN, unsplit incumbent'

    def link(key, source, target, formula, sign=None):
        return edge('overlap.' + key, source, target, 'performance' if sign else 'derivation',
                    'overlap', regime, formula, sign)

    extra = [link('slots', 'TileGrid', 'MathIssue', 'ceil(tiles/CU)*CU issued slots'),
             link('balance', 'CU', 'MathIssue', 'balance=CU*2*512*2.97e9/640e9 scenario; graph_edit.py:problem_of'),
             link('macs', 'DepthU', 'MathIssue', '2*slots*MT0*MT1*DU*ceil(K/DU) operations'),
             link('volume', 'OperandBytes', 'MathIssue', 'ops/(balance*compulsory_bytes)'),
             link('span', 'K_START_SPREAD', 'PhaseWindow', 'min(K,(starts-1)*DU*2^shift)'),
             link('bytes', 'OperandBytes', 'PhaseWindow', 'lag*shared_bytes_per_K/compulsory_bytes'),
             link('bound', 'PhaseWindow', 'MemoryService', 'cap the one-reload reuse charge by this window', '+'),
             link('reuse', 'Reuse', 'MemoryService', 'min(reuse,phase_window)', '+'),
             link('debt', 'Coincidence', 'MemoryService', 'one compulsory pass + 0.5*pressure + bounded reuse', '+'),
             link('read', 'MemoryService', 'CriticalResource', 'max(memory,math)', '+'),
             link('math', 'MathIssue', 'CriticalResource', 'max(memory,math)', '+'),
             link('time', 'CriticalResource', 'Latency', 'log(post/pre); retain separate serial costs', '+/-')]
    edges = {entry['id']: entry for entry in EDGES + extra}
    check(len(edges) == len(EDGES) + len(extra), 'duplicate edge')

    def endpoints(keys):
        return sorted({edges[key][field] for key in keys for field in ('source', 'target')})

    paths = []
    for action in sorted(actions):
        keys = links(action).split()
        if 'pressure' in keys:
            keys = [key for key in keys if key not in ('pressure', 'rtime')] + [entry['id'] for entry in extra]
        paths.append(dict(id='cx.overlap.' + action, action=action, node_ids=endpoints(keys), edge_ids=keys))
    keys = sorted({key for path in paths for key in path['edge_ids']})
    return dict(schema_version='codex.delta/1:extension/1', id='cx.overlap', session='codex-graph',
                base='graph/edits/codex-graph-recovery.json', nodes=nodes, edges=extra, paths=paths,
                node_ids=endpoints(keys), edge_ids=keys, regime=regime + '; CDNA uses unchanged trace',
                ops=[dict(op='add_node', node=name) for name in names] +
                    [dict(op='rewire_edge', edge_id='pressure', via='overlap.debt'),
                     dict(op='rewire_edge', edge_id='rtime', via='overlap.reuse')],
                graph_path='tools/codex_graph_model.py:overlap,Overlap.delta',
                scope='retrospective, outcome-informed mechanism, zero fitted coefficients, no new timings',
                unit='latency percent vs declared reference; negative faster', ledger_sha256=LEDGER_SHA,
                predicted_delta='graph/codex/overlap-plan.csv:predicted_pct',
                measured_delta='graph/codex/measurements.csv:delta_pct', evidence='graph/codex/measurements.csv:source',
                join='line -> ledger physical row; key = study/cell/edit; action -> paths.action')


def footprint_extension(actions):
    base = extension(actions)
    check(json.loads(RECORD.read_text()) == base, 'overlap path drift')
    node = dict(id='ReadFootprint', kind='mechanism', label='All possible byte classes in one workgroup K step')
    extra = [edge('footprint.' + name, source, node['id'], 'derivation', 'rdna_service', 'single-batch dense TN', term)
             for name, source, term in (
                 ('start', 'K_START_SPREAD', 'tile origin + panel gap + K start or split offset'),
                 ('run', 'DepthU', 'DU*input_word contiguous bytes per row'),
                 ('rows', 'TileGrid', 'full macro-tile rows, conservative also at boundaries'),
                 ('stride', 'OperandBytes', 'K*word between dense rows'),
                 ('strip', 'StripA', 'DU*word between adjacent A strips'),
                 ('pitch', 'PitchB', 'K*word + 256 for pitched B'))]
    extra += [edge('footprint.pairs', node['id'], 'Coincidence', 'performance', 'forced_coincidence',
                   'co-issued groups at their first K step',
                   'sum_j singleton_count[j]*(singleton_count[j]-1)/(n*(n-1)); unresolved pairs cost zero', '+/-'),
              edge('footprint.weight', 'OperandBytes', 'Coincidence', 'derivation', 'rdna_service',
                   'same panel model as overlap', 'operand fraction / opposite tile count; no gcd multiplier')]
    edges = {link['id']: link for link in EDGES + base['edges'] + extra}
    check(len(edges) == len(EDGES) + len(base['edges']) + len(extra), 'edge name collision')

    def endpoints(keys):
        return sorted({edges[key][field] for key in keys for field in ('source', 'target')})

    paths = []
    for path in base['paths']:
        action = path['action']
        keys = [key for key in path['edge_ids'] if key not in ('pairs', 'weight')]
        if 'overlap.debt' in keys:
            keys.extend(link['id'] for link in extra if link['source'] not in ('StripA', 'PitchB') or
                        link['source'] in path['node_ids'])
        paths.append(dict(id='cx.footprint.' + action, action=action, node_ids=endpoints(keys), edge_ids=keys))
    keys = sorted({key for path in paths for key in path['edge_ids']})
    return dict(base, id='cx.footprint', base='graph/edits/codex-graph-overlap.json', nodes=[node], edges=extra,
                node_ids=endpoints(keys), edge_ids=keys, paths=paths,
                ops=[dict(op='add_node', node=node['id']), dict(op='rewire_edge', edge_id='pairs', via='footprint.pairs'),
                     dict(op='rewire_edge', edge_id='weight', via='footprint.weight')],
                graph_path='tools/codex_graph_model.py:forced_coincidence,rdna_service,overlap,Overlap.delta',
                predicted_delta='graph/codex/footprint-plan.csv:predicted_pct')


def interval_extension(actions):
    base = footprint_extension(actions)
    check(json.loads(FOOTPRINT_RECORD.read_text()) == base, 'footprint path drift')
    node = dict(id='SignedServiceInterval', kind='mechanism', label='Edit cost under uncertain co-issue and reuse')
    extra = [edge('interval.possible', 'ReadFootprint', 'Coincidence', 'performance', 'coincidence_bounds',
                  'same-step phase ambiguity', 'count ordered pairs with nonempty class intersection / n(n-1)', '+'),
             edge('interval.reload', 'Reuse', 'MemoryService', 'performance', 'overlap',
                  'unknown eviction', 'allow [0,min(reuse,phase_window)]', '+'),
             edge('interval.ratio', 'CriticalResource', node['id'], 'performance', 'envelope',
                  'distinct paths', 'ratio in [low_edit/high_native, high_edit/low_native]', '+/-'),
             edge('interval.layout', 'Locality', node['id'], 'derivation', 'envelope',
                  'layout edits', 'compose serial locality before projection'),
             edge('interval.traffic', 'Traffic', node['id'], 'derivation', 'envelope',
                  'split or conversion', 'compose serial traffic before projection'),
             edge('interval.projection', node['id'], 'Latency', 'performance', 'Envelope.delta',
                  'RDNA only', 'project 0% onto the latency interval; identities stay at zero', '+/-')]
    ancestor = extension(actions)
    edges = {link['id']: link for link in EDGES + ancestor['edges'] + base['edges'] + extra}
    check(len(edges) == len(EDGES) + len(ancestor['edges']) + len(base['edges']) + len(extra), 'edge collision')

    def endpoints(keys):
        return sorted({edges[key][field] for key in keys for field in ('source', 'target')})

    paths = []
    removed = ('overlap.time', 'overlap.reuse', 'ltime', 'ttime')
    for path in base['paths']:
        keys = [key for key in path['edge_ids'] if key not in removed]
        if 'overlap.debt' in keys:
            keys.extend(link['id'] for link in extra if link['source'] in path['node_ids'] + [node['id']])
        paths.append(dict(id='cx.interval.' + path['action'], action=path['action'],
                          node_ids=endpoints(keys), edge_ids=keys))
    keys = sorted({key for path in paths for key in path['edge_ids']})
    return dict(base, id='cx.interval', base='graph/edits/codex-graph-footprint.json', nodes=[node], edges=extra,
                node_ids=endpoints(keys), edge_ids=keys, paths=paths,
                ops=[dict(op='add_node', node=node['id'])] + [dict(op='rewire_edge', edge_id=key, via=target)
                     for key, target in zip(removed, ('interval.ratio', 'interval.reload', 'interval.layout',
                                                      'interval.traffic'), strict=True)],
                graph_path='tools/codex_graph_model.py:class_mask,coincidence_bounds,envelope,Envelope.delta',
                predicted_delta='graph/codex/interval-plan.csv:predicted_pct',
                caution='conditional structural bounds, not confidence intervals or hardware guarantees')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--footprint', action='store_true')
    mode.add_argument('--interval', action='store_true')
    args = parser.parse_args()
    plan = list(forecast(args.footprint, args.interval))
    check(len({entry['key'] for entry in plan}) == len(plan) and
          Counter(entry['scope'] for entry in plan) == dict(test=720, control=16), 'forecast coverage')
    project, destination, manifest = extension, PLAN, RECORD
    if args.footprint:
        project, destination, manifest = footprint_extension, FOOTPRINT_PLAN, FOOTPRINT_RECORD
    if args.interval:
        project, destination, manifest = interval_extension, INTERVAL_PLAN, INTERVAL_RECORD
    record = project({entry['action'] for entry in plan})
    publish(destination, table(plan), args.check)
    publish(manifest, json.dumps(record, indent=2, allow_nan=False) + '\n', args.check)
    print(len(plan), 'forecasts; no fit or score')


if __name__ == '__main__':
    main()
