#!/usr/bin/env python3
"""Usage: codex_review_common.py 33466f469a0 11692bb7c61 [--locked] — fixed priors on archived joins."""

import argparse
from collections import Counter
from math import isfinite
import re

from codex_review_corefolds import cell_of, load
from codex_review_folds import bytes_per, contrast, indexed, metrics, predict, shape
from codex_review_graphrows import Snapshot, audit, exact, match
from codex_review_paired import ALIAS, aligned
from codex_review_queue import require
from codex_review_streamrows import NAMES


def cohort(core, peer, rows, observed):
    selected = aligned(core, rows, observed)
    streams = {row['source']: key for key, row in rows.items() if row['case'] == 'stream'}
    require(len(streams) == 71, 'stream intake')
    for item in core.csv('graph/measurements.csv').values():
        if item['case'] not in ('work_stealing', 'streamk') or item['edit_id'].startswith('p3_'):
            continue
        citation = item['source'].split(';')[0]
        name = streams.pop(citation)
        row = rows[name]
        require(core.text(citation.split(':')[0]) == peer.text(citation.split(':')[0]), citation)
        require((item['valid'] == 'yes' and not item['exclude']) == (row['scope'] == 'test'), name)
        if row['scope'] != 'test':
            continue
        exact(row, edit=ALIAS[item['edit_id']], mt='x'.join(item[key] for key in ('MT0', 'MT1', 'DU')),
              layout=item['transA'] + item['transB'], gsu=item['GSU_inc'] or 1,
              reference='queue' if item['base_edit'] else 'incumbent')
        exact(item, solution='ws-cell' + row['cell'] if row['study'] == 'ws' else row['pin'])
        require(shape(row) == tuple(item[field] for field in ('arch', 'M', 'N', 'K', 'batch')), name)
        require(abs(observed[name] - float(item['meas_pct'])) <= .00051, name)
        require(name not in selected, name)
        selected[name] = item
    require(not streams, 'missing stream entries')
    for name, item in selected.items():
        require(not item['exclude'], name)
        for segment in rows[name]['source'].split(';'):
            path = segment.split(':')[0]
            require(core.text(path) == peer.text(path), path)
    return selected


def locked(peer, records, data, observed):
    original = indexed(peer, 'paired-priors', 'key')
    require(len(original) == 334 and original.keys() <= records.keys(), 'legacy lock incomplete')
    for name, saved in original.items():
        exact(records[name], mid_a5dd3377f7b=saved['mid'])
        match(saved, observed_pct=observed[name], noise_pct=float(data[name]['noise_pct']))
    counts = Counter((data[name]['study'], data[name]['edit']) for name in records.keys() - original.keys())
    print('outside locked frame', dict(counts))
    return {name: records[name] for name in original}


def priors(core, records, data, observed):
    results = {'core': {}, 'independent': {}, 'zero': {}}
    mismatches = Counter()
    exact_labels = []
    with load(core) as model:
        prior = model.load_constants(None)
        for name, item in records.items():
            row = data[name]
            cell = cell_of(item, False)
            require('base_us' not in cell, name)
            src, _, errors = model.apply_edit(cell, model.parse_edit(item['base_edit']))
            price = model.predict(src, model.parse_edit(item['edit']), prior)
            require(not errors and not price['refusals'] and isfinite(price['delta_pct']), name)
            environment = model.regime(cell)
            require([environment[key] for key in ('bpe', 'bpe_b', 'bpe_d')] == bytes_per(row), name)
            labels = re.split('/|->', row['dtype'])
            expected = tuple(NAMES.get(label, label) for label in (labels * 2)[:2])
            actual = item['dtype'], item['dtypeB'] or item['dtype']
            if actual == expected:
                exact_labels.append(name)
            else:
                mismatches[row['study'], expected, actual] += 1
            if row['case'] == 'stream':
                edited = price['edited']
                structure = model.streamk_structure(edited)
                require(structure['grid_used'] == int(row['grid']) and structure['gsu_eff'] == int(row['gsu']), name)
                require(structure['ws_bpe'] == int(row['ws_bytes']), name)
                require((edited.get('WA') == 'queue') == (row['study'] == 'ws'), name)
                require(bool(edited.get('WQS')) == (row['edit'] in ('steal', 'steal_increment')), name)
            results['core'][name] = price['delta_pct']
            results['independent'][name] = predict(contrast(row), .5)
            results['zero'][name] = 0.
    print('A/B type label mismatches', sum(mismatches.values()), dict(mismatches))
    for label, members in [('widths', list(records)), ('labels', exact_labels)]:
        for family in ['all', 'removal', 'column', 'remap', 'stream']:
            keys = [key for key in members if family == 'all' or data[key]['case'] == family]
            values = []
            for model, prices in results.items():
                scores = metrics(keys, data, observed, [prices[key] for key in keys])
                rank = scores['rho']
                values.append((model, round(rank, 5) if rank is not None else None, round(scores['med_abs_log'], 5),
                               round(scores['within_1pp'] * len(keys)), round(scores['within_noise'] * scores['n_noise'])))
            print(label, family, len(keys), scores['groups'], scores['n_noise'], values)
    return int(bool(mismatches))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('core')
    parser.add_argument('peer')
    parser.add_argument('--locked', action='store_true')
    args = parser.parse_args()
    primary = Snapshot(args.core)
    secondary = Snapshot(args.peer)
    outcomes = audit(secondary)
    ledger = indexed(secondary, 'measurements', 'study cell edit')
    pairs = cohort(primary, secondary, ledger, outcomes)
    if args.locked:
        pairs = locked(secondary, pairs, ledger, outcomes)
    raise SystemExit(priors(primary, pairs, ledger, outcomes))
