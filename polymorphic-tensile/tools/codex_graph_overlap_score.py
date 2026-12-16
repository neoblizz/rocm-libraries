#!/usr/bin/env python3
"""Usage: python3 tools/codex_graph_overlap_score.py [--footprint | --interval] [--check]."""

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
from codex_graph_overlap import (FOOTPRINT_PLAN, FOOTPRINT_RECORD, INTERVAL_PLAN, INTERVAL_RECORD,
                                 PLAN, RECORD, forecast)


FREEZE = '9a1870ef82ad999212cc31da9e82c6bf4fb3addf'
FOOTPRINT = 'a539657d4cf2604bab04ed031faf9f00951a4692'
INTERVAL = '8c8bfe94c150e339c23b8d46d027cd8ec41ff44a'


def committed(path, revision=FREEZE):
    name = 'polymorphic-tensile/' + str(path.relative_to(ROOT))
    payload = subprocess.check_output(['git', 'cat-file', 'blob', f'{revision}:{name}'], cwd=ROOT)
    check(payload == path.read_bytes(), 'file differs from forecast freeze: ' + name)
    return payload


def frozen_rows(name):
    return csv_rows(name, committed(OUT / name))


def read_plan(rows, footprint=False, interval=False):
    source, revision = PLAN, FREEZE
    committed(RECORD)
    if footprint or interval:
        source, revision = FOOTPRINT_PLAN, FOOTPRINT
        committed(FOOTPRINT_RECORD, FOOTPRINT)
    if interval:
        source, revision = INTERVAL_PLAN, INTERVAL
        committed(INTERVAL_RECORD, INTERVAL)
    plan = committed(source, revision)
    check(plan == table(list(forecast(footprint, interval))).encode(), 'forecast does not reproduce')
    check(table([row.record() for row in rows]).encode() == committed(OUT / 'measurements.csv'), 'ledger drift')
    prices, limits = {}, {}
    for entry in csv_rows(source.name, plan):
        row = rows[int(entry['line']) - 2]
        check((entry['key'], entry['scope'], entry['action'], entry['case']) ==
              (row.key, row.scope, row.edit, row.case), 'misbound price ' + row.key)
        prices[row.key] = float(entry['predicted_pct'])
        if interval:
            low, high = (float(entry[key]) for key in ('lower_pct', 'upper_pct'))
            check(-100 < low <= prices[row.key] <= high < math.inf, 'invalid range')
            limits[row.key] = low, high
    check(len(prices) == 736, 'forecast key coverage')
    return prices, limits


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


def scores(rows, prices, model):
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
        for name, values in [(model, [prices[row.key] for row in held]), *controls]:
            yield dict(axis=axis, fold=label, model=name, **metrics(held, values), **balanced(held, values))


def coverage(rows, limits):
    panels = defaultdict(list)
    for row in rows:
        if row.scope == 'test' and row.regime.arch == 'gfx1201':
            panels['all'].append(row)
            panels[row.case].append(row)
    for name, panel in panels.items():
        signed = correct = inside = floors = in_floor = 0
        widths = []
        for row in panel:
            low, high = limits[row.key]
            signed += low > 0 or high < 0
            correct += (low > 0 and row.delta_pct > 0) or (high < 0 and row.delta_pct < 0)
            inside += low <= row.delta_pct <= high
            widths.append(high - low)
            if row.noise_pct is not None:
                floors += 1
                in_floor += low - row.noise_pct <= row.delta_pct <= high + row.noise_pct
        yield dict(case=name, n=len(panel), signed=signed, direction_agrees=correct, inside=inside,
                   with_noise=floors, inside_plus_noise=in_floor, median_span_pp=median(widths),
                   point_intervals=widths.count(0))


def stability(rows, prices):
    """Delete one whole problem, keeping prices fixed and arm weights unchanged."""
    panels = defaultdict(list)
    for row in rows:
        if row.scope != 'test':
            continue
        actual = math.log1p(row.delta_pct / 100)
        errors = row.regime.problem, abs(actual - math.log1p(prices[row.key] / 100)), abs(actual)
        panels['all'].append(errors)
        panels[row.case].append(errors)
        if row.case != 'policy':
            panels['without-policy'].append(errors)
        if 'null CI fails' not in row.detail:
            panels['null-clean'].append(errors)
    for name, panel in panels.items():
        gaps = []
        for problem in {entry[0] for entry in panel}:
            model, zero = zip(*[(error, base) for group, error, base in panel if group != problem])
            gaps.append(median(model) - median(zero))
        yield dict(case=name, problems=len(gaps), beats_zero=sum(gap < 0 for gap in gaps),
                   ties_zero=gaps.count(0), loses=sum(gap > 0 for gap in gaps),
                   min_gap=min(gaps), max_gap=max(gaps))


def menus(rows, prices, limits):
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
        if limits:
            bounds = {edit: (0, 0) if edit == 'keep' else limits[frame[edit].key] for edit in available}
            choice = card['choice']
            gap = min(bounds[arm][0] for arm in available if arm != choice) - bounds[choice][1]
            card.update(worst_gap_pp=gap, dominates=gap > 0 and not menu['null_failed'])
        yield dict(decision_line=menu['_line'], case=menu['fold'], context=menu['context'], **card)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--footprint', action='store_true')
    mode.add_argument('--interval', action='store_true')
    args = parser.parse_args()
    model = 'interval' if args.interval else 'footprint' if args.footprint else 'overlap'
    local_keys()
    rows = collect()
    prices, limits = read_plan(rows, args.footprint, args.interval)
    reports = list(scores(rows, prices, model))
    cards = list(menus(rows, prices, limits))
    check(len(cards) == 344 and sum(row['active_opportunities'] for row in cards) == 39, 'menu denominator')
    publish(OUT / f'{model}-scores.csv', table(reports), args.check)
    publish(OUT / f'{model}-decisions.csv', table(cards), args.check)
    if limits:
        publish(OUT / 'interval-coverage.csv', table(list(coverage(rows, limits))), args.check)
        publish(OUT / 'interval-stability.csv', table(list(stability(rows, prices))), args.check)
    for row in reports:
        if row['axis'] in ('case', 'pool') and row['model'] == model:
            print(row['fold'], row['n'], 'rho / log / zero', row['rho'], row['med_abs_log'], row['zero_med_abs_log'])
    for field in ('offers', 'harms', 'unique_best', 'priced_both', 'active_hits'):
        print(field, Counter(row['case'] for row in cards if row[field]))


if __name__ == '__main__':
    main()
