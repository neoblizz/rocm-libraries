#!/usr/bin/env python3
"""Usage: codex_review_freeze5.py [MAIN_REV] [--native ARCHIVE/polymorphic-tensile] — CPU, stock only."""

import argparse
from collections import Counter
from hashlib import sha256
import json
import math
from pathlib import Path
import re
import sys

from codex_review_library import unique
from codex_review_menu5 import invalid
from codex_review_pub4 import PREFIX, ancestor, git, published
from codex_review_queue import require


BASE = 'e10dc962140'
PANEL = 'graph/origami/panel.json'
STOCK = 'graph/origami/stock.json'
FREEZE = '11dcdbbaeb1'
GRAPH = 'graph/graph-v2.json'
CHAIN = (BASE, '3ec5a93ff00', 'c2e60383af6', '05f09ec9d01', FREEZE)
CODE = {GRAPH, PANEL, 'graph/origami/constants.json', 'tools/graph_core.py'} | {
    'tools/graph_origami/' + name for name in ('backend.py', 'evidence.py', 'panel.py', 'build.sh', 'freeze.py')}
KEYS = ('id', 'uid', 'cohort', 'family', 'floor_source')
FRAME = 'graph/eval/graph-mag2-split.csv'


def number(text):
    value = float(text)
    require(math.isfinite(value), 'nonfinite number')
    return value


def parse(raw):
    return json.loads(raw, object_pairs_hook=unique, parse_constant=invalid, parse_float=number)


def sha(revision, path):
    require(re.fullmatch(r'[\w./+-]+', path) and '..' not in path, 'unsafe path')
    name = path if path.startswith('projects/hipblaslt/') else PREFIX + path
    return sha256(git('show', f'{revision}:{name}')).hexdigest()


def unchanged(before, after, paths):
    require(not git('diff', '--name-only', before, after, '--', *paths), 'pinned content changed')


def receipt(snapshot):
    for before, after in zip(CHAIN, (*CHAIN[1:], snapshot.rev)):
        require(ancestor(before, after), 'forecast history')
    require(ancestor(BASE, 'origin/polymorphic-tensile'), 'unpublished data pin')
    unchanged(FREEZE, snapshot.rev, [PREFIX + path for path in (PANEL, STOCK)])
    unchanged(BASE, FREEZE, ['shared/origami', 'bindings/python/rocm-origami',
                             PREFIX + GRAPH, PREFIX + 'tools/graph_core.py', PREFIX + 'graph/measurements.csv'])
    panel, predictions = (parse(snapshot.text(path)) for path in (PANEL, STOCK))
    meta = predictions['receipt']
    for revision, field in zip((CHAIN[0], CHAIN[2], CHAIN[3]), ('source_revision', 'panel_commit', 'model_commit')):
        require(git('rev-parse', revision).decode().strip() == meta[field], field)
    require(meta['source_revision'] == panel['revision'] and meta['units'] == 'cycles'
            and meta['mode'] == 'estimation' and meta['calibration'] == panel['calibration'] == [], 'model scope')
    require(set(meta['stock_trees']) == {'shared/origami', 'bindings/python/rocm-origami'}, 'stock trees')
    for path, tree in meta['stock_trees'].items():
        require(git('rev-parse', f'{BASE}:{path}').decode().strip() == tree, path)
    require(set(meta['model_sha256']) == CODE, 'incomplete recipe')
    for path, digest in meta['model_sha256'].items():
        require(sha(CHAIN[3], path) == sha(FREEZE, path) == digest, path)
    require(sha(CHAIN[2], PANEL) == sha(FREEZE, PANEL), 'panel changed')
    require(len(panel['sources']) == 37, 'input count')
    for path, digest in panel['sources'].items():
        require(sha(BASE, path) == digest, path)
    return panel, predictions['rows']


