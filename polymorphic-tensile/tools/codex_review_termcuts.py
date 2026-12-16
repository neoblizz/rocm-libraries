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
from codex_review_coremenus import patterns, ratio
from codex_review_corev3 import ARMS, FULL, SUBSETS, Snapshot, identifiers, keyed, prepare, require, strict_json, unique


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

    def price(base, edit, boundary=False):
        reply = model.predict(base, model.parse_edit(edit), constants, graph=graph)
        if reply.get('delta_pct') is None:
            require(boundary and 'clips at -99%' in reply['error'] and reply['dlog'] is None and
                    not reply['paths'] and not reply['refusals'], (queue['mid'], edit, reply.get('error')))
            return reply['edited'], None
        require(not reply['refusals'] and isfinite(reply['delta_pct']) and reply['delta_pct'] > -100,
                (queue['mid'], edit, reply.get('delta_pct')))
        return reply['edited'], reply['delta_pct']

    middle, before = price(cell, queue['edit'])
    direct, after = price(cell, steal['edit'])
    staged, actual = price(middle, step['edit'], min(before, after) <= -99 + 1e-12)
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


def refusals(model, rows, constants):
    failures = Counter()
    for identity in ('ws-cell3', 'ws-cell8', 'ws-cell12', 'ws-cell24'):
        row = rows[identity, 'ws_QA']
        clock = float(rows[identity, 'ws_SQ']['base_us'])
        for initial, action in [(row['edit'], 'remove_node(StreamK)'),
                                (row['edit'].replace('WA=queue', 'WA=static'), 'add_node(WorkQueueStealing)')]:
            parent = model.predict(cell_of(row, False), model.parse_edit(initial), constants)
            state = parent['edited']
            require(clock > 0 and not parent['refusals'] and isfinite(parent['delta_pct']), identity)
            structural = model.predict(state, model.parse_edit(action), constants)
            require(not structural['refusals'] and isfinite(structural['delta_pct']), 'structural control')
            blocked = model.predict(state, model.parse_edit(action), constants, base_us=clock)
            require(blocked['delta_pct'] is None and blocked.get('error') and blocked['dlog'] is None,
                    (identity, action, 'expected unsupported transition'))
            try:
                menu = model.compensate(state, action, 'none', constants, base_us=clock)
            except ValueError as error:
                print(identity, action, 'refused', str(error)[:80])
                continue
            invalid = [entry['edit'] for entry in menu['ranked'] if entry['unpriced'] or
                       entry.get('pred_delta_vs_base_pct') is None or not isfinite(entry['pred_delta_vs_base_pct'])]
            failures[action] += bool(invalid)
            print(identity, action, 'unpriced ranked', invalid, 'infeasible', menu['infeasible'])
    print('refusal propagation failures', dict(failures))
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


