#!/usr/bin/env python3
"""Usage: codex_review_overlap.py 9a1870ef82a. Replay a fixed historical intervention, no fitting or GPU."""

import argparse
from collections import Counter, defaultdict
from hashlib import sha256
from math import ceil, expm1, isfinite, log, log1p
from statistics import mean, median
import subprocess

from codex_review_folds import bytes_per, contrast, geometry, indexed, metrics, predict, rdna, shape, starts
from codex_review_graphrows import PREFIX, Snapshot, exact, match
from codex_review_phase3 import keyed
from codex_review_queue import require
from codex_review_retrograph import index, read, references


FREEZE = '9a1870ef82a'
METHODS = ('overlap', 'zero', 'prior', 'purged')


def digest(snapshot, filename):
    path = f'{snapshot.rev}:polymorphic-tensile/{filename}'
    return sha256(subprocess.check_output(['git', 'show', path])).hexdigest()


def paths(snapshot, actions):
    base = read(snapshot, 'edits/codex-graph-recovery')
    record = read(snapshot, 'edits/codex-graph-overlap')
    require(record['ledger_sha256'] == digest(snapshot, PREFIX + 'measurements.csv'), 'ledger SHA')
    require(record['base'] == 'graph/edits/codex-graph-recovery.json', 'wrong base')
    nodes, edge_map = index(base['nodes']), index(base['edges'])
    additional, effects = index(record['nodes']), index(record['edges'])
    require(not nodes.keys() & additional.keys() and not edge_map.keys() & effects.keys(), 'duplicate graph ID')
    require(set(additional) == {'MathIssue', 'MemoryService', 'PhaseWindow', 'CriticalResource'} and
            len(effects) == 12, 'mechanism projection')
    nodes.update(additional)
    edge_map.update(effects)
    for name, link in effects.items():
        require(link['source'] in nodes and link['target'] in nodes, name)
        if link['type'] == 'performance':
            require(all(link[field] for field in ('sign', 'magnitude', 'regime', 'provenance')), name)
    references(record, nodes, edge_map)
    additions = {item['node'] for item in record['ops'] if item['op'] == 'add_node'}
    changes = {item['edge_id']: item['via'] for item in record['ops'] if item['op'] == 'rewire_edge'}
    require(additions == additional.keys() and changes == {'pressure': 'overlap.debt', 'rtime': 'overlap.reuse'} and
            len(record['ops']) == 6, 'wrong edit')
    routes = keyed(record['paths'], 'action')
    require(set(routes) == {(action,) for action in actions}, 'action roster')
    index(record['paths'])
    union = set()
    for (action,), route in routes.items():
        references(route, nodes, edge_map)
        links = set(route['edge_ids'])
        require(not links.intersection(changes), action)
        expected = {edge_map[name][side] for name in links for side in ('source', 'target')}
        require(expected == set(route['node_ids']), action)
        active = actions[action] == 'gfx1201'
        require(links.intersection(effects) == (set(effects) if active else set()), action)
        union |= links
    require(union == set(record['edge_ids']), 'incomplete union')
    print('linked', len(routes), 'actions;', len(additional), 'added mechanisms;', len(effects), 'new edges')


def service(row, edit, volume):
    kind = edit.split('+')[0]
    mapping = {'map0': 0, 'column': 0, 'map1': 1}.get(kind, int(row['mapping']))
    shift = int(kind[-1]) if kind.startswith('shift') else int(row['shift'])
    disabled = kind in ('clamp', 'strip', 'panel', 'pitch') or kind.startswith('b') or (
        kind == 'extent_rule' and int(row['cols']) > 16)
    count = 1 if disabled else starts(row, mapping, shift)
    step = int(row['mt'].split('x')[2])
    lag = min((count - 1) * step * 2**shift, int(row['depth']))
    shared = int(row['rows' if mapping else 'cols']) * bytes_per(row)[1 - mapping]
    collision, reuse, locality, traffic, _, _ = rdna(row, edit)
    reread = min(volume * expm1(reuse), lag * shared)
    return 1 + collision / 2 + reread / volume, locality + traffic


def replay(row):
    if row['arch'] != 'gfx1201':
        require(row['arch'] in ('gfx942', 'gfx950') and row['case'] == 'stream', row['cell'])
        terms = contrast(row)
        require(not any(terms[:4]), row['cell'])
        return 0, 1, 1, sum(terms[4:])
    exact(row, gsu=1, layout='TN', batch=1)
    height, width, depth = [int(row[name]) for name in ('rows', 'cols', 'depth')]
    tile_m, tile_n, step = map(int, row['mt'].split('x'))
    left, right, output = bytes_per(row)
    volume = depth * (height * left + width * right) + height * width * output
    across, down, iterations, units = geometry(row)
    per_unit = 2 * ceil(across * down / units) * tile_m * tile_n * step * iterations
    compute = per_unit / (2 * 512 * 2.97e9) / (volume / 640e9)
    before, serial_before = service(row, 'original', volume)
    after, serial_after = service(row, row['edit'], volume)
    return compute, before, after, serial_after - serial_before


