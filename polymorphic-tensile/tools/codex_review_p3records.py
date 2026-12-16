#!/usr/bin/env python3
"""Usage: codex_review_p3records.py REV (compare production, fingerprint and device graph records; offline)."""

import argparse
from collections import Counter
from itertools import accumulate
import json
from math import isfinite
from statistics import mean

from codex_review_graphrows import Snapshot, delta, exact, groups, positive, unique
from codex_review_library import unique as object_keys
from codex_review_phase3 import keyed
from codex_review_queue import require


FREEZE = Snapshot('445f17d9415')
STATIC = 'sk3-static-streamk'
QUEUES = 'ws-dynamic-rewire'
FIXED = 'persistent-fixed-cost'
PREFIX = 'data/feature_enable_p3_'


def record(snapshot, tag, kind='edits'):
    label = 'feature-enable-p3-' + tag
    obj = json.loads(snapshot.text(f'graph/{kind}/{label}.json'), object_pairs_hook=object_keys)
    require(obj['session'] == 'feature-enable-p3' and obj['id'] == label, label)
    return obj


def data(snapshot, stem, frozen=False):
    path = PREFIX + stem + '.csv'
    if frozen:
        require(snapshot.text(path) == FREEZE.text(path), 'mutated prediction file ' + path)
    return list(snapshot.csv(path).values())


def same(number, reference, units=4):
    if reference in (None, ''):
        require(number is None, (number, reference))
    else:
        require(type(number) in (int, float) and isfinite(number) and
                abs(number - float(reference)) <= .50001 * 10**-units, (number, reference))


def contrast(recorded):
    limit = positive(recorded['ws_vs_q_floor'])
    blocks = [float(term) for term in recorded['ws_vs_q_blocks'].split()]
    require(len(blocks) == 6, 'S/Q block frame')
    metrics = blocks + [float(recorded['ws_vs_q_' + field]) for field in ('mean', 'mincall', 'matched')]
    require(all(map(isfinite, metrics)), 'S/Q values')
    if min(metrics) > limit:
        return 'loss'
    if max(metrics) < -limit:
        return 'win'
    if abs(float(recorded['ws_vs_q_mean'])) <= limit:
        return 'within'
    return 'unresolved'