def menus(snapshot, model, folder, constants, historical):
    patterns(snapshot, folder)
    recorded = [row for row in identifiers(snapshot, 'measurements').values() if row['edit_id'].startswith('p3_')]
    require(len(recorded) == 92 and all(row['valid'] == 'yes' and row['exclude'] for row in recorded), 'P3')
    panel = keyed(recorded, 'shape', 'edit_id')
    folds = keyed(strict_json(snapshot, 'folds'), 'fold')['LOCO:streamk+ws',]['arms']
    counts = Counter()
    trigger_errors = Counter()
    for series, source, roles, weights in [
            ('historical', historical, ('ws_QA', 'ws_SA', 'ws_SQ'),
             {name: model.load_constants(None) | record['constants'] for name, record in folds.items()}),
            ('P3', panel, ('p3_sk4', 'p3_sk4_ws', 'p3_SQ'), {'structure': constants})]:
        for identity in sorted({key[0] for key in source}):
            queue, steal, increment = [source[identity, role] for role in roles]
            base = cell_of(queue, False)
            require(base == cell_of(steal, False) == cell_of(increment, False), identity)
            require(queue['edit'] == increment['base_edit'] and 'WA=queue' in queue['edit'] and
                    steal['edit'] == queue['edit'] + ';' + increment['edit'], identity)
            for arm, params in weights.items():
                clock = float(queue['base_us']) if arm == 'anchored' else None
                options = {'k': params, 'base_us': clock}
                before, after = [model.predict(base, model.parse_edit(row['edit']), **options) for row in (queue, steal)]
                require(not before['refusals'] and not after['refusals'], identity)
                outcomes = model.pattern_lookup(base, queue['edit'], 'none', **options, threshold_pp=1, pdir=folder)
                entry = keyed(outcomes, 'pattern')['graph-core-streamk-ws',]
                require(tuple(entry['final_action']) == model.final_action(after['edited']), identity)
                start, end = before['delta_pct'], after['delta_pct']
                correct_sign = end == start if params['ws_probe_us'] == 0 else end > start
                counts[series + (' tie' if end == start else ' cost')] += 1
                require(correct_sign and start > -100 and abs(entry['pred_recovery_ratio_pct'] + ratio(end, start)) < 1e-9
                        and abs(entry['pred_recovery_pp'] + end - start) < 1e-9 and not entry['proposable'],
                        (identity, arm, params['ws_probe_us'], start, end, entry['pred_recovery_ratio_pct'],
                         ratio(end, start), entry['pred_recovery_pp'], entry['proposable']))
                counts[series + ' ' + arm] += 1
            if series != 'P3':
                continue
            static = source[identity, 'p3_sk3']
            require(static['edit'] == 'add_node(StreamK)' and base == cell_of(static, False), identity)
            spellings = [static['edit'], 'add_node(StreamK,WA=static)']
            default, named = [model.predict(base, model.parse_edit(text), constants) for text in spellings]
            require(default['edited'] == named['edited'] and default['dlog'] == named['dlog'] and
                    not default['refusals'] and not named['refusals'], identity)
            for text in spellings:
                try:
                    model.pattern_lookup(base, text, 'none', constants, threshold_pp=1, pdir=folder)
                except ValueError as error:
                    trigger_errors[text, str(error)] += 1
                else:
                    counts[text] += 1
    require([counts[name] for name in ('historical structure', 'historical anchored', 'P3 structure')] == [4, 4, 23], counts)
    print('positive controls', dict(counts), 'lookup errors', dict(trigger_errors))
    return int(bool(trigger_errors))


def probes(snapshot, model, folder):
    patterns(snapshot, folder)
    source = prepare(snapshot, model)
    triads = keyed([row for row in source.values() if row['edit_id'].startswith('ws_')], 'solution', 'edit_id')
    folds = keyed(strict_json(snapshot, 'folds'), 'fold')
    penalties = {(label, arm): details['arms'][arm]['constants'].get('ws_probe_us', 0.)
                 for (label,), details in folds.items() if label != FULL for arm in ARMS}
    require(len(penalties) == 54 and len(triads) == 12, 'frozen population')
    for (label, arm), penalty in penalties.items():
        if penalty < 0:
            print('negative probe', label, arm, round(penalty, 7))
    counts = Counter()
    for identity in ('ws-cell3', 'ws-cell8', 'ws-cell12', 'ws-cell24'):
        queue, steal, step = [triads[identity, role] for role in ('ws_QA', 'ws_SA', 'ws_SQ')]
        base = cell_of(queue, False)
        require(all(row['usable'] and cell_of(row, False) == base for row in (queue, steal, step)), identity)
        for axis in ('family', *SUBSETS):
            require(queue[axis] == steal[axis] == step[axis], (axis, identity))
            label = 'LOCO:streamk+ws' if axis == 'family' else 'LOSO:' + axis + '=' + queue[axis]
            for arm in ARMS:
                params = model.load_constants(None) | folds[label,]['arms'][arm]['constants']
                clock = float(queue['base_us']) if arm == 'anchored' else None
                before, after, increment = [100 * expm1(row['price'](params, arm)) for row in (queue, steal, step)]
                require(abs(increment - ratio(after, before)) < 1e-8, (identity, label))
                routes = model.pattern_lookup(base, queue['edit'], 'none', params, base_us=clock, threshold_pp=1,
                                              pdir=folder)
                choice = keyed(routes, 'pattern')['graph-core-streamk-ws',]
                require(abs(increment + choice['pred_recovery_ratio_pct']) < 1e-8 and
                        choice['proposable'] == (after < before - 1), (identity, arm, label))
                counts['held-out'] += 1
                counts['tie'] += abs(increment) < 1e-10
                counts['negative'] += increment < -1e-10
                counts['proposed'] += choice['proposable']
                if increment < -1e-10:
                    print(identity, label, arm, 'S/Q pred/meas/floor', round(increment, 5), step['meas_pct'],
                          step['noise_pct'], 'recovery pp', round(before - after, 5), 'proposed', choice['proposable'])
    print('held-out triads', dict(counts))
    return 0


