#!/usr/bin/env python3
"""Usage: codex_review_scorecard.py ba543d92523 36e4b52975f. Replay the locked panels, no refits."""

import argparse
from collections import defaultdict
from contextlib import redirect_stdout
import io
from math import expm1, log1p
from statistics import median

from codex_review_corefolds import load
from codex_review_corev3 import ARMS, Snapshot, audit, require
from codex_review_cross import compare, rank
from codex_review_envelope import plan
from codex_review_folds import indexed
from codex_review_graphrows import match
from codex_review_overlap_scores import statistics


def core_summary(peer, rows, held):
    expected = indexed(peer, 'scorecard-core', 'family arm')
    groups = defaultdict(list)
    for mid, row in rows.items():
        if row['usable']:
            groups['all'].append(mid)
            groups[row['family']].append(mid)
            if 'null_failed' not in row['tags']:
                groups['null-clean'].append(mid)
    require((len(groups['all']), len(groups['null-clean'])) == (893, 887), 'score cohort')
    prices = held | {'zero': dict.fromkeys(rows, 0.)}
    for arm in ARMS:
        prices[arm + '-printed'] = {
            mid: log1p(float(row['forecast']['loco_' + arm + '_pct']) / 100) for mid, row in rows.items()}
    for family, members in groups.items():
        for model, estimates in prices.items():
            saved = expected.pop(family + '/' + model)
            grouped = defaultdict(list)
            error, pairs, noise = [], [], []
            for mid in members:
                row, value = rows[mid], estimates[mid]
                actual, price = float(row['meas_pct']), 100 * expm1(value)
                pairs.append((actual, price))
                error.append(abs(row['y'] - value))
                grouped[row['problem']].append(error[-1])
                if row['floor']:
                    noise.append(abs(price - actual) <= float(row['noise_pct']))
            match(saved, rho=rank(pairs), n=len(error), problems=len(grouped), med_abs_log=median(error),
                  problem_log=median(map(median, grouped.values())), floors=len(noise), hits=sum(noise) if noise else None)
            if family in ('all', 'null-clean'):
                print(family, model, saved['rho'], saved['med_abs_log'], saved['problem_log'], saved['hits'])
    require(not expected, 'extra core scores')


def common_summary(peer, rows, held):
    original = Snapshot('8ac4c8e47ea')
    fields = set(original.csv('graph/measurements.csv')[2])
    with redirect_stdout(io.StringIO()), load(original) as model:
        panel, prices, data, observed = compare(original, peer, model)
    interval, _ = plan(peer, 'interval', data)
    prices['interval'] = interval
    expected = indexed(peer, 'scorecard-common', 'family model')
    cases = defaultdict(list)
    retired = []
    for key, source in panel.items():
        mid = source['mid']
        row = rows[mid]
        allowed = {'exclude', 'coverage', 'cell_key', 'problem_key', 'dtypeB'}
        require(all(row[field] == source[field] for field in fields - allowed), (key, mid))
        if not row['usable']:
            require(row['n'] == '4+1' and row['exclude'].startswith('singleton arm'), mid)
            retired.append(mid)
            continue
        prices['core'][key] = 100 * expm1(held['structure'][mid])
        cases['all'].append(key)
        cases[data[key]['case']].append(key)
    require(retired == ['m23298ba0c4'] and len(cases['all']) == 333, retired)
    for case, members in cases.items():
        for label, forecasts in prices.items():
            saved = expected.pop(case + '/' + label)
            result = statistics(members, data, observed, [forecasts[key] for key in members])
            require(set(saved) == set(result) | {'family', 'model'}, set(saved) ^ set(result))
            match(saved, **result)
            print(case, label, len(members), saved['rho'], saved['med_abs_log'], saved['problem_log'],
                  round(result['within_noise'] * len(members)), round(result['within_1pp'] * len(members)),
                  'vs zero', result['better'], result['equal'], result['worse'])
    require(not expected, 'extra common scores')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('core')
    parser.add_argument('peer')
    args = parser.parse_args()
    core, peer = Snapshot(args.core), Snapshot(args.peer)
    with load(core) as model:
        rows, held = audit(core, model)
    core_summary(peer, rows, held)
    common_summary(peer, rows, held)