def support(snapshot, panel, results):
    rows = panel['rows']
    require(len({item['id'] for item in rows}) == len(rows) == len(results) == 330, 'incomplete frame')
    require([item['id'] for item in rows if item['cohort'] == 'E'] == [
        item['mid'] for item in snapshot.csv(FRAME).values()], 'E frame drift')
    ids = parse(snapshot.text('graph/eval/graph-mag2-sets.json'))['identification_union']
    kernels = panel['kernels']
    counts = Counter()
    for row, result in zip(rows, results):
        require(all(row[key] == result[key] for key in KEYS), 'forecast join')
        cohort, cell, uid = row['cohort'], row['cell'], row['uid']
        macro = '|'.join(str(cell[key]) for key in ('arch', 'dtype', 'MT0', 'MT1', 'DU'))
        solution = f"{cell['arch']}|{cell['dtype']}|{row['source_index']}"
        require(uid not in ids['uids'] and macro not in ids['macro_keys'] and solution not in ids['solution_keys'],
                'historical ID leakage')
        require(not set(cell).intersection(('meas_pct', 'noise_pct', 'predicted_delta', 'base_us')), 'outcome field')
        if not row['refusal']:
            kernel = kernels[uid]
            size = kernel['size']
            require(kernel['uid'] == uid and type(row['source_index']) is int and kernel['index'] == row['source_index']
                    and kernel['arch'] == cell['arch'], 'binding')
            require(size['macroTile'][:2] == [cell['MT0'], cell['MT1']] and size['depthU'] == cell['DU']
                    and size['globalSplitU'] in (-1, 0, cell['GSU']), 'geometry')
        if result['refusal']:
            require(result['delta_pct'] is result['delta_cycles'] is None and not result['compatible'], 'priced refusal')
            if row['refusal']:
                require(result['refusal'] == row['refusal'] and not {'before', 'after'} & result.keys(), 'refusal drift')
            else:
                require(result['refusal'] == 'stock_rejected' and any(result[key].get('refusal') == 'DBL_MAX'
                        for key in ('before', 'after')), 'unexplained rejection')
            counts[cohort, result['refusal']] += 1
            continue
        require(row['refusal'] is None and 'KernelSubstitution' not in row['base'] + row['edit'], 'substitution')
        left, right = result['before'], result['after']
        costs = [side['cycles'] for side in (left, right)]
        require(all(type(cost) in (int, float) and 0 < cost < sys.float_info.max for cost in costs), 'bad cost')
        difference = costs[1] - costs[0]
        require(difference == result['delta_cycles'] and 100 * difference / costs[0] == result['delta_pct'], 'delta')
        same = left['input_sha256'] == right['input_sha256']
        require(not same or not difference, 'identical inputs disagree')
        flags = set(left['launch']['flags'] + right['launch']['flags'])
        require(result['compatible'] == (not flags), 'compatibility')
        for label, active in [('finite', True), ('same inputs', same), ('no change', not result['changed']),
                              ('tie', not difference), ('grid', result['grid_compatible']), ('strict', not flags),
                              ('moving grid', difference and result['grid_compatible'])]:
            counts[cohort, label] += int(bool(active))
    for cohort in ('E', 'STRUCT', 'M4'):
        print(cohort, {key: total for (group, key), total in counts.items() if group == cohort})


def replay(folder, panel, results):
    """Import only the audited model from an isolated archive. No outcome files or test fixtures needed."""
    for path in CODE | {'tools/graph_origami/__init__.py'}:
        source = folder / path
        if path.endswith('__init__.py') and not source.exists():
            continue
        require(sha256(source.read_bytes()).hexdigest() == sha(FREEZE, path), 'wrong archive')
    sys.path.insert(0, str(folder / 'tools'))
    from graph_origami import backend, freeze

    def forbidden(*args, **kwargs):
        raise AssertionError('selector called')

    binding = backend.binding()
    selectors = [key for key in dir(binding) if key.startswith(('rank_', 'select_', 'find_best_'))]
    require('rank_configs' in selectors, 'binding check')
    for name in selectors:
        setattr(binding, name, forbidden)
    graph = parse((folder / GRAPH).read_bytes())
    for row, result in zip(reversed(panel['rows']), reversed(results)):
        singleton = {row['uid']: panel['kernels'][row['uid']]} if not row['refusal'] else {}
        require(freeze.forecast(row, singleton, graph) == result, 'nonlocal prediction')
    print(len(results), 'reverse-order isolated rows; blocked Python selector APIs:', len(selectors))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('revision', nargs='?', default=FREEZE)
    parser.add_argument('--native', type=Path)
    args = parser.parse_args()
    snapshot = published('codex-origami', args.revision)
    panel, results = receipt(snapshot)
    support(snapshot, panel, results)
    if args.native:
        replay(args.native.resolve(), panel, results)


if __name__ == '__main__':
    main()
