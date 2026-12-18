#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools:tools/demand python3 -B -m gfx1201_10.score [--write] [--ledger]."""

import argparse
from collections import Counter, defaultdict
import math
from statistics import median

import numpy as np

from gfx1201_9.panel import json_lines, read_lines
from gfx1201_9.record import edge_weight, gates
from gfx1201_9.score import PRIMARY, fraction, measure, spearman
from gfx1201_10.audit import prefix
from gfx1201_10.panel import OUT, PRICES
from gfx1201_10.release import RELEASE, check
from gfx1201_10.worker import CHUNKS, PROTOCOL, RECEIPTS, forecast, ledger, order
from graph_origami.evidence import encode, parse, publish, require, sha, unique


MEASUREMENTS = OUT / 'measurements.jsonl'
SCORES = OUT / 'scores.json'
METHODS = ('zero', 'stock', 'traffic', 'serial_l2')


def process_clocks(chunks, attempts):
    windows = defaultdict(list)
    for attempt in attempts:
        windows[attempt['chunk']].append(attempt)
    spans = []
    for meta in chunks:
        rows = windows[meta['chunk']]
        wall = rows[-1]['t0'] + rows[-1]['dt'] - rows[0]['t0']
        spans.append(dict(chunk=meta['chunk'], first=meta['first'], last=meta['last'],
                          wall_receipts_s=round(wall, 6), monotonic_lock_s=meta['lock_s']))
    elapsed = attempts[-1]['t0'] + attempts[-1]['dt'] - attempts[0]['t0']
    return dict(lock_s_clock='time.monotonic; not wall time or GPU busy time',
                wall_clock='time.time from first t0 to last t0+dt; not an event clock',
                wall_elapsed_s=round(elapsed, 6), spans=spans,
                longer_wall_spans=sum(row['wall_receipts_s'] > row['monotonic_lock_s'] for row in spans))


def between_runs(primaries, replicas):
    gaps = defaultdict(list)
    for key, primary in primaries.items():
        if primary['cohort'] == 'control':
            continue
        for pair, delta in primary['deltas'].items():
            samples = gaps[pair]
            if key in replicas:
                samples.append(replicas[key]['deltas'][pair]['log_ratio'] - delta['log_ratio'])
    require(gaps and all(gaps.values()), 'missing active replicas for a contrast')
    return {pair: dict(n=len(values), floor=median(map(abs, values)), median_signed_gap=median(values),
                       p90_abs_gap=float(np.quantile(np.abs(values), 0.9))) for pair, values in gaps.items()}


def classify(delta, replica, between):
    value = delta['log_ratio']
    floor = max(delta['floor'], between)
    small = abs(math.expm1(value)) < 0.03
    confirmed = bool(replica and value * replica['log_ratio'] > 0 and
                     abs(replica['log_ratio']) > max(replica['floor'], between))
    resolved = abs(value) > floor and (not small or confirmed)
    return dict(log_ratio=value, within=delta['floor'], between=between, floor=floor, small=small,
                replica_confirms=confirmed, resolved=resolved, magnitude=resolved and abs(value) > 2 * floor)


def combine(primaries, replicas, between):
    for key, primary in primaries.items():
        replica = replicas.get(key)
        labels = {pair: classify(delta, replica and replica['deltas'][pair], between[pair]['floor'])
                  for pair, delta in primary['deltas'].items()}
        yield dict(primary, deltas=labels, replica=replica)


def gains(ids, deltas, estimates, between):
    calls = [index for index, value in enumerate(estimates) if value < 0]
    strong = [index for index in calls if -estimates[index] > 2 * between]

    def wins(indices):
        return sum(deltas[index]['resolved'] and deltas[index]['log_ratio'] < 0 for index in indices)

    hits = wins(calls)
    precision = fraction(hits, len(calls))
    supported = len(calls) >= 20 and precision >= 0.8
    return dict(calls=len(calls), wins=hits, precision=precision, above_twice_between=len(strong),
                above_wins=wins(strong), above_precision=fraction(wins(strong), len(strong)),
                precision_gate=supported, s94_ids=[ids[index] for index in strong] if supported else [])