def host(snapshot, static, dynamic, fixed, summary):
    candidates = static['measurement']['per_cell'] + dynamic['measurement']['per_cell']
    by_arm = keyed(candidates, 'arch', 'cell', 'arm')
    controls = keyed(fixed['measurement']['per_cell_host_timing'], 'arch', 'cell', 'arm')
    require(len(by_arm) == 69 and len(controls) == 21, 'host coverage')
    enables, outcomes, missed_grids, mixed = set(), {}, [], set()
    revised = 'as_predicted_by_mean' in summary
    for arch in ('gfx942', 'gfx950'):
        planned = keyed(data(snapshot, 'frozen_' + arch, True), 'cell')
        observed = keyed(data(snapshot, 'measured_' + arch), 'cell', 'arm')
        for (cell, arm), row in observed.items():
            if not row['meas_delta_mean']:
                require(arch == 'gfx942' and cell == '20', 'unaccounted absence')
                continue
            key = arch, int(cell), arm
            frozen = planned[cell,]
            item = by_arm.pop(key)
            exact(row, identity_binding='compiled', edit_probe_ok=1, edit_launched_ok=1,
                  inc_valid='pass', edit_valid='pass', blocks=6, edit_summary_ok=1)
            require(item['source'] == f'{PREFIX}measured_{arch}.csv: cell={cell},arm={arm}', 'host source')
            for field in ('stratum', 'identity_binding', 'cell_enable', 'verdict'):
                require(item[field] == row[field], (key, field))
            require(item['guard'] == row['guard'].split(' (')[0] and item['ws_vs_q_verdict'] ==
                    (row['ws_vs_q_verdict'].split(' (')[0] or None), 'guard text')
            regime = item['regime']
            for field in 'MNKB':
                require(str(regime[field]) == row[field] == frozen[field], (key, field))
            require(regime['iters_per_tile'] == row['iters'] and regime['tiles'] == row['tiles'] and
                    regime['role'] == row['role'], (key, 'dispatch'))
            for estimate, bound, column in zip(item['predicted_delta'], ('best', 'worst'), ('pred_lo', 'pred_hi'),
                                               strict=True):
                same(estimate, frozen['delta_' + bound + '_' + arm])
                same(estimate, row[column])
            require(item['predicted_decision'] == row['pred_decision'] == frozen['decision_' + arm], key)
            grid = frozen['sk_grid' if arm == 'sk3' else arm + '_dyn_grid']
            if grid != row['edit_final']:
                missed_grids.append((key, grid, row['edit_final']))
            if 'guard_floor' in item:
                same(item['guard_floor'], row['guard_floor'])
            verdict_noise = 'floor_used' if 'guard_floor' in item else 'guard_floor'
            for field, source in [('measured_delta_mean', 'meas_delta_mean'), ('measured_delta_mincall',
                                  'meas_delta_mincall'), ('matched_delta', 'matched_delta'),
                                  ('noise_floor', verdict_noise), ('ws_vs_q_mean', 'ws_vs_q_mean'),
                                  ('ws_vs_q_floor', 'ws_vs_q_floor')]:
                same(item[field], row[source])
            require(abs(delta(row['edit_mean_us'], row['inc_mean_us']) - 100 * item['measured_delta_mean']) <= .05,
                    'fraction vs percent')
            name = f'{arch}:{cell}'
            if revised:
                for field in ('ws_vs_q_mincall', 'ws_vs_q_matched'):
                    same(item[field], row[field])
                for entry, expected in zip(item['ws_vs_q_blocks'], row['ws_vs_q_blocks'].split(), strict=True):
                    same(entry, expected)
            if item['cell_enable'] != 'inc':
                require(item['cell_enable'] == 'sk3', 'unexpected dynamic enable')
                enables.add(name)
            if arm == 'sk4_ws':
                outcomes[name] = contrast(row)
                require((outcomes[name] == 'within') == (item['ws_vs_q_verdict'] == 'as predicted'), name)
                if revised and outcomes[name] == 'within':
                    other = [item['ws_vs_q_mincall'], item['ws_vs_q_matched'], *item['ws_vs_q_blocks']]
                    if any(abs(value) > item['ws_vs_q_floor'] for value in other):
                        mixed.add(name)
            if row['stratum'].startswith('S0'):
                require(item == controls.pop(key), 'S0 overlap')
    require(not by_arm and not controls and len(enables) == 6 and sorted(enables) == sorted(static['verdict']['enabled']),
            'unbound host record')
    require(len(outcomes) == summary['cells'] == 23 and not summary['wins'] and 'win' not in outcomes.values(), 'S/Q')
    require(sorted(name for name, outcome in outcomes.items() if outcome == 'loss') ==
            sorted(summary['losses_on_every_metric']), 'S/Q losses')
    if revised:
        require(summary['as_predicted_by_mean'] == sum(outcome == 'within' for outcome in outcomes.values()),
                'within count')
        require(sorted(summary['unresolved']) == sorted(name for name, outcome in outcomes.items()
                                                       if outcome == 'unresolved'), 'unresolved')
        require(sorted(mixed) == sorted(summary['as_predicted_with_other_metrics_outside']), 'mixed verdicts')
        print('mean within, other metrics outside:', sorted(mixed))
    print('69 production, 21 S0 aliases, statics', sorted(enables), 'S/Q', dict(Counter(outcomes.values())))
    print('unresolved', [name for name, outcome in outcomes.items() if outcome == 'unresolved'], 'intent', missed_grids)
    return 'within the floor elsewhere' in dynamic['verdict']['stealing_helps_production'] and 'unresolved' in outcomes.values()


def fingerprints(snapshot, dynamic, pattern):
    planned = keyed(data(snapshot, 'fingerprint_pred', True), 'grid')
    records = keyed(data(snapshot, 'fingerprint_measured'), 'cap')
    forecasts = dynamic['measurement']['fingerprint']
    require(len(forecasts) == len(planned) == len(records) == 3, 'fingerprint roster')
    for item in forecasts:
        cap = str(item['cap_G'])
        row, prediction = records.pop((cap,)), planned.pop((cap,))
        exact(row, cell=111, status='measured', problems='', all_validated=1, sk4_final=cap, sk4_ws_final=cap,
              sk4_totalItems=304, sk4_ws_totalItems=304, sk4_numQueues=8, sk4_ws_numQueues=8)
        require(prediction['stolen_items'] == item['predicted_stolen_items'] == row['pred_stolen_items'], cap)
        same(item['predicted_S_over_Q'], delta(prediction['rounds_wqs1'], prediction['rounds_wqs0']) / 100)
        for key in ('mean', 'mincall', 'matched'):
            same(item['measured_S_over_Q_' + key], row['sk4_ws_vs_sk4_' + key])
        same(item['noise_floor'], row['sk4_ws_vs_sk4_floor'])
        same(pattern[cap], delta(row['sk4_ws_mean_us'], row['sk4_mean_us']) / 100)
        require(item['faster_blocks'] == row['sk4_ws_vs_sk4_faster_blocks'], cap)
    print('three isolated fingerprints, fractional S/Q', pattern)


