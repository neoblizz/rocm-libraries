#!/usr/bin/env python3
"""Usage: codex_review_switched5.py [MAIN_REV] — independently audit forecast, support and all scored panels."""

import argparse
from collections import Counter
from math import isfinite
import sys

from codex_review_backtest5 import assemble, check, select, statistics
from codex_review_freeze5 import BASE, FREEZE, GRAPH, PANEL, STOCK, parse, sha, unchanged
from codex_review_frun5 import (
    FRESH, GATE, GATED, INTERRUPTED, MEASURE, MODEL, PREDICT, PRICES, ROOT, commit_time, stamp, verify,
)
from codex_review_pub4 import PREFIX, ancestor, git, published
from codex_review_queue import require
from codex_review_score4 import Contrast, bootstrap


MEASURED = '3dc76ff81ff'
SCORED = 'b002ffea126'
NATIVE = '371a329f7b6'
ARCHIVE = 'graph/origami/switched.json'
SCORES = 'graph/origami/switched-scores.json'
F_EDIT = 'graph/edits/codex-origami-frozen.json'
F_RESULT = 'graph/edits/codex-origami-measured.json'
PRIMARY = ('stock', 'reuse', 'camping', 'traffic', 'fixup', 'stealing', 'all')
METHODS = {'zero', 'p3_structure', *PRIMARY}


def recipe(target, forecast, frame, reference):
    model = published('codex-origami', MODEL)
    native = published('codex-origami-ext', NATIVE)
    revision = PRICES if frame == FRESH else FREEZE
    receipt = parse(target.text(forecast))['receipt']
    require(sha(PRICES, forecast) == sha(target.rev, forecast) and receipt['model_commit'] == model.rev and
            receipt['source_revision'] == native.rev and receipt['frame_sha256'] == sha(revision, frame) and
            receipt['reference_sha256'] == sha(revision, reference) and receipt['calibration'] == [], 'price binding')
    for path, digest in receipt['model_sha256'].items():
        require(sha(MODEL, path) == digest == sha(PRICES, path), 'changed recipe ' + path)
    trees = {path: git('rev-parse', f'{NATIVE}:{path}').decode().strip() for path in
             ('shared/origami', 'bindings/python/rocm-origami')}
    constants = 'graph/origami/constants-ext.json'
    require(receipt['native_trees'] == trees and receipt['native_inputs_sha256'] == sha(NATIVE, constants)
            and receipt['native_inputs'] == parse(native.text(constants)), 'unbound constants')
    cases = parse(target.text(frame))['rows']
    forecasts = parse(target.text(forecast))['rows']
    controls = parse(target.text(reference))['rows']
    for case, row, control in zip(cases, forecasts, controls, strict=True):
        require(all(case[key] == row[key] for key in ('id', 'uid', 'source_index', 'edit', 'base', 'cohort', 'family'))
                and control['id'] == row['id'] and row['delta_pct']['stock'] == control['delta_pct'], 'identity')
        if case['refusal']:
            require('before' not in row and 'after' not in row and all(value is None for value in
                    row['delta_pct'].values()), 'priced refused case')
            continue
        require(control['changed'] == row['changed'] and control['closure'] == row['closure'], 'different closure')
        names = set(PRIMARY) | ({'sliding'} if case['cell']['arch'] == 'gfx1201' else set())
        for side in ('before', 'after'):
            end = row[side]
            require(end['input_sha256'] == control[side]['input_sha256'] and set(end['costs']) == names
                    and end['costs']['stock'] == control[side]['cycles'], 'disabled build or case differs')
            for name, value in end['costs'].items():
                if value is None:
                    require(end['refusals'][name], 'unexplained absence')
                else:
                    require(type(value) in (int, float) and isfinite(value) and 0 < value < sys.float_info.max
                            and name not in end['refusals'], 'invalid analytical cost')
            if 'launch' in end:
                launch = end['launch']
                local = case['cell']['arch'] == 'gfx1201'
                require(local == launch['warm'] and (local or not (launch['mall_phase_excess'] or
                        launch['dram_phase_excess'])), 'wrong warm or calibration regime')
                require(not launch['work_stealing'] or launch['dynamic'], 'stealing on static path')
        for name in names:
            left, right = (row[side]['costs'][name] for side in ('before', 'after'))
            missing = left is None or right is None
            require(row['delta_cycles'][name] == (None if missing else right - left) and
                    row['delta_pct'][name] == (None if missing else 100 * (right - left) / left), 'price math')
    return forecasts


