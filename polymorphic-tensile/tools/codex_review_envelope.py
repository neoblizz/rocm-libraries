#!/usr/bin/env python3
"""Usage: codex_review_envelope.py 65b07d6e388 [--interval] [--plan-only]. Frozen CPU checks, no fit."""

import argparse
from collections import Counter, defaultdict
from functools import cache
from itertools import combinations
from math import ceil, comb, exp, expm1, log1p
import re
from statistics import median
import subprocess

from codex_review_folds import bytes_per, geometry, indexed, rdna, shape, starts
from codex_review_graphrows import PREFIX, Snapshot, audit, exact, match
from codex_review_overlap import FREEZE, audit as original, digest
from codex_review_overlap_scores import menus, scores
from codex_review_phase3 import keyed
from codex_review_queue import require
from codex_review_retrograph import index, read, references


REVISIONS = {'footprint': 'a539657d4cf', 'interval': '8c8bfe94c15'}


@cache
def support(origin, step, height, run):
    return frozenset(((origin + line * step + offset) // 256) % 16
                     for line in range(height) for offset in range(run))


def pressure(row, operation):
    kind = operation.partition('+')[0]
    across, down, iterations, units = geometry(row)
    height, width, step = map(int, row['mt'].split('x'))
    rows, cols, depth = [int(row[key]) for key in ('rows', 'cols', 'depth')]
    left, right, output = bytes_per(row)
    volume = (rows * left + cols * right) * depth + rows * cols * output
    if kind == 'extent_rule':
        kind = 'clamp' if cols > 16 else 'keep'
    panel = kind in ('pitch', 'strip', 'panel')
    split = int(re.match(r'b(\d+)', kind)[1]) if kind.startswith('b') else 1
    mapping = {'map0': 0, 'map1': 1, 'column': 0}.get(kind, int(row['mapping']))
    shift = int(kind[-1]) if kind.startswith('shift') else int(row['shift'])
    phases = 1 if panel or split > 1 or kind == 'clamp' else starts(row, mapping, shift)
    low = high = 0.
    for axis, (extent, tile, count, word, other) in enumerate(((across, height, rows, left, down),
                                                              (down, width, cols, right, across))):
        stride = depth * word + 256 * (axis == 1 and kind == 'pitch')
        gap = 256 if axis == 0 and panel else 0
        local = step * word if kind == 'strip' and not axis else stride
        pitch = step * word * (ceil(iterations / split) if kind == 'b4c' else 1)
        classes = Counter()
        for group in range(min(units, extent)):
            offset = group * (tile * stride + gap)
            if mapping == axis:
                offset += (group % phases) * step * word * (2**shift)
            for part in range(split):
                classes[support((offset + part * pitch) % 4096, local % 4096, tile, step * word)] += 1
        pairs = comb(sum(classes.values()), 2)
        if pairs:
            forced = sum(comb(size, 2) for mask, size in classes.items() if len(mask) == 1)
            disjoint = sum(classes[first] * classes[second] for first, second in combinations(classes, 2)
                           if first.isdisjoint(second))
            require(0 <= forced <= pairs - disjoint <= pairs, (row['cell'], operation, axis))
            fraction = count * depth * word / (volume * other)
            low += fraction * forced / pairs
            high += fraction * (pairs - disjoint) / pairs
    shared = rows * left if mapping else cols * right
    displacement = min(depth, (phases - 1) * step * 2**shift)
    reread = min(expm1(rdna(row, operation)[1]), shared * displacement / volume)
    return 1 + low / 2, 1 + low / 2 + reread, 1 + high / 2 + reread, (mapping, shift, phases)


def prices(row, compute, serial):
    if row['arch'] != 'gfx1201':
        change = 100 * expm1(serial)
        return 1, 1, change, change, change
    before = pressure(row, 'keep')
    after = pressure(row, row['edit'])

    def ratio(target, base):
        return 100 * (max(target, compute) * exp(serial) / max(base, compute) - 1)

    point = ratio(after[1], before[1])
    low, high = ratio(after[0], before[2]), ratio(after[2], before[0])
    action = row['edit']
    if action in ('map0', 'map1', 'column', 'clamp', 'extent_rule') or action.startswith('shift'):
        if after[-1] == before[-1] or after[-1][-1] == before[-1][-1] == 1:
            require(abs(point) < 1e-9, (row['cell'], 'identity'))
            low = high = 0.
    require(low <= point + 1e-9 and high >= point - 1e-9, row['cell'])
    return before[1], after[1], point, low, high


def extension(snapshot, series):
    nodes, edges = {}, {}
    previous = routes = None
    for label in ('recovery', 'overlap', 'footprint', 'interval'):
        name = 'edits/codex-graph-' + label
        graph = read(snapshot, name)
        added, new_edges = index(graph['nodes']), index(graph['edges'])
        require(not added.keys() & nodes.keys() and not new_edges.keys() & edges.keys(), label)
        nodes.update(added)
        edges.update(new_edges)
        if label in REVISIONS:
            require(graph['base'] == previous and len(added) == 1, label)
            references(graph, nodes, edges)
            for edge in new_edges.values():
                require(edge['source'] in nodes and edge['target'] in nodes, edge['id'])
            rewires = {entry['edge_id']: entry['via'] for entry in graph['ops'] if entry['op'] == 'rewire_edge'}
            deleted = {'pairs', 'weight'} if label == 'footprint' else {'overlap.time', 'overlap.reuse', 'ltime', 'ttime'}
            require(rewires.keys() == deleted and set(rewires.values()) <= new_edges.keys(), label)
            require({entry['node'] for entry in graph['ops'] if entry['op'] == 'add_node'} == added.keys(), label)
            listed = keyed(graph['paths'], 'action')
            require(routes.keys() == listed.keys(), 'action roster')
            union = set()
            for key, route in listed.items():
                references(route, nodes, edges)
                expected = set(routes[key]['edge_ids']) - deleted
                if 'overlap.debt' in expected:
                    expected.update(name for name, item in new_edges.items()
                                    if item['source'] in routes[key]['node_ids'] or item['source'] in added)
                require(set(route['edge_ids']) == expected, (key, set(route['edge_ids']) ^ expected))
                endpoints = {edges[link][side] for link in expected for side in ('source', 'target')}
                require(set(route['node_ids']) == endpoints, key)
                union |= expected
            require(union == set(graph['edge_ids']), 'edge projection')
        if label != 'recovery':
            routes = keyed(graph['paths'], 'action')
        if label == series:
            return
        previous = 'graph/' + name + '.json'
    raise ValueError(series)


def plan(snapshot, series, data):
    from codex_review_overlap import replay

    extension(snapshot, series)
    source = Snapshot(REVISIONS[series])
    subprocess.run(['git', 'merge-base', '--is-ancestor', source.rev, snapshot.rev], check=True)
    for path in (f'{PREFIX}{series}-plan.csv', f'graph/edits/codex-graph-{series}.json'):
        require(digest(snapshot, path) == digest(source, path), path)
    scheduled = indexed(snapshot, series + '-plan', 'key')
    first = indexed(snapshot, 'overlap-plan', 'key')
    require(scheduled.keys() == first.keys(), 'forecast IDs')
    points, limits = {}, {}
    counts = Counter()
    for key, record in scheduled.items():
        row, control = data[key], first[key]
        exact(record, **{field: control[field] for field in ('line', 'case', 'scope', 'action')})
        compute, _, _, serial = replay(row)
        native, edited, projected, low, high = prices(row, compute, serial)
        if series == 'footprint':
            match(record, compute=compute, native=native, edited=edited, serial_log=serial, predicted_pct=projected)
            if row['scope'] == 'test' and row['arch'] == 'gfx1201':
                counts['cross'] += min(native, edited) <= compute < max(native, edited)
        else:
            match(record, lower_pct=low, upper_pct=high, predicted_pct=median([0., low, high]))
            limits[key] = float(record['lower_pct']), float(record['upper_pct'])
        points[key] = float(record['predicted_pct'])
        if row['scope'] == 'test':
            counts['changed vs overlap'] += points[key] != float(control['predicted_pct'])
            counts['zero'] += points[key] == 0
    print(series, len(points), 'prices verified, test only:', dict(counts))
    return points, limits or None


def coverage(snapshot, data, observed, points, limits):
    ranges = indexed(snapshot, 'interval-coverage', 'case')
    stability = indexed(snapshot, 'interval-stability', 'case')
    panels = defaultdict(list)
    for key, row in data.items():
        if row['scope'] != 'test':
            continue
        panels['all'].append(key)
        panels[row['case']].append(key)
        if row['case'] != 'policy':
            panels['without-policy'].append(key)
        if 'null CI fails' not in row['detail']:
            panels['null-clean'].append(key)
    for name, frame in panels.items():
        errors = {}
        for key in frame:
            actual = log1p(observed[key] / 100)
            errors[key] = (abs(log1p(points[key] / 100) - actual), abs(actual))
        gaps = []
        for problem in {shape(data[key]) for key in frame}:
            left, right = zip(*(errors[key] for key in frame if shape(data[key]) != problem), strict=True)
            gaps.append(median(left) - median(right))
        saved = stability.pop(name)
        exact(saved, problems=len(gaps), beats_zero=sum(gap < 0 for gap in gaps), ties_zero=gaps.count(0),
              loses=sum(gap > 0 for gap in gaps))
        match(saved, min_gap=min(gaps), max_gap=max(gaps))
        if name in ('stream', 'null-clean', 'without-policy'):
            continue
        counts = Counter()
        widths = []
        for key in frame:
            if data[key]['arch'] != 'gfx1201':
                continue
            low, high = limits[key]
            actual = observed[key]
            widths.append(high - low)
            signed = not low <= 0 <= high
            inside = low <= actual <= high
            counts.update(n=1, signed=signed, direction_agrees=points[key] * actual > 0,
                          inside=inside, point_intervals=low == high)
            if data[key]['noise_pct']:
                floor = float(data[key]['noise_pct'])
                counts.update(with_noise=1, inside_plus_noise=max(low - actual, actual - high) <= floor)
        result = ranges.pop(name)
        exact(result, **counts)
        match(result, median_span_pp=median(widths))
        if name == 'all':
            print('RDNA intervals', dict(counts), 'leave-one-problem wins/ties/losses',
                  *(saved[key] for key in ('beats_zero', 'ties_zero', 'loses')))
    require(not ranges and not stability, 'extra coverage rows')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('revision', nargs='?', default='65b07d6e388')
    parser.add_argument('--interval', action='store_true')
    parser.add_argument('--plan-only', action='store_true')
    args = parser.parse_args()
    series = 'interval' if args.interval else 'footprint'
    snapshot = Snapshot(args.revision)
    data, _, _, _ = original(snapshot)
    points, limits = plan(snapshot, series, data)
    if args.plan_only:
        return
    for name in ('predictions', 'folds', 'decisions'):
        path = PREFIX + name + '.csv'
        require(digest(Snapshot(FREEZE), path) == digest(snapshot, path), path)
    observed = audit(snapshot)
    scores(snapshot, data, observed, points, series)
    menus(snapshot, data, observed, points, series, limits)
    if limits:
        coverage(snapshot, data, observed, points, limits)


if __name__ == '__main__':
    main()
