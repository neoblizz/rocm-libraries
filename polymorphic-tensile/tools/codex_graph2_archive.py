#!/usr/bin/env python3
"""Usage: python3 tools/codex_graph2_archive.py (CPU replay; no prospective enable gate)."""

import json
import math
from collections import Counter, defaultdict
from statistics import mean

from codex_graph2 import predict
from codex_graph2_freeze import LEDGERS, check, population, records, snapshot, table
from codex_graph2_identify import ARTIFACTS as INITIAL
from codex_graph2_identify import bound, experiment
from codex_graph_evidence import collect, groups, read, snapshot_bytes
from codex_graph_external_score import validate_arms
from codex_graph_p3 import SOURCE, read as acquisition, transfer
from codex_review_queue import check_transfers
from codex_review_ws_panel import ITERS, TOLERANCE, schedule


IDENTIFIED = '772a7ad4b299c2933c8115d95a086853e1cfc99f65ae5a78fc071c84ea7b44e7'
ARTIFACTS = {
    'tools/codex_graph2_identify.py': '8a71995d46ffa8af8d5b98e1e8705eb52f8daceac7bd1889d40f46cf12f5d914',
    'graph/codex-2/identified.json': '3b5b500062a1dc616a46612fd7727123137fac302bd48d72afb37bb8e0193049',
    'graph/codex-2/identification.json': '1eccfd3658a4de2e26b549d7b7595c7f58c1bd68fda746f85447770fc225200c',
    'graph/codex-2/identified.csv': IDENTIFIED,
    'graph/codex/interval-plan.csv': 'c3a46687314d207c7614c42527a93f9bcbc8bab237b19c7f2a7c64ceb5e57ec9',
    'data/codex_ws_pins.json': '1158602d83e85054c2822d0a2da244a7ec6244b439d1a3d105de2a9350de0337',
    'data/feature_enable_p3_measured_gfx942.csv': '415b1699714a64db834e9005040b2488749eed4a2496e471a0b3dbe10cbd6db1',
    'data/feature_enable_p3_measured_gfx950.csv': 'e5e9251e4230abe3a203d57f431f52d79b59bb01ea87c21b5b63be4ef533f304',
}


def verify_ws(slots, pins, plan):
    samples = defaultdict(list)
    for row, (cell, arm, phase, block, position) in zip(slots, schedule(), strict=True):
        contract = plan[cell]['arms'][arm]
        check([row[key] for key in ('cell', 'arm', 'phase', 'block', 'position')] ==
              [cell, arm, phase, str(block), str(position)], 'WS slot order')
        check(row['index'] == str(pins[cell + arm]['index']) and row['uid'] and
              all(row[key] == str(contract[key]) for key in ('uid', 'grid', 'items', 'workspace')), 'WS pin')
        if phase == 'time':
            check(row['hot_iters'] == str(ITERS[cell]) and not row['norm'] and not row['stolen_by_victim']
                  and 0 < float(row['us']) < math.inf, 'WS event')
            samples[cell, arm].append(float(row['us']))
        else:
            check(not row['us'] and not row['hot_iters'] and 0 <= float(row['norm']) < TOLERANCE[cell],
                  'WS validation')
            if phase == 'witness':
                snapshots = row['stolen_by_victim'].split(';')
                check(len(snapshots) == 2, 'missing WS probe')
                for snapshot_row in snapshots:
                    check_transfers(contract['items'], contract['grid'], list(map(int, snapshot_row.split())))
            else:
                check(not row['stolen_by_victim'], 'unexpected WS probe')
    check(len(samples) == 12 and all(len(values) == 12 for values in samples.values()), 'WS frame')
    for row in read('data/codex_ws_measured.csv'):
        edit, base = [mean(samples[row['cell'], arm]) for arm in row['pair']]
        for key, expected in [('base_us', base), ('edit_us', edit), ('mean_pct', 100 * (edit / base - 1))]:
            check(abs(float(row[key]) - expected) < 1e-6, 'WS summary mismatch')


