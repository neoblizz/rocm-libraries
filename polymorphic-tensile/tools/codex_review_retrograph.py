#!/usr/bin/env python3
"""Usage: codex_review_retrograph.py e6bef3f4fed e8bd203fe77. Verify viewer joins and row-specific edit identity."""

import argparse
from collections import Counter
import json
from math import expm1
import subprocess

from codex_review_corefolds import cell_of, load
from codex_review_corev3 import Snapshot, identifiers, keyed, replay, require, strict_json, unique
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


def binding(entry, point, group, row, line, path, patches):
    record = patches.pop((row['mid'],))
    expected = dict(mid=row['mid'], edit_id=row['edit_id'], old=[entry['base_edit'], entry['edit']],
                    base_edit=row['base_edit'], ops=row['edit'].split(';'),
                    node_ids=sorted(set(group['base_node_ids'] + group['node_ids'])),
                    edge_ids=sorted(set(group['base_edge_ids'] + group['edge_ids'])),
                    regime=row['problem_key'], solution=row['solution'], predicted_pct=point['pred_structure_pct'],
                    measured_pct=point['meas_pct'], evidence=[path + '#' + row['mid'],
                                                             f'graph/measurements.csv:{line}', row['source']])
    require(record == expected, (row['mid'], 'binding mismatch'))


def canonical(snapshot, model, report=None):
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
    lines = {row['mid']: line for line, row in snapshot.csv('graph/measurements.csv').items()}
    forecasts = {mid: row for mid, row in identifiers(snapshot, 'eval/predictions').items() if row['usable'] == '1'}
    if report is not None:
        require(report['peer_revision'] == snapshot.rev and report['bound'] == len(forecasts), 'binding revision')
        patches = keyed(report['repairs'], 'mid')
    prior = model.load_constants(None)
    deltas = {arm: [] for arm in ('structure', 'anchored')}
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
                header = point if {'base_edit', 'edit'} & point.keys() else entry
                altered = dict(row, edit=header['edit'], base_edit=header['base_edit'])
                price = replay(model, row)[1]
                displayed = replay(model, altered)[1] if row != altered else price
                for arm, changes in deltas.items():
                    constants = prior | doc['constants'][arm]
                    actual, literal = (100 * expm1(func(constants, arm)) for func in (price, displayed))
                    stated = point[f'pred_{arm}_pct']
                    require(abs(actual - stated) <= .000500001, (mid, arm, actual, stated))
                    if abs(literal - stated) > .000500001:
                        changes.append((abs(literal - actual), mid, role, round(actual, 5), round(literal, 5)))
                if row != altered:
                    shifted[role] += 1
                    if report is not None:
                        binding(header, point, entry, row, lines[mid], 'graph/edits/' + doc['id'] + '.json', patches)
                    if endpoints(model, row, row) != endpoints(model, row, header):
                        changed[role] += 1
                        examples.setdefault(role, (mid, header['base_edit'], header['edit'], row['base_edit'], row['edit']))
    require(not forecasts and not folds and counts['folds'] == 9, 'missing retrospective record')
    print('retro', dict(counts), 'wrong text', sum(shifted.values()), dict(shifted),
          'changed endpoint', sum(changed.values()), dict(changed))
    for role, sample in sorted(examples.items()):
        print('example', role, *sample)
    for arm, changes in deltas.items():
        print(arm, 'header mismatches beyond rounding', len(changes), dict(Counter(item[2] for item in changes)),
              'max (pp, MID, role, actual, literal)', max(changes, default=None))
    if report is not None:
        require(not patches, 'spurious corrections')
        print('exact peer repairs', len(report['repairs']))
    return failures + sum(shifted.values())


def independent(snapshot):
    base = read(snapshot, 'edits/codex-graph-recovery')
    require(base['schema_version'] == 'codex.delta/1', 'native schema')
    nodes, edges, edits, patterns = [index(base[key]) for key in ('nodes', 'edges', 'edits', 'patterns')]
    for item in [*edits.values(), *patterns.values()]:
        references(item, nodes, edges)
    for pattern in patterns.values():
        require(pattern['trigger_edge_id'] in edges and pattern['compensation_edit_id'] in edits, pattern['id'])
    ledger = keyed(snapshot.csv('graph/codex/measurements.csv').values(), 'study', 'cell', 'edit')
    by_label = {'/'.join(parts): row for parts, row in ledger.items()}
    require(len(by_label) == len(ledger), 'ambiguous independent label')
    forecasts = keyed(snapshot.csv('graph/codex/predictions.csv').values(), 'key')
    require(len(ledger) == 1394 and len(forecasts) == 745, 'independent roster')
    for item in edits.values():
        for key in item['row_keys']:
            row = by_label[key]
            price = forecasts.pop((key,))
            require(row['edit'] == item['edit'] and item['scope'] == row['scope'] == price['scope'], key)
    require(not forecasts, 'independent projection incomplete')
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
    parser.add_argument('--bindings', action='store_true', help='require exact repair record for this core revision')
    args = parser.parse_args()
    source = Snapshot(args.core)
    peer = Snapshot(args.peer)
    repairs = read(peer, 'edits/codex-graph-bindings') if args.bindings else None
    with load(source) as exported:
        issues = canonical(source, exported, repairs)
    independent(peer)
    raise SystemExit(int(bool(issues)))
