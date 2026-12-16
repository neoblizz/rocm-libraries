#!/usr/bin/env python3
"""Usage: python3 tools/codex_graph_overlap_score.py [--check] (score the committed forecast only)."""

import argparse
import json
import math
import subprocess
from collections import Counter, defaultdict
from statistics import median

from codex_graph_bindings import local_keys
from codex_graph_checks import recovery
from codex_graph_evidence import OUT, ROOT, check, collect, csv_rows, publish, table
from codex_graph_model import PRIOR, SUBSTITUTIONS, metrics, spearman, strata, trace
from codex_graph_overlap import PLAN, RECORD, forecast


FREEZE = '9a1870ef82ad999212cc31da9e82c6bf4fb3addf'


def committed(path):
    name = 'polymorphic-tensile/' + str(path.relative_to(ROOT))
    payload = subprocess.check_output(['git', 'cat-file', 'blob', f'{FREEZE}:{name}'], cwd=ROOT)
    check(payload == path.read_bytes(), 'file differs from forecast freeze: ' + name)
    return payload


def frozen_rows(name):
    return csv_rows(name, committed(OUT / name))


def read_plan(rows):
    committed(RECORD)
    check(committed(PLAN) == table(list(forecast())).encode(), 'forecast does not reproduce')
    check(table([row.record() for row in rows]).encode() == committed(OUT / 'measurements.csv'), 'ledger drift')
    prices = {}
    for entry in frozen_rows(PLAN.name):
        row = rows[int(entry['line']) - 2]
        check((entry['key'], entry['scope'], entry['action'], entry['case']) ==
              (row.key, row.scope, row.edit, row.case), 'misbound price ' + row.key)
        prices[row.key] = float(entry['predicted_pct'])
    check(len(prices) == 736, 'forecast key coverage')
    return prices


def balanced(rows, estimates):
    profiles = defaultdict(list)
    better = equal = 0
    for row, estimate in zip(rows, estimates, strict=True):
        actual = math.log1p(row.delta_pct / 100)
        predicted = math.log1p(estimate / 100)
        error = abs(actual - predicted)
        profiles[row.regime.problem].append((actual, predicted, error, abs(actual)))
        better += error < abs(actual)
        equal += error == abs(actual)
    paired = [tuple(map(median, zip(*items))) for items in profiles.values()]
    actual, predicted, error, zero = zip(*paired)
    return dict(better=better, equal=equal, worse=len(rows) - better - equal,
                problem_rho=spearman(actual, predicted), problem_log=median(error), problem_zero=median(zero))


def scores(rows, prices):
    panels = defaultdict(list)
    scales = {(row['axis'], row['fold']): float(row['exposure']) for row in frozen_rows('folds.csv')
              if row['model'] == 'purged'}
    old = {row['key']: row for row in frozen_rows('predictions.csv') if row['scope'] == 'test'}
    for row in rows:
        if row.scope != 'test':
            continue
        panels['pool', 'all'].append(row)
        if row.case != 'policy':
            panels['pool', 'without-policy'].append(row)
        if 'null CI fails' not in row.detail:
            panels['pool', 'null-clean'].append(row)
        panels['case', row.case].append(row)
        for axis, label in strata(row.regime).items():
            panels[axis, label].append(row)
    check(len(old) == len(panels['pool', 'all']) == 720, 'wrong test population')
    for (axis, label), held in sorted(panels.items()):
        original = [float(old[row.key]['predicted_pct']) if axis in ('case', 'pool') else
                    trace(row.regime, row.edit).delta(scales[axis, label]) for row in held]
        controls = [('purged', original), ('prior', [trace(row.regime, row.edit).delta(PRIOR) for row in held]),
                    ('zero', [0] * len(held))]
        for name, values in [('overlap', [prices[row.key] for row in held]), *controls]:
            yield dict(axis=axis, fold=label, model=name, **metrics(held, values), **balanced(held, values))


def menus(rows, prices):
    graph = json.loads(committed(ROOT / 'graph/edits/codex-graph-recovery.json'))
    links = {entry['compensation_edit_id']: entry['id'] for entry in graph['patterns']}
    patterns = {key: links[entry['id']] for entry in graph['edits'] if entry['id'] in links for key in entry['row_keys']}
    frames = defaultdict(dict)
    for row in rows:
        if row.scope in ('test', 'control'):
            frames[row.study, row.cell][row.edit] = row
    for menu in frozen_rows('decisions.csv'):
        if menu['fold'] == 'removal':
            continue
        frame = frames[menu['study'], menu['cell']]
        actions = set(menu['ranked'].split('>'))
        available = [edit for edit in SUBSTITUTIONS[menu['requirement']] if edit in actions]
        check(available[0] == menu['baseline'], 'fallback must win ties')
        named = [(edit, 0 if edit == 'keep' else prices[frame[edit].key]) for edit in available]
        ranking = sorted(named, key=lambda pair: pair[1])
        menu['null_failed'] = menu['null_failed'] == 'True'
        card = recovery(menu, frame, None, patterns, ranking=ranking)
        yield dict(decision_line=menu['_line'], case=menu['fold'], context=menu['context'], **card)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    local_keys()
    rows = collect()
    prices = read_plan(rows)
    reports = list(scores(rows, prices))
    cards = list(menus(rows, prices))
    check(len(cards) == 344 and sum(row['active_opportunities'] for row in cards) == 39, 'menu denominator')
    publish(OUT / 'overlap-scores.csv', table(reports), args.check)
    publish(OUT / 'overlap-decisions.csv', table(cards), args.check)
    for row in reports:
        if row['axis'] in ('case', 'pool') and row['model'] == 'overlap':
            print(row['fold'], row['n'], 'rho / log / zero', row['rho'], row['med_abs_log'], row['zero_med_abs_log'])
    for field in ('offers', 'harms', 'unique_best', 'priced_both', 'active_hits'):
        print(field, Counter(row['case'] for row in cards if row[field]))


if __name__ == '__main__':
    main()
