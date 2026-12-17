#!/usr/bin/env python3
"""Usage: python3 -B polymorphic-tensile/tools/origami_ext/heldout.py [--write]"""

import argparse
import hashlib
import json
import math
from pathlib import Path
import subprocess

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
RECORD = ROOT / 'graph/edits/codex-origami-ext-effects.json'
NATIVE = '371a329f7b60774e6f71a7dd1459b8ef8b9a6f05'
STOCK = '11dcdbbaeb18ff87fdd3b652edc9e335405f7705'
FREEZE = '009712c7438c7b9857aa06fa9eafc743b46530cf'
GATE = '5f7f80c5e924229ea0aced1ca62465c500bf5062'
MEASURE = '3dc76ff81ff847a5aa8d8464b4a980527de31f58'
SCORED = 'b002ffea126d656ada192661957e644cb3018c71'
ARMS = ('stock', 'reuse', 'camping', 'traffic', 'fixup', 'stealing', 'all')
METHODS = ('zero', 'p3_structure', *ARMS)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def git(*args):
    return subprocess.check_output(['git', *args], cwd=ROOT.parent)


def archive():
    chain = (STOCK, FREEZE, GATE, MEASURE, SCORED)
    for left, right in zip(chain, chain[1:]):
        git('merge-base', '--is-ancestor', left, right)
    hashes = {}

    def source(rev, name):
        raw = git('show', f'{rev}:polymorphic-tensile/graph/origami/{name}.json')
        hashes[name] = hashlib.sha256(raw).hexdigest()
        return json.loads(raw)

    stock = source(STOCK, 'stock')
    old, fresh = source(FREEZE, 'switched'), source(FREEZE, 'fresh-predictions')
    source(GATE, 'fresh-gate')
    source(MEASURE, 'fresh-measure')
    data = source(SCORED, 'switched-scores')
    for name, key in (('switched', 'switched'), ('fresh-predictions', 'fresh'),
                      ('fresh-gate', 'gate'), ('fresh-measure', 'measure')):
        require(data['receipt'][key + '_sha256'] == hashes[name], 'unbound holdout input')
    require(len(stock['rows']) == len(old['rows']) == 330 and len(fresh['rows']) == 9 and
            old['receipt']['reference_sha256'] == hashes['stock'], 'changed reference')
    for frame in (old, fresh):
        require(not frame['receipt']['calibration'] and frame['receipt']['source_revision'] == NATIVE,
                'wrong model revision')
    ids = set()
    for row, prediction in zip(data['rows'], old['rows'] + fresh['rows'], strict=True):
        require(all(row[key] == prediction[key] for key in ('cohort', 'family', 'uid', 'id')),
                'wrong forecast identity')
        key = row['cohort'], row['id']
        require(key not in ids and row['prices']['zero'] == 0, 'duplicate or invalid zero')
        ids.add(key)
        for arm in ARMS:
            value = prediction['delta_pct'][arm]
            require(value == row['prices'][arm], 'unfrozen prediction')
            if value is not None:
                left, right = (prediction[side]['costs'][arm] for side in ('before', 'after'))
                require(min(left, right) > 0 and value == 100 * (right - left) / left, 'bad endpoint')
    return hashes, data


def ranks(values):
    comparisons = values[:, None] - values[None, :]
    return (comparisons > 0).sum(axis=1) + (comparisons == 0).sum(axis=1) / 2


def grouped(errors, rows, key, seed):
    units = [row[key] for row in rows]
    require(all(units), 'missing cluster')
    groups = sorted(set(units)) if key == 'uid' else list(dict.fromkeys(units))
    sample = np.random.default_rng(seed).integers(len(groups), size=(10000, len(groups)))
    values = np.array([np.median(errors[np.array(units) == group], axis=0) for group in groups])
    baseline = np.median(values[:, 0][sample], axis=1)
    intervals = []
    for column in values.T:
        diff = np.median(column[sample], axis=1) - baseline
        intervals.append(np.quantile(diff, [0.025, 0.975]).tolist())
    return len(groups), np.median(values, axis=0), intervals