def support(row, name):
    flags = set(row['flags'])
    price = row['prices'][name]
    if price is None:
        return 'unsupported.' + (row['refusal'] or 'native_rejected')
    if row['arch'] == 'gfx950':
        return 'unsupported.off_mode'
    if 'unverified_local_auto_gsu' in flags:
        return 'unsupported.auto_gsu'
    if {'panel_b_unpriced', 'kring_work_unpriced'} & flags:
        return 'unsupported.coordinate'
    if not row['grid_match'] and name not in ('fixup', 'all'):
        return 'unsupported.schedule'
    return 'priced_grid_proxy' if price else 'projected_tie'


def audit_rows(target):
    require(ancestor(MEASURED, 'abf468c96c0') and ancestor('abf468c96c0', SCORED) and ancestor(SCORED, target.rev),
            'score order')
    unchanged(BASE, PRICES, [PREFIX + name for name in (GRAPH, 'graph/param-graph.json', 'tools/graph_core.py',
                                                        'graph/measurements.csv')])
    original = assemble(target)
    historical = recipe(target, ARCHIVE, PANEL, STOCK)
    fresh = recipe(target, PREDICT, FRESH, ROOT + 'controls.json')
    observed = verify(published('codex-origami', MEASURED))
    edit = parse(target.text(F_EDIT))
    result = parse(target.text(F_RESULT))
    require(sha(PRICES, F_EDIT) == result['forecast_sha256'] == sha(target.rev, F_EDIT) and
            commit_time(MODEL) < stamp(edit['frozen_at']) < commit_time(PRICES), 'graph receipt')
    scored = parse(target.text(SCORES))
    receipt, rows = scored['receipt'], scored['rows']
    require(receipt['sha256'] == original['receipt']['sha256'] and receipt['methods'] == list(PRIMARY)
            and len(rows) == 339 and len({row['id'] for row in rows}) == len(rows), 'score coverage')
    for name, revision, path in [('switched', PRICES, ARCHIVE), ('fresh', PRICES, PREDICT), ('gate', GATED, GATE),
                                 ('measure', MEASURED, MEASURE)]:
        require(receipt[name + '_sha256'] == sha(revision, path) == sha(target.rev, path), 'score source ' + name)
    for row, previous in zip(rows[:330], original['rows'], strict=True):
        for name, expected in previous.items():
            check({key: row[name][key] for key in expected} if name == 'prices' else row[name], expected, name)
    for row, data, graph in zip(rows[330:], observed, result['predictions'], strict=True):
        for name in ('id', 'uid', 'family', 'problem', 'observed', 'floor', 'ratios', 'differences', 'noise',
                     'median_us', 'host_at_least_event'):
            check(row[name], data[name], name)
        for name, key in [('host_over_event_max', 'max_host'), ('host_over_event_median', 'host'),
                          ('mirror_null_pct', 'nulls'), ('sd_pct', 'sd')]:
            check(row[name], data[key], name)
        require(row['interrupted_attempt'] == (row['id'] == INTERRUPTED) and graph['id'] == row['id'] and
                graph['measured_delta'] == data['observed'] and graph['pred_pct'] == data['prices']['traffic']
                and graph['bitwise_differences'] == data['differences'], 'graph attachment')
    for row, prediction in zip(rows, historical + fresh, strict=True):
        require(row['id'] == prediction['id'] and row['uid'] == prediction['uid'] and
                set(row['flags']) == {flag for side in ('before', 'after') for flag in
                                      prediction.get(side, {}).get('flags', [])}, 'forecast flags')
        for name, expected in prediction['delta_pct'].items():
            check(row[name] if name == 'sliding' else row['prices'][name], expected, 'forecast ' + name)
        require(row['support'] == {name: support(row, name) for name in PRIMARY}, 'support')
    for cohort, counts in receipt['support'].items():
        require(counts == {method: Counter(row['support'][method] for row in rows if row['cohort'] == cohort)
                           for method in PRIMARY}, 'support table')
    return scored, original['panels']


