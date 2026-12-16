#!/usr/bin/env python3
"""Usage: codex_review_retrograph.py e6bef3f4fed e8bd203fe77. Verify viewer joins and row-specific edit identity."""

import argparse
from collections import Counter
import json
import subprocess

from codex_review_corefolds import cell_of, load
from codex_review_corev3 import Snapshot, identifiers, keyed, require, strict_json, unique
from codex_review_overlay import schema


def read(snapshot, path):
    def reject(value):
        raise ValueError(value)

    return json.loads(snapshot.text('graph/' + path + '.json'), object_pairs_hook=unique, parse_constant=reject)


def index(items):
    return {name: record for (name,), record in keyed(items, 'id').items()}


def references(record, nodes, edges, prefix=''):
    for field, catalog in [('node_ids', nodes), ('edge_ids', edges)]:
        keys = record[prefix + field]
        require(len(set(keys)) == len(keys) and set(keys) <= catalog.keys(), (field, set(keys) - catalog.keys()))


def snapshots(snapshot, subdir, prefix):
    names = subprocess.check_output(['git', 'ls-tree', '--name-only',
                                     f'{snapshot.rev}:polymorphic-tensile/graph/{subdir}'], text=True)
    for filename in sorted(names.splitlines()):
        if filename.startswith(prefix) and filename.endswith('.json'):
            document = read(snapshot, subdir + '/' + filename[:-5])
            require(document['id'] == filename[:-5], filename)
            yield document


def endpoints(model, row, entry):
    def state(base, edit):
        result, _, refused = model.apply_edit(base, model.parse_edit(edit))
        require(not refused, (row['mid'], refused))
        return result

    def identity(cell):
        return model.final_action(cell), tuple(cell.get(key) for key in
              ('MT0', 'MT1', 'DU', 'prepacked', 'panel_pitch', 'GA', 'GSU_inc', 'SU'))

    base = state(cell_of(row, False), entry['base_edit'])
    return identity(base), identity(state(base, entry['edit']))


def canonical(snapshot, model):
    failures = schema(snapshot)
    graph = read(snapshot, 'graph-v2')
    nodes = read(snapshot, 'param-graph')['nodes'] | index(graph['nodes'])
    edges = index(graph['edges'])
    patterns = list(snapshots(snapshot, 'patterns', 'graph-core-'))
    for pattern in patterns:
        for side in ('trigger', 'compensation'):
            references(pattern[side], nodes, edges)
    require(len(patterns) == 10, 'pattern roster')
    ledger = identifiers(snapshot, 'measurements')
    forecasts = {mid: row for mid, row in identifiers(snapshot, 'eval/predictions').items() if row['usable'] == '1'}
    folds = {label: item for (label,), item in keyed(strict_json(snapshot, 'folds'), 'fold').items()
             if label.startswith('LOCO:')}
    counts, shifted, changed = Counter(), Counter(), Counter()
    examples = {}
    for doc in snapshots(snapshot, 'edits', 'graph-core-retro-'):
        require(doc['status'].startswith('retrodiction'), doc['id'])
        fold = folds.pop(doc['fold'])
        counts['folds'] += 1
        require(all(doc[field] == fold[field] for field in ('n_test', 'purged_shared_source', 'purged_same_problem')),
                doc['fold'])
        require(doc['constants'] == {key: info['constants'] for key, info in fold['arms'].items()}, doc['id'])
        require(sum(entry['n'] for entry in doc['edits']) == doc['n_test'], doc['id'])
        for entry in doc['edits']:
            references(entry, nodes, edges)
            references(entry, nodes, edges, 'base_')
            counts['groups'] += 1
            role = entry['edit_id']
            require(entry['n'] == len(entry['predictions']), role)
            for point in entry['predictions']:
                mid = point['mid']
                counts['rows'] += 1
                row, forecast = ledger[mid], forecasts.pop(mid)
                require(role == row['edit_id'] and doc['fold'] == 'LOCO:' + forecast['family'], mid)
                require(all(point[field] == row[field] for field in ('shape', 'N', 'dtype', 'noise_pct')), mid)
                require(all(point[f'pred_{arm}_pct'] == float(forecast[f'loco_{arm}_pct'])
                            for arm in ('anchored', 'structure')), mid)
                require(point['meas_pct'] == float(row['meas_pct']) and
                        point['noise_is_floor'] == (forecast['noise_is_floor'] == '1'), mid)
                if (entry['base_edit'], entry['edit']) != (row['base_edit'], row['edit']):
                    shifted[role] += 1
                    if endpoints(model, row, row) != endpoints(model, row, entry):
                        changed[role] += 1
                        examples.setdefault(role, (mid, entry['base_edit'], entry['edit'], row['base_edit'], row['edit']))
    require(not forecasts and not folds and counts['folds'] == 9, 'missing retrospective record')
    print('retro', dict(counts), 'wrong text', sum(shifted.values()), dict(shifted),
          'changed endpoint', sum(changed.values()), dict(changed))
    for role, sample in sorted(examples.items()):
        print('example', role, *sample)
    return failures + sum(shifted.values())


def independent(snapshot):
    base = read(snapshot, 'edits/codex-graph-recovery')
    require(base['schema_version'] == 'codex.delta/1', 'native schema')
    nodes, edges, edits, patterns = [index(base[key]) for key in ('nodes', 'edges', 'edits', 'patterns')]
    for item in [*edits.values(), *patterns.values()]:
        references(item, nodes, edges)
    for pattern in patterns.values():
        require(pattern['trigger_edge_id'] in edges and pattern['compensation_edit_id'] in edits, pattern['id'])
    print('independent nodes, edges, edits, patterns', len(nodes), len(edges), len(edits), len(patterns))
    scopes = {'graph/edits/codex-graph-recovery.json': (nodes, edges)}
    for name in ('external', 'cap', 'repeat', 'window'):
        path = 'edits/codex-graph-' + name
        extension = read(snapshot, path)
        old_nodes, old_edges = scopes[extension['base']]
        added_nodes, added_edges = [index(extension.get(key, [])) for key in ('nodes', 'edges')]
        require(not (old_nodes.keys() & added_nodes.keys() or old_edges.keys() & added_edges.keys()), name)
        nodes, edges = old_nodes | added_nodes, old_edges | added_edges
        scopes['graph/' + path + '.json'] = nodes, edges
        for edge in edges.values():
            require(edge['source'] in nodes and edge['target'] in nodes, edge['id'])
            if edge['type'] in ('performance', 'substitution'):
                require(all(edge[key] for key in ('sign', 'magnitude', 'regime', 'provenance')), edge['id'])
        references(extension, nodes, edges)
        for operation in extension['ops']:
            if isinstance(operation, dict) and 'edge_id' in operation:
                require(operation['edge_id'] in edges, name)
        for link in extension.get('paths', []):
            references(link, nodes, edges)
        print(name, len(extension['node_ids']), len(extension['edge_ids']), len(extension.get('paths', [])))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('core')
    parser.add_argument('peer')
    args = parser.parse_args()
    source = Snapshot(args.core)
    with load(source) as exported:
        issues = canonical(source, exported)
    independent(Snapshot(args.peer))
    raise SystemExit(int(bool(issues)))