def summarize(rows, published):
    observed = np.array([row['observed'] for row in rows])
    predicted = np.array([[row['prices'][method] for method in METHODS] for row in rows])
    errors = abs(np.log1p(predicted / 100) - np.log1p(observed[:, None] / 100))
    floors = np.array([row['floor'] if row['noise'] in ('repeat', 'repeat_composite') else np.nan for row in rows])
    sign = abs(observed) > floors
    magnitude = abs(observed) > 2 * floors
    problems, point, interval = grouped(errors, rows, 'problem', 20261216)
    kernels, unit_point, unit_interval = grouped(errors, rows, 'uid', 5105)
    stats = dict(count=len(rows), problems=problems, kernels=kernels, with_floor=int(np.isfinite(floors).sum()),
                 sign_resolved=int(sign.sum()), magnitude_resolved=int(magnitude.sum()), arms={})
    for index, (method, prices) in enumerate(zip(METHODS, predicted.T, strict=True)):
        rho = float(np.corrcoef(ranks(prices), ranks(observed))[0, 1]) if np.ptp(prices) and np.ptp(observed) else None
        right = int((prices[sign] * observed[sign] > 0).sum())
        close = int((abs(prices - observed)[magnitude] <= floors[magnitude]).sum())
        if published and method in published['models']:
            prior = published['models'][method]
            require((published['rows'], published['problems'], published['known_uids']) ==
                    (len(rows), problems, kernels) and prior['correct_sign'] == right and prior['within_floor'] == close
                    and (prior['spearman'] == rho or math.isclose(prior['spearman'], rho, abs_tol=1.e-12)) and
                    np.allclose([prior['problem_error'], prior['uid_error'], *prior['gap_ci']],
                                [point[index], unit_point[index], *interval[index]], rtol=0, atol=1.e-12),
                    'disagrees with paired score: ' + method)
        stats['arms'][method] = dict(problem_error=point[index], uid_error=unit_point[index],
                                     gap_ci=interval[index], uid_gap_ci=unit_interval[index], spearman=rho,
                                     delta_error_vs_stock=point[index] - point[2], ties=int((prices == 0).sum()),
                                     sign_correct=right, within_floor=close)
    return stats


def report():
    hashes, data = archive()
    paired = [row for row in data['rows'] if all(row['prices'][name] is not None for name in METHODS)]
    require(not any(row['family'] == 'kernel_substitution' for row in paired), 'substitution')
    panels = {cohort + '.paired': [row for row in paired if row['cohort'] == cohort]
              for cohort in ('E', 'STRUCT', 'M4', 'F')}
    primary = panels['E.paired']
    for study, stream in [('USO', False), ('StreamK', True)]:
        panels['E.loco.' + study] = [row for row in primary if (row['family'] == 'streamk+ws') == stream]
    for family in ('su_removal', 'column_mode', 'col_stagger_cap'):
        panels['E.paired.' + family] = [row for row in primary if row['family'] == family]
    for name, prefix in [('static', 'sk_'), ('queue', 'ws_')]:
        panels['E.paired.' + name] = [row for row in primary if row['edit_id'].startswith(prefix)]
    panels['E.paired.no950'] = [row for row in primary if row['arch'] != 'gfx950']
    panels['E.steal_only'] = [row for row in primary if row['edit_id'] == 'ws_SQ']
    panels['STRUCT.paired.split'] = [row for row in panels['STRUCT.paired'] if row['family'] != 'cap']
    panels['F.uninterrupted'] = [row for row in panels['F.paired'] if not row['interrupted_attempt']]
    results = {key: summarize(rows, data['panels'][key] if key != 'E.steal_only' else None)
               for key, rows in panels.items()}
    return dict(schema='origami-ext-heldout/1', model=NATIVE,
                nodes=['StaggerU', 'WorkGroupMapping', 'K_START_SPREAD', 'CacheReuse', 'PartialFixup',
                       'GlobalSplitU', 'StreamK', 'WorkAssignment', 'WorkQueueStealing'],
                edges=['stagger and layout -> ordered cache misses -> reuse',
                       'miss phase -> level service -> camping', 'grid cuts -> reduction -> fixup',
                       'queue assignment -> ticket pressure -> stealing'],
                edit_ops=['remove_node(StaggerU)', 'set(WorkGroupMapping)', 'set(GlobalSplitU)',
                          'add_node(StreamK)', 'add_node(WorkQueueStealing)'],
                regime='No kernel substitution. Common projected support per panel, not proof of realized launch. E historical, M4 overlaps, STRUCT separate, F fresh but low power. gfx950 historical off-mode is unverified.',
                predicted_delta=dict(freeze=FREEZE, stock=STOCK, path='Fixed graph closure, one model arm for both sides, 100*(after cycles - before cycles)/before cycles. Per edit in the two frozen rows[].delta_pct maps.',
                                     inputs={name: hashes[name] for name in ('stock', 'switched', 'fresh-predictions')}),
                measured_delta=dict(panels=results, metric='Median absolute log latency ratio error grouped by problem or UID. 95 percent paired bootstrap gaps vs zero. Seed 20261216 primary; equal UID sensitivity seed 5105 is post hoc. No pooling across panels.',
                                    gate=GATE, measurement=MEASURE, joined=SCORED, sha256=hashes),
                evidence=['tools/origami_ext/heldout.py:archive,summarize,report',
                          '009712c7438:polymorphic-tensile/graph/origami/{switched,fresh-predictions}.json:rows',
                          'b002ffea126:polymorphic-tensile/graph/origami/switched-scores.json:rows',
                          'notes/codex-origami-ext.md:Held-out effects'])


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    result = report()
    payload = json.dumps(result, sort_keys=True, indent=2, allow_nan=False) + '\n'
    if args.write:
        with RECORD.open('x') as stream:
            stream.write(payload)
    else:
        require(RECORD.read_text() == payload, 'held-out results changed')
    print('rows sign magnitude', *METHODS)
    for label, row in result['measured_delta']['panels'].items():
        print(label, row['count'], row['sign_resolved'], row['magnitude_resolved'],
              *(f"{stats['problem_error']:.5f}" for stats in row['arms'].values()))
