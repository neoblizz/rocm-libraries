#!/usr/bin/env python3
"""Usage: codex_review_termcuts.py 8ac4c8e47ea. Check same-graph S/Q algebra, no fit or GPU."""

import argparse
from collections import Counter
import json
from math import expm1, isfinite
from pathlib import Path
from tempfile import TemporaryDirectory

from codex_review_corefolds import cell_of, load
from codex_review_coreclosure import GATE, TRIGGER
from codex_review_corev3 import Snapshot, identifiers, keyed, require, unique


TERMS = ('QUEUE_ATOMIC', 'TAIL_WAVE_FILL', 'PARTIAL_TILE_FIXUP', 'BW_SATURATION',
         'KERNEL_FIXED_LATENCY', 'SK_SETUP_COST', 'PERSISTENT_TILE_OVERHEAD')


def without_edge(model, graph, folder, cut):
    selected = graph['edges']
    if cut:
        selected = [edge for edge in selected if edge['id'] != cut]
        require(len(selected) + 1 == len(graph['edges']), cut)
    path = Path(folder) / 'local.json'
    path.write_text(json.dumps(dict(graph, edges=selected), allow_nan=False))
    supplied = model.Graph(v2_path=str(path), with_v1=False)
    require(set(edge['id'] for edge in supplied.edges) == set(edge['id'] for edge in selected), cut)
    return supplied


def read_graph(model, graph, folder, term):
    supplied = without_edge(model, graph, folder, f'perf:{term}->TIME' if term else None)
    require(model.time_terms(supplied).intersection(TERMS) == set(TERMS) - {term}, term)
    return supplied


def triangle(model, graph, inputs, constants):
    queue, steal, step = inputs
    cell = cell_of(queue, False)
    require(cell == cell_of(steal, False) == cell_of(step, False) and 'base_us' not in cell, queue['mid'])
    require(not queue['base_edit'] and not steal['base_edit'] and step['base_edit'] == queue['edit'] and
            steal['edit'] == queue['edit'] + ';' + step['edit'], step['mid'])

    def price(base, edit):
        reply = model.predict(base, model.parse_edit(edit), constants, graph=graph)
        require(not reply['refusals'] and isfinite(reply['delta_pct']) and reply['delta_pct'] > -100,
                (queue['mid'], edit, reply.get('delta_pct')))
        return reply['edited'], reply['delta_pct']

    middle, before = price(cell, queue['edit'])
    direct, after = price(cell, steal['edit'])
    staged, actual = price(middle, step['edit'])
    require(model.final_action(direct) == model.final_action(staged), step['mid'])
    expected = 100 * (after - before) / (100 + before)
    return actual, expected, before, after


def positivity(model, snapshot, saved):
    rows = identifiers(snapshot, 'measurements')
    groups = {'eligible': [], 'P3': []}
    for row in rows.values():
        if row['case'] not in ('streamk', 'work_stealing') or row['valid'] != 'yes':
            continue
        if row['edit_id'].startswith('p3_'):
            groups['P3'].append(row)
        elif not row['exclude']:
            groups['eligible'].append(row)
    require([len(group) for group in groups.values()] == [61, 92], 'stream partitions')
    prior = model.load_constants(None)
    configurations = {'prior': prior, 'structure': prior | saved['structure_only_constants'],
                      'anchored': prior | {name: spec['value'] for name, spec in saved['constants'].items()}}
    for label, constants in configurations.items():
        for include_clock in (False, True):
            counts = Counter()
            for population, members in groups.items():
                for row in members:
                    base, _, errors = model.apply_edit(cell_of(row, False), model.parse_edit(row['base_edit']))
                    target, _, refused = model.apply_edit(base, model.parse_edit(row['edit']))
                    require(not errors and not refused and target['TPS'] == 'SK', row['mid'])
                    tags = dict(tag.split('=', 1) for tag in row['tags'].split(';') if '=' in tag)
                    anchor = float(tags['anchor_A_us'] if row['base_edit'] else row['base_us']) if include_clock else None
                    structure = model.streamk_structure(target)
                    values = [model.streamk_from_structure(structure, constants, use_wqs, anchor)
                              for use_wqs in ([False, True] if row['base_edit'] else [bool(target.get('WQS'))])]
                    require(all(map(isfinite, values)), row['mid'])
                    if min(values) < -.99:
                        counts[population, 'nonpositive' if min(values) <= -1 else 'clipped'] += 1
                        print(label, include_clock, population, row['mid'], row['shape'], row['edit_id'], values)
            print('below 1% of reference', label, 'clock', include_clock, dict(counts))


def reverse(model, rows, constants):
    requests = [('USO-control', GATE, TRIGGER, 'USO')]
    for identity in ('ws-cell3', 'ws-cell8', 'ws-cell12', 'ws-cell24'):
        for role, node in (('ws_QA', 'StreamK'), ('ws_SQ', 'WorkQueueStealing')):
            row = rows[identity, role]
            state, _, errors = model.apply_edit(cell_of(row, False), model.parse_edit(row['base_edit']))
            require(not errors, row['mid'])
            requests.append((identity, state, row['edit'], node))

    def price(base, edit):
        return model.predict(base, model.parse_edit(edit), constants)

    failures = Counter()
    for case, base, edit, node in requests:
        forward = price(base, edit)
        require(not forward['refusals'] and isfinite(forward['dlog']), case)
        try:
            removed = price(forward['edited'], 'remove_node(' + node + ')')
        except ValueError:
            require(node != 'USO', 'control refused')
            print(case, node, 'explicit refusal')
            continue
        if removed.get('refusals') or removed.get('delta_pct') is None:
            require(node != 'USO', 'control refused')
            print(case, node, 'refused or unpriced')
            continue
        restored = removed['edited']
        same = model.final_action(base) == model.final_action(restored)
        closed = abs(forward['dlog'] + removed['dlog']) < 1e-10
        require(node != 'USO' or (closed and same), 'positive control failed')
        failures['endpoint'] += not same
        failures['price'] += not closed
        print(case, node, 'same', same, 'forward/reverse', round(forward['delta_pct'], 5),
              round(removed['delta_pct'], 5))
        if node == 'StreamK':
            def addition(state):
                result = price(state, 'add_node(StreamK)')
                require(not result['refusals'], case)
                return result['edited'].get('WA'), result['streamk']['grid_used'], round(result['delta_pct'], 5)

            clean, repeated = addition(base), addition(restored)
            failures['next edit'] += clean != repeated
            print(case, 'bare add from original, restored', clean, repeated)
    print('failures', dict(failures))
    return int(any(failures.values()))