def audit(snapshot, model, folder, intact, mode):
    graph = json.loads(snapshot.text('graph/graph-v2.json'), object_pairs_hook=unique)
    saved = json.loads(snapshot.text('graph/constants-v2.json'), object_pairs_hook=unique)
    if intact:
        positivity(model, snapshot, saved)
    constants = model.load_constants(None) | saved['structure_only_constants']
    source = [row for row in identifiers(snapshot, 'measurements').values() if row['edit_id'].startswith('ws_')]
    require(len(source) == 12 and all(row['valid'] == 'yes' and not row['exclude'] for row in source), 'triads')
    rows = keyed(source, 'solution', 'edit_id')
    if mode == 'menus':
        return menus(snapshot, model, folder, constants, rows)
    if mode == 'probes':
        return probes(snapshot, model, folder)
    if mode == 'requires':
        return requires(model, rows, constants, graph, folder)
    if mode == 'reverse':
        return reverse(model, rows, constants)
    if mode == 'refusals':
        return refusals(model, rows, constants)
    failed = []
    clipped = []
    for term in (None, *TERMS):
        supplied = read_graph(model, graph, folder, term)
        for identity in ('ws-cell3', 'ws-cell8', 'ws-cell12', 'ws-cell24'):
            group = [rows[identity, label] for label in ('ws_QA', 'ws_SA', 'ws_SQ')]
            actual, expected, queue, steal = triangle(model, supplied, group, constants)
            if actual is None:
                require(term and term != 'QUEUE_ATOMIC', (identity, term, 'unexpected refusal'))
                clipped.append((identity, term, queue, steal))
                continue
            if term == 'QUEUE_ATOMIC':
                require(max(abs(actual), abs(expected)) < 1e-9, 'probe removal should cost zero')
            if abs(actual - expected) > 1e-9:
                failed.append((identity, term))
                values = (actual, expected, actual - expected, queue, steal)
                print(identity, term, 'direct, implied, gap pp, Q/A, S/A', *(round(number, 7) for number in values))
    print('explicit clipped refusals', clipped)
    print('direct vs composed mismatches', len(failed), '/', (len(TERMS) + 1) * 4 - len(clipped))
    return int(bool(failed))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('core')
    parser.add_argument('--intact', action='store_true', help='also check uncut raw prices for clipping')
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--reverse', action='store_const', dest='mode', const='reverse', help='check inverse prices and state')
    mode.add_argument('--refusals', action='store_const', dest='mode', const='refusals', help='check unpriced keep')
    mode.add_argument('--requires', action='store_const', dest='mode', const='requires', help='test WQS requirement')
    mode.add_argument('--menus', action='store_const', dest='mode', const='menus', help='check Q and static triggers')
    mode.add_argument('--probes', action='store_const', dest='mode', const='probes', help='inspect held-out probe costs')
    args = parser.parse_args()
    source = Snapshot(args.core)
    with TemporaryDirectory() as temporary, load(source) as exported:
        raise SystemExit(audit(source, exported, temporary, args.intact, args.mode))
