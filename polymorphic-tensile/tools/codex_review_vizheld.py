#!/usr/bin/env python3
"""Usage: codex_review_vizheld.py TRUSTED_VIEWER_REV — check historical links, controls, grids and scores offline."""

import argparse
from collections import Counter, defaultdict
import json
import math

from codex_review_archive2 import keyed
from codex_review_corefolds import load
from codex_review_corev3 import ARMS, prepare, scores, strict_json, verify
from codex_review_disjoint import HISTORY
from codex_review_external import FROZEN, SCORES, external, revised_audit
from codex_review_graphrows import Snapshot
from codex_review_library import unique
from codex_review_queue import require
from codex_review_viz3 import bind, equal, generate, parse, workspace


def add_errors(item, row):
    for arm in ARMS:
        if item['matched'] and item[arm] is not None:
            item[arm + '_error_pp'] = abs(float(row['meas_pct']) - item[arm])
    return item


def loco(base, model, rows, expected, panels):
    folds = keyed(strict_json(base, 'folds'), 'fold')
    families = defaultdict(list)
    for row in rows.values():
        if row['usable']:
            families[row['family']].append(row)
    for family, group in families.items():
        label = 'LOCO:' + family
        fold = folds[label,]
        path = 'graph/edits/graph-core-retro-' + family.replace('_', '-').replace('+', '-') + '.json'
        record = json.loads(base.text(path), object_pairs_hook=unique)
        require(fold['n_test'] == record['n_test'] == len(group) and record['fold'] == label, 'fold identity')
        panels[label] = {}
        for arm in ARMS:
            vector = model.load_constants(None) | fold['arms'][arm]['constants']
            raw = [row['price'](vector, arm) for row in group]
            computed = scores(group, raw)
            panels[label][arm] = fold['arms'][arm]['model']
            verify(panels[label][arm], computed, label + ':' + arm)
            for row, log_price in zip(group, raw, strict=True):
                mid = row['mid']
                price = float(row['forecast'][f'loco_{arm}_pct'])
                require(abs(100 * math.expm1(log_price) - price) <= 5.00001e-7, (mid, arm, 'LOCO price'))
                item = expected.setdefault(mid, dict(fold=label, source=path, status=record['status'],
                                                     noise_is_floor=row['floor'], matched=True))
                item[arm] = price
    require(len(expected) == 893 and len(panels) == 9, 'LOCO coverage')
    for mid, item in expected.items():
        add_errors(item, rows[mid])


def phase3(base, rows, expected, panels):
    replays, published = external(base)
    revised_audit(replays, published)
    results = json.loads(base.text(SCORES), object_pairs_hook=unique)
    historical = keyed(results['rows'], 'arch', 'cell', 'arm')
    totals = Counter()
    for row in rows.values():
        if not row['edit_id'].startswith('p3_'):
            continue
        arch, cell = row['shape'].split('-cell')
        name = row['edit_id'][3:]
        arm = 'S/Q' if name == 'SQ' else name
        entry = historical.pop((arch, cell, arm))
        mid = row['mid']
        require(mid not in expected and row['arch'] == arch and entry['measured_src'] in row['source'] and
                abs(float(row['meas_pct']) - entry['meas_pct']) < 1e-9, (mid, 'P3 observation'))
        matched = entry['valid'] and entry['priced_grid'] == entry['launched_grid']
        require(matched == ('intent_miss' not in row['tags']), (mid, 'realized grid'))
        key = arm + ' / matched grid'
        label = 'P3: ' + key
        methods = results['by'][key]['metrics']['floor_pct']
        panels[label] = dict(anchored=methods['graph anchored'], structure=methods['graph structure-only'])
        item = dict(fold=label, source=FROZEN, status=results['label'], edit=entry['edit'], base_edit=entry['base_edit'],
                    anchor=entry['anchor'], anchored=entry['pred_anchored_pct'], structure=entry['pred_structure_only_pct'],
                    priced_grid=entry['priced_grid'], launched_grid=entry['launched_grid'], matched=matched,
                    coherent_sq_pct=entry['coherent_sq_pct'])
        expected[mid] = add_errors(item, row)
        totals[matched] += 1
    require(not historical and totals == {True: 89, False: 3}, 'P3 coverage')


def check_history(data):
    base = Snapshot(HISTORY)
    expected, panels = {}, {}
    with load(base) as model:
        rows = prepare(base, model)
        loco(base, model, rows, expected, panels)
    phase3(base, rows, expected, panels)
    require(len(expected) == 985 and len(panels) == 13, 'historical frame')
    equal(data['folds'], panels, 'fold summaries')
    require(data['held'].keys() == expected.keys(), 'historical forecast keys')
    for mid, item in expected.items():
        equal(data['held'][mid], item, (mid, 'historical control and error'))
    print('LOCO 893, P3 89 matched and 3 intent misses, 26 arm summaries, historical receipts exact')


def audit(snapshot):
    with workspace(snapshot) as root, load(snapshot) as model:
        data = parse(generate(root), root)
        bind(root, data, model)
        check_history(data)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('viewer')
    audit(Snapshot(parser.parse_args().viewer))