def verify_p3(arch, raw):
    for kind, data in [('frozen', snapshot(f'data/feature_enable_p3_frozen_{arch}.csv')), ('measured', raw)]:
        for (line, row), original in zip(records(data), acquisition(arch, kind), strict=True):
            check(line == original.pop('_line'), 'P3 acquisition line')
            original.pop('_path')
            if kind == 'measured':
                row.pop('identity_binding')
            check(row == original, 'P3 acquisition changed')
    for (cell,), frame in groups([row for _, row in records(raw)], 'cell').items():
        if not frame[0]['arm']:
            check((arch, cell, len(frame)) == ('gfx942', '20', 1), 'unexpected P3 absence')
            continue
        check(len(frame) == 3, 'P3 incomplete or duplicated')
        validate_arms({row['arm']: row for row in frame})
        for row in frame:
            for key in (['block_deltas', 'ws_vs_q_blocks'] if row['arm'] == 'sk4_ws' else ['block_deltas']):
                values = list(map(float, row[key].split()))
                check(len(values) == 6 and all(math.isfinite(value) for value in values), 'P3 partial blocks')


def ledger():
    published = {path: bound(path, expected) for path, expected in ARTIFACTS.items()}
    experiment(True)
    local = collect()
    check(table([item.record() for item in local]).encode() == snapshot(LEDGERS['predecessor']), 'ledger drift')
    plan = json.loads(snapshot('data/codex_ws_plan.json'))
    slots = [item for _, item in records(snapshot('data/codex_ws_slots.csv'))]
    verify_ws(slots, json.loads(published['data/codex_ws_pins.json'])['pins'], plan)
    replay = []
    for arch in ('gfx942', 'gfx950'):
        verify_p3(arch, published[f'data/feature_enable_p3_measured_{arch}.csv'])
        replay.extend(transfer(arch))
        source = dict(records(snapshot_bytes(f'data/feature_enable_p2_measured_{arch}.csv')))
        for item in local:
            if item.study != 'p2-' + arch or item.scope != 'test':
                continue
            row = source[int(item.source.split(':')[1])]
            check(row['blocks'] == '6' and row['n_inc'] == row['n_edit'] == '12' and row['inc_kernel']
                  and row['edit_kernel'] and row['arm'] in ('sk3', 'sk5_ws'), 'P2 repeats or mode')
    materialized = [dict(revision=SOURCE[:11], **item.record(), **result) for item, result in replay]
    check(table(materialized).encode() == snapshot(LEDGERS['transfer']), 'P3 ledger drift')
    return published, {'predecessor': local, 'transfer': [item for item, _ in replay]}


def bind(point, item, row):
    check(item.key == point.key == row['key'] and item.regime == point.geometry and item.scope == 'test'
          and row['frame'] == point.frame and int(row['line']) == point.line and row['family'] == item.case
          and row['path'] == predict(point.geometry, point.action, parts=point.parts).path
          and int(row['parts']) == point.parts and row['scope'] == point.scope
          and row['pin'] == item.pin == str(point.pin), 'wrong forecast binding')
    check(point.pin >= 0 or (point.pin == -1 and point.scope == 'legacy-heuristic'), 'invalid historical index')
    check(item.edit == point.action and bool(item.source and item.geometry) and item.count > 0
          and -100 < item.delta_pct < math.inf and (item.noise_pct is None or 0 <= item.noise_pct < math.inf),
          'bad source')
    if point.family == 'stream':
        check(item.count == 6 and item.reference == ('queue' if item.edit == 'steal_increment' else 'incumbent')
              and (item.study == 'ws' or item.realized_grid == str(item.regime.grid)), 'stream denominator or grid')
    check(-100 < float(row['lower_pct']) <= float(row['predicted_pct']) <= float(row['upper_pct']) < math.inf,
          'invalid forecast interval')


def joined():
    published, frames = ledger()
    baseline = {}
    for _, row in records(published['graph/codex/interval-plan.csv']):
        item = frames['predecessor'][int(row['line']) - 2]
        check(row['key'] == item.key and row['scope'] == item.scope and row['case'] == item.case
              and row['action'] == item.edit and item.key not in baseline, 'predecessor misbinding')
        baseline[item.key] = float(row['predicted_pct'])
    path = 'graph/codex-2/prior.csv'
    plans = [records(bound(path, INITIAL[path])), records(published['graph/codex-2/identified.csv'])]
    for point, (_, prior), (_, fitted) in zip(population(), *plans, strict=True):
        item = frames[point.frame][point.line - 2]
        for row in (prior, fitted):
            bind(point, item, row)
        check(prior['path'] == fitted['path'], 'changed mechanism after identification')
        prices = dict(zero=0.0, prior=float(prior['predicted_pct']), identified=float(fitted['predicted_pct']))
        if point.frame == 'predecessor':
            prices['interval'] = baseline[point.key]
        yield point, item, fitted, prices


if __name__ == '__main__':
    print(Counter((point.frame, point.scope) for point, *_ in joined()))