def transfers(snapshot, dynamic):
    readings = data(snapshot, 'xcc_gfx942')
    grouped = groups(readings, 'frame', 'cell', 'cap')
    expected = {key for key, rows in grouped.items() if {'sk4', 'sk4_ws'} <= {row['arm'] for row in rows}}
    counts = Counter()
    for item in dynamic['measurement']['per_xcc_transfers']:
        key = item['frame'], str(item['cell']), str(item['cap_G'])
        expected.remove(key)
        frame = keyed(grouped[key], 'arm')
        vectors = [[int(frame[arm,][f'PT_C_X{index}']) for index in range(8)] for arm in ('sk4', 'sk4_ws')]
        require(sum(vectors[0]) == sum(vectors[1]) > 0, key)
        unit = sum(vectors[0]) // 304 if key[1] == '111' else 1
        require(item['unit'] == ('whole tiles' if key[1] == '111' else 'SQ_INSTS_MFMA counts'), key)
        for vector, label in zip(vectors, ('Q_per_xcc', 'S_per_xcc'), strict=True):
            require([value / unit for value in vector] == item[label] and all(value % unit == 0 for value in vector), key)
        difference = [(second - first) // unit for first, second in zip(*vectors, strict=True)]
        prefixes = list(accumulate(difference))
        require(item['net_moved'] * 2 == sum(map(abs, difference)) and
                item['ring_steals_if_xcc_q_runs_queue_q'] == sum(prefixes) - 8 * min(prefixes), key)
        counts[item['unit']] += 1
    require(not expected and len(readings) == 91, 'missing XCC pairs')
    print('XCC pairs, not timed transfers:', dict(counts))


def device(snapshot, fixed):
    measurements = data(snapshot, 'devtime_gfx950')
    groups_by_arm = groups(measurements, 'cell', 'arm')
    require(len(measurements) == 160 and len(groups_by_arm) == 40, 'device input count')
    prices = {}
    for key, rows in groups_by_arm.items():
        require(len(rows) == 4 and len({(row['round'], row['pos']) for row in rows}) == 4, key)
        times = mean(positive(row['dev_mean_us']) for row in rows)
        gap = mean(positive(row['host_us']) for row in rows) - times
        prices[key] = times, gap, int(unique(row['wgs'] for row in rows))
    seen = set()
    for item in fixed['measurement']['device_time_gfx950']:
        key = str(item['cell']), item['arm']
        require(key not in seen and key[1] != 'inc', 'device repeat')
        seen.add(key)
        base, initial, start = prices[key[0], 'inc']
        edited, gap, end = prices[key]
        same(item['device_delta_us'], edited - base, 3)
        same(item['device_delta'], delta(edited, base) / 100)
        same(item['host_minus_device_us'], gap, 3)
        same(item['inc_host_minus_device_us'], initial, 3)
        require(item['inc_workgroups'] == start and item['workgroups'] == end, key)
    require(len(seen) == 30, 'missing device price')
    for cell in ('2', '5', '8', '9', '10'):
        durations = [prices[cell, arm][0] for arm in ('inc', 'sk3', 'sk4', 'sk4_ws')]
        require(all(left < right for left, right in zip(durations, durations[1:])), cell)
        print('gfx950 S0', cell, 'sk3,Q,S device premium us', *(round(time - durations[0], 4) for time in durations[1:]))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('revision')
    snapshot = Snapshot(parser.parse_args().revision)
    static, dynamic, fixed = [record(snapshot, label) for label in (STATIC, QUEUES, FIXED)]
    require(all(doc['prediction']['committed'] == FREEZE.rev[:11] for doc in [static, dynamic, fixed]), 'freeze')
    pattern_record = record(snapshot, 'ws-enable', 'patterns')
    pattern = pattern_record['measured_recovery']
    if 'as_predicted_by_mean' in pattern['production_S_over_Q']:
        units = pattern_record['units']
        require(units['delta'].startswith('fraction') and units['floor'].startswith('fraction')
                and units['time'].startswith('microseconds'), 'fraction and time units')
        swizzle = 'cell38-dtv-swizzle'
        for document in (static, dynamic, fixed, record(snapshot, swizzle), record(snapshot, swizzle, 'patterns')):
            require(document['units'] == units, 'inconsistent units')
    problem = host(snapshot, static, dynamic, fixed, pattern['production_S_over_Q'])
    fingerprints(snapshot, dynamic, pattern['fingerprint_S_over_Q'])
    transfers(snapshot, dynamic)
    device(snapshot, fixed)
    if problem:
        print('ERROR: graph text calls the unresolved contrast within floor')
    return int(problem)


if __name__ == '__main__':
    raise SystemExit(main())
