#!/usr/bin/env python3
"""Usage: python3 tools/codex_graph_overlap.py [--check] (freeze, no evaluation).

Only geometry and action reach the predictor. These historical panels have
already been seen; committing before reduction is not a blind experiment.
"""

import argparse
import hashlib
import json
from collections import Counter
from dataclasses import asdict

from codex_graph_evidence import OUT, ROOT, Regime, check, csv_rows, publish, table
from codex_graph_model import overlap
from codex_graph_schema import EDGES, edge, links


LEDGER_SHA = 'ffa844cb8fd661507afa745279dd591fe25028f2b1e242da65bad4a91ee2398d'
PLAN = OUT / 'overlap-plan.csv'
RECORD = ROOT / 'graph/edits/codex-graph-overlap.json'


def forecast():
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
        path = overlap(cell, row['edit'])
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


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    plan = list(forecast())
    check(len({entry['key'] for entry in plan}) == len(plan) and
          Counter(entry['scope'] for entry in plan) == dict(test=720, control=16), 'forecast coverage')
    record = extension({entry['action'] for entry in plan})
    publish(PLAN, table(plan), args.check)
    publish(RECORD, json.dumps(record, indent=2, allow_nan=False) + '\n', args.check)
    print(len(plan), 'forecasts; no fit or score')


if __name__ == '__main__':
    main()