def requires(model, rows, constants, graph, folder):
    intact = without_edge(model, graph, folder, None)
    unclamped = without_edge(model, graph, folder, 'clamp:StreamK->GlobalSplitU')
    ungated = without_edge(model, graph, folder, 'gate:USO->GATE_STREAMK')
    edge = 'req:WorkQueueStealing->StreamK'
    try:
        cut = without_edge(model, graph, folder, edge)
    except ValueError:
        cut = None
        print(edge, 'graph refused')

    def apply(base, edit, supplied=intact):
        return model.apply_edit(base, model.parse_edit(edit), supplied)

    def price(base, edit):
        reply = model.predict(base, model.parse_edit(edit), constants, graph=intact)
        require(not reply['refusals'] and isfinite(reply['dlog']), edit)
        return reply['edited'], reply['dlog']

    failures = Counter()
    for identity in ('ws-cell3', 'ws-cell8', 'ws-cell12', 'ws-cell24'):
        queue = rows[identity, 'ws_QA']
        steal = rows[identity, 'ws_SQ']['edit']
        base = cell_of(queue, False)
        static_edit = queue['edit'].replace('WA=queue', 'WA=static')
        static, static_price = price(base, static_edit)
        require(static['WA'] == 'static' and static['GA'] == 'PartialsBuffer', identity)
        require(apply(base, static_edit, unclamped)[0].get('GA') != 'PartialsBuffer', identity)
        require('gate:USO->GATE_STREAMK' in apply(static, TRIGGER)[2], identity)
        require('gate:USO->GATE_STREAMK' not in apply(static, TRIGGER, ungated)[2], identity)
        direct, direct_price = price(base, rows[identity, 'ws_SA']['edit'])
        staged, increment = price(static, steal)
        require(model.final_action(direct) == model.final_action(staged), identity)
        implied = direct_price - static_price
        failures['price'] += abs(implied - increment) > 1e-10
        restored, _, errors = apply(staged, 'remove_node(WorkQueueStealing)')
        print(identity, 'implied vs staged S/static', round(100 * expm1(implied), 6),
              round(100 * expm1(increment), 6), 'WA after removal', restored.get('WA'), errors)
        if cut is None:
            continue
        for label, state in [('DP', base), ('static', static)]:
            original = apply(state, steal)
            require(original[0]['WA'] == 'queue' and original[0]['TPS'] == 'SK' and not original[2], identity)
            try:
                modified = apply(state, steal, cut)
            except ValueError:
                print(identity, label, 'cut refused')
                continue
            failures['unchanged ' + label] += original[0] == modified[0] and not modified[2]
    print('clamp and gate controls passed; failures', dict(failures))
    return int(any(failures.values()))


def audit(snapshot, model, folder, intact, undo, dependencies):
    graph = json.loads(snapshot.text('graph/graph-v2.json'), object_pairs_hook=unique)
    saved = json.loads(snapshot.text('graph/constants-v2.json'), object_pairs_hook=unique)
    if intact:
        positivity(model, snapshot, saved)
    constants = model.load_constants(None) | saved['structure_only_constants']
    source = [row for row in identifiers(snapshot, 'measurements').values() if row['edit_id'].startswith('ws_')]
    require(len(source) == 12 and all(row['valid'] == 'yes' and not row['exclude'] for row in source), 'triads')
    rows = keyed(source, 'solution', 'edit_id')
    if dependencies:
        return requires(model, rows, constants, graph, folder)
    if undo:
        return reverse(model, rows, constants)
    failed = []
    for term in (None, *TERMS):
        supplied = read_graph(model, graph, folder, term)
        for identity in ('ws-cell3', 'ws-cell8', 'ws-cell12', 'ws-cell24'):
            group = [rows[identity, label] for label in ('ws_QA', 'ws_SA', 'ws_SQ')]
            actual, expected, queue, steal = triangle(model, supplied, group, constants)
            if term == 'QUEUE_ATOMIC':
                require(max(abs(actual), abs(expected)) < 1e-9, 'probe removal should cost zero')
            if abs(actual - expected) > 1e-9:
                failed.append((identity, term))
                values = (actual, expected, actual - expected, queue, steal)
                print(identity, term, 'direct, implied, gap pp, Q/A, S/A', *(round(number, 7) for number in values))
    print('direct vs composed mismatches', len(failed), '/', (len(TERMS) + 1) * 4)
    return int(bool(failed))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('core')
    parser.add_argument('--intact', action='store_true', help='also check uncut raw prices for clipping')
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--reverse', action='store_true', help='check inverse prices and state on uncut triads')
    mode.add_argument('--requires', action='store_true', help='test WQS requirement and S/static composition')
    args = parser.parse_args()
    source = Snapshot(args.core)
    with TemporaryDirectory() as temporary, load(source) as exported:
        raise SystemExit(audit(source, exported, temporary, args.intact, args.reverse, args.requires))
