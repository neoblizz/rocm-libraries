#!/usr/bin/env python3
"""Usage: tools/gfx1201_10/cpu.sh -m gfx1201_10.traversal_score [--write] [--ledger]."""

import argparse
from collections import Counter
import math
from statistics import median, stdev

from gfx1201_9.panel import json_lines
from gfx1201_9.record import witness
from gfx1201_9.score import difference
from gfx1201_10.acquire import log
from gfx1201_10.panel import SESSION
from gfx1201_10.score import between_runs, bootstrap, combine, metrics, process_clocks
from gfx1201_10.traversal import OUT, RULE
from gfx1201_10.traversal_gate import PROBE, forecast
from gfx1201_10.traversal_predict import CYCLES, PAIR
from gfx1201_10.traversal_receipt import DEVICE, SLOTS
from gfx1201_10.traversal_run import GATE_FILES, JOBS, RELEASE, TIMED, prepare
from graph_origami.evidence import encode, parse, publish, require, sha, unique


ROWS = OUT / 'measurements.jsonl'
SUMMARY = OUT / 'scores.json'
EDIT = RULE.with_name(SESSION + '-wgm-measured.json')


def measure(case, row):
    labels = ('on', 'wgm1', 'clone')
    blocks = 2 * len(labels) * CYCLES
    values = {name: [[] for _ in range(blocks)] for name in labels}
    for index, ((block, _, arm), duration) in enumerate(zip(SLOTS * CYCLES, row['event_us'], strict=True)):
        require(duration > 0 and math.isfinite(duration), 'invalid slot')
        cycle = index // len(SLOTS)
        values[labels[arm]][2 * len(labels) * cycle + block].append(math.log(duration))
    centers = {tag: [(left + right) / 2 for left, right in pairs] for tag, pairs in values.items()}
    jitter = {tag: median(abs(left - right) for left, right in pairs) for tag, pairs in values.items()}
    null = difference(centers, 'clone/on')
    observed = median(difference(centers, PAIR))
    within = max(stdev(null), median(map(abs, null)), jitter['on'], jitter['wgm1'])
    return dict(id=case['id'], uid=case['uid'], cohort=case['cohort'], repeat_count=blocks,
                deltas={PAIR: dict(log_ratio=observed, floor=within)}, noise_sd=stdev(null),
                null_median=median(null), null_median_abs=median(map(abs, null)), mirror=jitter,
                median_us={tag: math.exp(median(times)) for tag, times in centers.items()},
                enqueue_over_event=median(host / event for host, event in
                                          zip(row['enqueue_us'], row['event_us'], strict=True)))


def traffic(prices, group):
    ends = [prices[row['id']]['ends'] for row in group]
    estimates = [prices[row['id']]['contrasts'][PAIR]['log_ratio']['serial_l2'] for row in group]
    changed = {field: sum(pair['on']['traffic'][field] != pair['wgm1']['traffic'][field] for pair in ends)
               for field in ('l2_miss_bytes', 'dram_read_bytes', 'concentration')}
    mismatches = {arm: Counter(flag for pair in ends for flag in pair[arm]['stock_flags']) for arm in ('on', 'wgm1')}
    return dict(changed=changed, stock_flags=mismatches, median_abs_forecast=median(map(abs, estimates)),
                min_forecast=min(estimates), max_forecast=max(estimates))