def bootstrap(actual, predicted):
    require(len(actual) == len(predicted) == 240, 'incomplete primary')
    draws = np.random.default_rng(1217).integers(240, size=(10000, 240))
    errors = np.abs(np.subtract(actual, predicted))
    null = np.abs(actual)
    gap = np.median(errors[draws], axis=1) - np.median(null[draws], axis=1)
    interval = np.quantile(gap, [0.025, 0.975]).tolist()
    return dict(n=len(actual), contrast=PRIMARY, method='serial_l2', reference='zero',
                difference_of_medians=float(np.median(errors) - np.median(null)),
                paired_gap_ci95=interval, passed=interval[1] < 0)


def metrics(rows, prices, pair, between):
    ids = [row['id'] for row in rows]
    deltas = [row['deltas'][pair] for row in rows]
    actual = [delta['log_ratio'] for delta in deltas]
    resolved = [index for index, delta in enumerate(deltas) if delta['resolved']]
    estimates = {method: [prices[key]['contrasts'][pair]['log_ratio'][method] for key in ids]
                 for method in METHODS}
    methods = {}
    for method, predicted in estimates.items():
        hits = sum(actual[index] * predicted[index] > 0 for index in resolved)
        moved = sum(predicted[index] != 0 for index in resolved)
        methods[method] = dict(nonzero=sum(value != 0 for value in predicted), nonzero_resolved=moved,
                               sign_hits=hits, sign=fraction(hits, len(resolved)), sign_if_moved=fraction(hits, moved),
                               spearman=spearman(actual, predicted), median_prediction=median(predicted),
                               median_abs_log_error=median(abs(value - guess) for value, guess in
                                                           zip(actual, predicted, strict=True)),
                               gain=gains(ids, deltas, predicted, between))
    serial = methods['serial_l2']['median_abs_log_error']
    return dict(**edge_weight(rows, pair), resolved=len(resolved), faster=sum(actual[index] < 0 for index in resolved),
                slower=sum(actual[index] > 0 for index in resolved), magnitude=sum(item['magnitude'] for item in deltas),
                small_resolved=sum(deltas[index]['small'] for index in resolved),
                small_unconfirmed=sum(item['small'] and not item['resolved'] and abs(item['log_ratio']) > item['floor']
                                      for item in deltas), median_log=median(actual), between=between,
                median_floor=median(item['floor'] for item in deltas), methods=methods,
                serial_gap={key: serial - methods[key]['median_abs_log_error'] for key in METHODS[:-1]})


def contrasts(rows, prices, between):
    return {pair: metrics(group, prices, pair, stats['floor']) for pair, stats in sorted(between.items())
            if (group := [row for row in rows if pair in row['deltas']])}


def recover(rows, target=None, trigger='strict'):
    cases = []
    for row in rows:
        proposal = target or row['proposal']
        loss, result, direct = (row['deltas'][pair] for pair in
                                (trigger + '/on', proposal + '/on', proposal + '/' + trigger))
        if not loss['resolved'] or loss['log_ratio'] <= 0:
            continue
        parity = abs(result['log_ratio']) <= result['floor']
        faster = result['resolved'] and result['log_ratio'] < 0
        improved = direct['resolved'] and direct['log_ratio'] < 0
        clean = max(item['floor'] for item in (loss, result, direct)) <= 0.03 and abs(row['null_median']) <= 0.01
        cases.append(dict(id=row['id'], proposal=proposal, trigger=trigger, parity=parity,
                          between_parity=abs(result['log_ratio']) <= result['between'],
                          faster=faster, improved=improved, slower=result['resolved'] and not faster,
                          unresolved_outside=not result['resolved'] and not parity,
                          strict_check=improved and (parity or faster) and clean))
    totals = {key: sum(case[key] for case in cases) for key in
              ('parity', 'between_parity', 'faster', 'slower', 'unresolved_outside', 'improved', 'strict_check')}
    return dict(n=len(rows), opportunities=len(cases), **totals, cases=cases)


