#!/usr/bin/env python3
"""Usage: codex_review_capv3.py 8ac4c8e47ea — account for published losses and E1 gains, no fitting."""

import argparse
from collections import Counter, defaultdict
from math import expm1, hypot, isclose
from statistics import median

from codex_review_coremenus import close, ratio
from codex_review_corev3 import ARMS, EXCLUDED, Snapshot, exact, keyed, load, prepare, require, strict_json


CAP = {'ccp_CA', 'ccp_band_FA', 'ucp_COL', 'ucp_E1', 'ucp_ON'}


def gains(rows, constants, arm):
    trials = Snapshot('dd1c03e7ec3').csv('data/uso_col_parity_inproc_summary_gfx1201.csv')
    by_source = keyed([row for row in rows.values() if row['usable'] and row['edit_id'] in ('ucp_COL', 'ucp_E1')],
                      'source', 'edit_id')
    totals, errors, detail = Counter(), [], []
    for line, observed in trials.items():
        source = 'origin/pt/uso-col-parity@dd1c03e7ec3:polymorphic-tensile/data/uso_col_parity_inproc_summary_gfx1201.csv:'
        source += str(line)
        before = by_source.pop((source, 'ucp_COL'))
        if observed['word_e1'] == observed['word_col']:
            continue
        after = by_source.pop((source, 'ucp_E1'))
        for row, field in [(before, 'col_vs_off_pct'), (after, 'e1_vs_off_pct')]:
            exact(row, solution=observed['solution'])
            close(float(row['meas_pct']), float(observed[field]))
            close(float(row['noise_pct']), float(observed['tol_pct']))
        full, reduced = [100 * expm1(row['price'](constants, arm)) for row in (before, after)]
        increment = ratio(reduced, full)
        measured = float(observed['e1_vs_col_pct'])
        tolerance = float(observed['tol_pct'])
        price_ok = abs(reduced - float(observed['e1_vs_off_pct'])) <= tolerance
        inc_ok = abs(increment - measured) <= tolerance
        totals['arm'] += price_ok
        totals['increment'] += inc_ok
        totals['both'] += price_ok and inc_ok
        totals['predicted >1 pp benefit'] += full - reduced > 1
        errors.append(abs(increment - measured))
        detail.append((observed['cell'], round(increment, 3), measured, tolerance))
    require(not by_source and len(errors) == 7, 'incomplete active E1 frame')
    return dict(totals), round(median(errors), 5), detail


def check(record, rows, prior):
    require(not record['pinned'].keys() & record['fitted'].keys(), 'overlapping pin and fit')
    constants = prior | record['pinned'] | record['fitted']
    points = keyed(record['cap_rows'], 'mid')
    count = len(points)
    terms = defaultdict(list)
    for mid, row in rows.items():
        if not row['usable'] or row['case'] in EXCLUDED:
            continue
        prediction = row['price'](constants, 'anchored')
        residual = abs(prediction - row['y'])
        noise = float(row['noise_pct'] or 1) / 100
        penalty = 2 * (hypot(1, residual / hypot(noise, .01)) - 1)
        terms[row['family']].append((residual, penalty))
        if row['edit_id'] in CAP:
            item = points.pop((mid,))
            exact(item, **{field: row[field] for field in ('edit_id', 'shape', 'N', 'dtype')})
            close(item['pred_pct'], 100 * expm1(prediction))
            close(item['noise_pct'], 100 * noise)
            close(item['meas_pct'], float(row['meas_pct']))
    require(not points and terms.keys() == record['families'].keys(), 'ablation alignment')
    loss = 0.
    for family, pairs in terms.items():
        saved = record['families'][family]
        errors, costs = zip(*pairs, strict=True)
        require(len(pairs) == saved['n'] and isclose(sum(costs), saved['soft_l1_loss'], abs_tol=1e-8)
                and isclose(median(errors), saved['med_abs_log'], abs_tol=1e-10), family)
        loss += sum(costs)
    require(isclose(loss, record['total_soft_l1_loss'], abs_tol=1e-8), 'loss total')
    diagnostic, center, _ = gains(rows, constants, 'anchored')
    print(count, 'cap rows, loss', round(loss, 3), diagnostic, 'median |increment error| pp', center)


def audit(snapshot, graph):
    records = strict_json(snapshot, 'cap_ablation')
    expected = [0., .05, .1, .3, .6]
    require([result['pinned']['kappa_reuse'] for result in records['window']] == expected, 'ablation roster')
    prior = graph.load_constants(None)
    rows = prepare(snapshot, graph)
    for label, record in zip([*expected, 'window_free'], [*records['window'], records['window_free']], strict=True):
        print(label, end=' ')
        check(record, rows, prior)
    folds = keyed(strict_json(snapshot, 'folds'), 'fold')
    for arm in ARMS:
        constants = prior | folds['LOCO:col_stagger_cap',]['arms'][arm]['constants']
        diagnostics, center, details = gains(rows, constants, arm)
        print('holdout', arm, diagnostics, center)
        if arm == 'structure':
            print('cell, predicted E1/COL %, paired %, floor pp', details)
    graph.CONCURRENCY = 'rectangle'
    print('rectangle', end=' ')
    check(records['rectangle'], prepare(snapshot, graph), prior)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('core')
    args = parser.parse_args()
    source = Snapshot(args.core)
    with load(source) as model:
        audit(source, model)