def audit(snapshot):
    for name in ('graph/codex/measurements.csv', 'graph/codex/overlap-plan.csv', 'graph/edits/codex-graph-overlap.json'):
        require(digest(snapshot, name) == digest(Snapshot(FREEZE), name), ('freeze changed', name))
    raw = snapshot.csv(PREFIX + 'measurements.csv')
    data = indexed(snapshot, 'measurements', 'study cell edit')
    plan = indexed(snapshot, 'overlap-plan', 'key')
    history = indexed(snapshot, 'predictions', 'key')
    eligible = {key for key, row in data.items() if row['scope'] in ('test', 'control')}
    require(set(plan) == eligible and Counter(row['scope'] for row in plan.values()) == {'test': 720, 'control': 16},
            'scope')
    actions, actual, prices, modes = {}, {}, {}, {}
    for key, entry in plan.items():
        row = data[key]
        exact(entry, action=row['edit'], case=row['case'], scope=row['scope'])
        require(row == raw[int(entry['line'])], key)
        require((actions.setdefault(row['edit'], row['arch']) == 'gfx1201') == (row['arch'] == 'gfx1201'), key)
        compute, native, edited, serial = replay(row)
        exposed = log(max(compute, edited) / max(compute, native))
        prediction = 100 * expm1(exposed + serial)
        match(entry, compute=compute, native=native, edited=edited, serial_log=serial, predicted_pct=prediction)
        actual[key] = float(row['delta_pct'])
        require(isfinite(actual[key]) and actual[key] > -100, key)
        modes[key] = ('CDNA' if row['arch'] != 'gfx1201' else 'math' if compute >= max(native, edited) else
                      'memory' if compute < min(native, edited) else 'cross')
        prices[key] = dict(overlap=prediction, zero=0., prior=predict(contrast(row), .5))
        if row['scope'] == 'test':
            old = history[key]
            exact(old, case=row['case'], scope='test')
            match(old, no_fit_pct=prices[key]['prior'], observed_pct=actual[key])
            prices[key]['purged'] = float(old['predicted_pct'])
    paths(snapshot, actions)
    print('verified all', len(prices), 'rows including 16 controls; test scoring only')
    return data, actual, prices, modes


def evaluate(data, actual, prices, modes):
    active = [key for key in prices if data[key]['scope'] == 'test']
    labels = sorted({data[key]['case'] for key in active})
    require(len(labels) == 6, 'case coverage')
    groups = {label: [key for key in active if data[key]['case'] == label] for label in labels}
    groups.update(all=active, no_policy=[key for key in active if data[key]['case'] != 'policy'])
    for name in ('memory', 'cross', 'math', 'CDNA'):
        frame = [key for key in active if modes[key] == name]
        if frame:
            groups['service:' + name] = frame
    for label, frame in groups.items():
        points = [prices[key]['overlap'] for key in frame]
        zeros = [key for key in frame if abs(prices[key]['overlap']) <= 1e-10]
        missed = [key for key in zeros if data[key]['noise_pct'] and abs(actual[key]) > float(data[key]['noise_pct'])]
        print(label, len(frame), 'zero prices', len(zeros), 'outside recorded tolerance', len(missed),
              'nonzero serial-only', sum(abs(value) > 1e-10 and modes[key] == 'math'
                                         for key, value in zip(frame, points, strict=True)))
        for method in METHODS:
            model = [prices[key][method] for key in frame]
            score = metrics(frame, data, actual, model)
            errors = defaultdict(list)
            counts = Counter()
            for key, estimate in zip(frame, model, strict=True):
                observed = log1p(actual[key] / 100)
                difference = abs(observed - log1p(estimate / 100))
                errors[shape(data[key])].append(difference)
                delta = difference - abs(observed)
                counts['tie' if abs(delta) < 1e-12 else 'win' if delta < 0 else 'loss'] += 1
            medians = [median(group) for group in errors.values()]
            print(label, method, 'rho', round(score['rho'], 6) if score['rho'] is not None else None,
                  'log', round(score['med_abs_log'], 6), 'hits', round((score['within_noise'] or 0) * score['n_noise']),
                  '/', score['n_noise'], 'shapes', len(medians), 'med/mean medians', round(median(medians), 6),
                  round(mean(medians), 6), 'win/tie/loss', *(counts[result] for result in ('win', 'tie', 'loss')))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('peer', nargs='?', default=FREEZE)
    args = parser.parse_args()
    evaluate(*audit(Snapshot(args.peer)))