def score(rows, prices, between, release):
    active = [row for row in rows if row['cohort'] != 'control']
    controls = [row for row in rows if row['cohort'] == 'control']
    require(len(active) == 240 and len(controls) == 24, 'population changed')
    primary = bootstrap([row['deltas'][PRIMARY]['log_ratio'] for row in active],
                        [prices[row['id']]['contrasts'][PRIMARY]['log_ratio']['serial_l2'] for row in active])
    results = contrasts(active, prices, between)
    subsets = release['secondary']['stock_exact_zero']
    require(subsets.keys() == results.keys(), 'unregistered contrast')
    stock_zero = {}
    for pair, keys in subsets.items():
        group = [row for row in active if row['id'] in keys]
        require([row['id'] for row in group] == keys, 'stock-zero drift')
        stock_zero[pair] = 'all' if len(group) == results[pair]['n'] else metrics(group, prices, pair,
                                                                                 between[pair]['floor'])
    groups = defaultdict(list)
    for row in active:
        groups[row['proposal']].append(row)
    recovery = {key: recover(group) for key, group in groups.items()}
    recovery.update(all=recover(active), cap8_vs_col=recover(groups['cap8'], 'cap8', 'col'),
                    panel_ablation=recover(groups['strip'], 'panel'))
    return dict(primary=primary, active=results, controls=contrasts(controls, prices, between),
                stock_exact_zero=stock_zero, recovery=recovery, between=between)


def results():
    items = forecast()
    attempts = prefix(items, check(items, live=False))
    require(len(attempts) == len(order(items)), 'incomplete panel or replica barrier')
    device = {field: attempts[0][field] for field in ('gpu', 'arch', 'clock_khz', 'wgp', 'runtime', 'driver')}
    require(all(all(entry[key] == value for key, value in device.items()) for entry in attempts), 'device drift')
    runs = {run: unique((entry['id'], measure(*items[entry['id']][:2], entry))
                        for entry in attempts if entry['run'] == run) for run in ('primary', 'replica')}
    between = between_runs(runs['primary'], runs['replica'])
    rows = list(combine(runs['primary'], runs['replica'], between))
    prices = {key: item[1] for key, item in items.items()}
    summary = score(rows, prices, between, parse(RELEASE.read_bytes()))
    chunks = read_lines(CHUNKS)
    slots = sum(len(entry['event_us']) for entry in attempts)
    checks, _ = gates(items, attempts)
    primary_checks, packed = gates(items, attempts[:len(items)])
    summary.update(device=device, protocol=parse(PROTOCOL.read_bytes()), chunks=len(chunks),
                   process_clocks=process_clocks(chunks, attempts),
                   lock_s=sum(meta['lock_s'] for meta in chunks), max_lock_s=max(meta['lock_s'] for meta in chunks),
                   statuses=Counter(entry['status'] for entry in attempts), runs=Counter(entry['run'] for entry in attempts),
                   receipts=sha(RECEIPTS.read_bytes()), prices=sha(PRICES.read_bytes()), release=sha(RELEASE.read_bytes()),
                   chunk_digest=sha(CHUNKS.read_bytes()), measurements=sha(json_lines(rows)),
                   median_noise_sd=median(row['noise_sd'] for row in rows),
                   median_enqueue_over_event=median(row['enqueue_over_event'] for row in rows),
                   gates=checks, primary_gates=primary_checks, prepared_cost=packed, slots=slots,
                   replay_checks_including_warmups=5 * slots)
    return rows, summary


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    parser.add_argument('--ledger', action='store_true')
    args = parser.parse_args()
    rows, summary = results()
    publish(MEASUREMENTS, json_lines(rows), args.write)
    publish(SCORES, encode(summary), args.write)
    group = summary['active'][PRIMARY]
    primary = summary['primary']
    print(primary, group['methods']['serial_l2'])
    if args.ledger:
        ledger('score', f"240 active, strict/on serial vs zero pass={primary['passed']}, "
               f"{group['slower']} resolved losses, {group['faster']} resolved wins", primary=primary,
               serial=group['methods']['serial_l2'], device=summary['device'], noise_sd=summary['median_noise_sd'],
               scores=sha(SCORES.read_bytes()), release=summary['release'], receipts=summary['receipts'])