def cohorts(rows, original):
    groups = {name: select(rows, name, PRIMARY) for name in original}
    for cohort in ('E', 'STRUCT', 'M4', 'F'):
        ledger = [row for row in rows if row['cohort'] == cohort]
        paired = [row for row in ledger if all(row['prices'][key] is not None for key in METHODS)]
        for method in PRIMARY:
            proxy = [row for row in ledger if not row['support'][method].startswith('unsupported.')]
            groups[f'{cohort}.proxy.{method}'] = proxy
            groups[f'{cohort}.moving.{method}'] = [row for row in proxy if row['prices'][method]]
        groups[cohort + '.sliding'] = [dict(row, prices=dict(row['prices'], sliding=row['sliding'])) for row in
                                      paired if row['arch'] == 'gfx1201' and row.get('sliding') is not None]
        if cohort == 'E':
            groups['E.paired.no950'] = [row for row in paired if row['arch'] != 'gfx950']
            for tag, method in [('local', 'traffic'), ('static', 'all'), ('queue', 'all')]:
                for label in ('proxy', 'moving'):
                    parent = f'E.{label}.{method}'
                    groups[parent + '.' + tag] = [row for row in groups[parent] if row in paired and
                        ('local' if row['arch'] == 'gfx1201' else 'queue' if row['edit_id'].startswith('ws_')
                         else 'static') == tag]
        elif cohort == 'F':
            groups['F.paired'] = paired
            groups['F.uninterrupted'] = [row for row in paired if row['id'] != INTERRUPTED]
            for tag in ('active', 'inactive'):
                groups['F.paired.' + tag] = [row for row in paired if row['family'] == tag]
    return groups


def validate(scored, groups):
    require(len(groups) == 109 and groups.keys() == scored['panels'].keys(), 'unexpected panel list')
    checked = 0
    for name, selected in groups.items():
        panel = scored['panels'][name]
        if not selected:
            check(panel, {'rows': 0, 'models': {}}, name)
            continue
        parts = name.split('.')
        expected = {'zero', 'p3_structure', parts[2]} if len(parts) == 3 and parts[1] in ('proxy', 'moving') else METHODS
        require(expected <= panel['models'].keys(), 'missing comparator ' + name)
        for method, actual in panel['models'].items():
            metrics, counts = statistics(selected, name, method)
            check(actual, metrics, name + '/' + method)
            checked += 1
        check({key: value for key, value in panel.items() if key != 'models'}, counts, name)
    print('verified 339 joins;', len(groups), 'panels;', checked, 'model statistics')


def contrasts(groups):
    for name in ('E.paired', 'E.paired.no950', 'E.loco.USO', 'E.loco.StreamK', 'E.moving.all',
                 'E.moving.traffic.local', 'STRUCT.paired.split', 'M4.paired', 'F.paired'):
        group = groups[name]
        for cluster, baseline in [('problem', 'zero'), ('uid', 'zero'), ('problem', 'p3_structure')]:
            data = [Contrast(row['id'], row[cluster], row['prices']['all'], row['observed'], row['prices'][baseline])
                    for row in group]
            estimate = bootstrap(data, seed=5105)
            print(name, cluster, baseline, len(group), estimate['problems'], *(round(value, 7) for value in
                  [*estimate['points'][1], *estimate['intervals'][1]]), 'rho', estimate['rho'])


def residency():
    source = published('codex-origami', PRICES)
    for forecast, frame in ((PREDICT, FRESH), (ARCHIVE, PANEL)):
        counts = Counter()
        for estimate, case in zip(parse(source.text(forecast))['rows'], parse(source.text(frame))['rows'], strict=True):
            require(estimate['id'] == case['id'], 'residency join')
            change = estimate['delta_pct']['traffic']
            if case['cohort'] not in ('F', 'E') or case['cell']['arch'] != 'gfx1201' or change is None:
                continue
            endpoints = [estimate[side] for side in ('before', 'after')]
            require(all(end['launch']['warm'] is True for end in endpoints), 'not warm')
            observations = [end['observables']['traffic'] for end in endpoints]
            misses = [item['l2_miss_bytes'] for item in observations]
            resident = misses == [0, 0]
            group = case['family'] if case['cohort'] == 'F' else 'local E'
            counts[group, resident, change == 0] += 1
            if resident:
                require(change == 0 and all(item['concentration'] == 0 for item in observations), 'resident movement')
            if case['cohort'] == 'F':
                print(case['id'], group, 'misses', *misses, 'concentration', *(item['concentration'] for item in observations))
        print('warm: (group, zero misses both sides, tie)', dict(counts))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('revision', nargs='?', default=SCORED)
    parser.add_argument('--prediction-only', action='store_true', help='audit S4 without loading outcomes')
    args = parser.parse_args()
    if args.prediction_only:
        residency()
    else:
        document, previous = audit_rows(published('codex-origami', args.revision))
        frames = cohorts(document['rows'], previous)
        validate(document, frames)
        contrasts(frames)