def results():
    batch = prepare(False)
    attempts = batch.audit()
    require(len(attempts) == len(batch.order) == 353, 'incomplete traversal panel or replicas')
    _, items = forecast(False)
    prices = {key: price for key, (_, price) in items.items()}
    runs = {name: unique((entry['id'], measure(items[entry['id']][0], entry)) for entry in attempts
                         if entry['run'] == name) for name in ('wgm_primary', 'wgm_replica')}
    primary, repeat = runs['wgm_primary'], runs['wgm_replica']
    multi = {key: row for key, row in primary.items() if row['cohort'] == 'multi'}
    between = between_runs(multi, repeat)
    require(len(multi) == 240 and between[PAIR]['n'] == 80, 'unexpected between-run support')
    rows = list(combine(primary, repeat, between))
    active = [row for row in rows if row['cohort'] == 'multi']
    single = [row for row in rows if row['cohort'] == 'single']
    null_ids = parse(RELEASE.read_bytes())['secondary']['stock_exact_zero']
    require(null_ids == [row['id'] for row in active], 'revisit non-universal stock-zero subset')
    test = bootstrap([row['deltas'][PAIR]['log_ratio'] for row in active],
                     [prices[row['id']]['contrasts'][PAIR]['log_ratio']['serial_l2'] for row in active])
    test['contrast'] = PAIR
    slots = sum(len(row['event_us']) for row in attempts)
    summary = dict(primary=test, stock_exact_zero='all multi-start primaries', between=between[PAIR],
                   device={field: attempts[0][field] for field in DEVICE}, protocol=parse(PROBE.read_bytes()),
                   forecast_commit=batch.forecast, release_commit=batch.seal, release=witness(RELEASE),
                   measurements=sha(json_lines(rows)), chunks=witness(TIMED / 'chunks.jsonl'),
                   receipts=witness(TIMED / 'receipts.jsonl'), statuses=Counter(row['status'] for row in attempts),
                   runs=Counter(row['run'] for row in attempts), process_clocks=process_clocks(batch.chunks, attempts),
                   slots=slots, checked_replays_including_warmups=slots * 5,
                   equal_fill_pairs=4 * len(attempts), median_noise_sd=median(row['noise_sd'] for row in rows),
                   median_enqueue_over_event=median(row['enqueue_over_event'] for row in rows))
    for name, group in [('multi', active), ('single', single), ('all', rows)]:
        stats = metrics(group, prices, PAIR, between[PAIR]['floor'])
        summary[name] = dict(stats, traffic=traffic(prices, group))
    require(test['difference_of_medians'] == summary['multi']['serial_gap']['zero'], 'inconsistent primary')
    return rows, summary


def record(summary):
    result = parse(RULE.read_bytes())
    result['evidence'].update(forecast_commit=summary['forecast_commit'], release_commit=summary['release_commit'],
                              freeze=witness(RULE), jobs=witness(JOBS), release=witness(RELEASE), probe=witness(PROBE),
                              gates=[witness(path) for path in GATE_FILES], scores=witness(SUMMARY),
                              receipts=summary['receipts'], chunks=summary['chunks'],
                              score_code='tools/gfx1201_10/traversal_score.py:measure,results')
    result['measured_delta'] = dict(primary=summary['primary'], rows=witness(ROWS),
                                    units='paired ln(wgm1/on) latency; positive slower, _pct uses expm1',
                                    field='join id+uid, deltas[wgm1/on].log_ratio, replica separate',
                                    multi=summary['multi'], single=summary['single'], all=summary['all'],
                                    device=summary['device'], runs=summary['runs'], statuses=summary['statuses'],
                                    equal_fill_pairs=summary['equal_fill_pairs'], between=summary['between'],
                                    cost='fixed launch, one packed argument; no extra kernel, workspace or packing',
                                    attribution='total traversal change, not physical cache or channel attribution',
                                    enable=False, rule='S9.4 candidate IDs reported per arm only; no promotion')
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    parser.add_argument('--ledger', action='store_true')
    args = parser.parse_args()
    rows, summary = results()
    publish(ROWS, json_lines(rows), args.write)
    publish(SUMMARY, encode(summary), args.write)
    publish(EDIT, encode(record(summary)), args.write)
    group = summary['multi']
    print(summary['primary'], group['methods']['serial_l2'])
    if args.ledger:
        log('wgm_score', summary['forecast_commit'], f"WGM 8 to 1: 240 multi, pass={summary['primary']['passed']}, "
            f"{group['slower']} losses, {group['faster']} wins", primary=summary['primary'],
            serial=group['methods']['serial_l2'], device=summary['device'], noise_sd=summary['median_noise_sd'],
            scores=sha(SUMMARY.read_bytes()), edit=sha(EDIT.read_bytes()), release_commit=summary['release_commit'])
