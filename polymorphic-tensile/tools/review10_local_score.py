#!/usr/bin/env python3
"""Usage: python3 -B tools/review10_local_score.py [scored_revision] (no argument: synthetic checks only)."""

from collections import defaultdict
import json
from math import expm1, isclose, log, log1p
from statistics import correlation, median, stdev
import sys

import numpy as np

from review9_score import ranks
from review10_pilots import SEAL, blob, panel, require, sha
from review10_pressure import bootstrap
from review10_timed import BASE, audit, schedule


def reconstruct(price, events):
    arms = [*price['arms'], 'clone']
    width = len(arms)
    cycles = price.get('cycles', 1)
    samples = np.empty((width, 2 * width * cycles, 2))
    for index, ((_, slot, arm), duration) in enumerate(zip(list(schedule(width)) * cycles, events, strict=True)):
        samples[arm, index // (2 * width), int(slot >= width)] = log(duration)
    centers = dict(zip(arms, samples.mean(axis=2), strict=True))
    jitters = dict(zip(arms, np.median(abs(samples[:, :, 0] - samples[:, :, 1]), axis=1), strict=True))
    null = (centers['clone'] - centers['on']).tolist()
    noise = max(stdev(null), median(map(abs, null)))
    result = {}
    for pair in price['contrasts']:
        edited, original = pair.split('/')
        result[pair] = (median(centers[edited] - centers[original]), max(noise, jitters[edited], jitters[original]))
    return result, median(null)


def classify(primary, repeat, between):
    value, within = primary
    floor = max(within, between)
    small = abs(expm1(value)) < .03
    confirms = repeat is not None and value * repeat[0] > 0 and abs(repeat[0]) > max(between, repeat[1])
    resolved = abs(value) > floor and (confirms or not small)
    return dict(log_ratio=value, within=within, between=between, floor=floor, small=small, replica_confirms=confirms,
                resolved=resolved, magnitude=resolved and abs(value) > 2 * floor)


def precision(predictions, wins, floor):
    calls = {key for key, value in predictions.items() if value < 0}
    strong = [key for key, value in predictions.items() if value < -2 * floor]
    hits = len(calls & wins)
    above = len(set(strong) & wins)
    passes = len(calls) >= 20 and 5 * hits >= 4 * len(calls)
    return dict(calls=len(calls), wins=hits, precision=hits / len(calls) if calls else None,
                above_twice_between=len(strong), above_wins=above, above_precision=above / len(strong) if strong else None,
                precision_gate=passes, s94_ids=strong if passes else [])


def compare(keys, labels, prices, pair, between, report, additional=()):
    observed = {key: labels[key][pair]['log_ratio'] for key in keys}
    resolved = {key for key in keys if labels[key][pair]['resolved']}
    wins = {key for key in resolved if observed[key] < 0}
    changes = [100 * expm1(value) for value in observed.values()]
    require(report['n'] == len(keys) and report['resolved'] == len(resolved) and report['faster'] == len(wins)
            and report['slower'] == len(resolved - wins) and report['between'] == between
            and report['small_resolved'] == sum(labels[key][pair]['small'] for key in resolved)
            and report['magnitude'] == sum(labels[key][pair]['magnitude'] for key in keys)
            and report['median_log'] == median(observed.values()) and report['signed_median_pct'] == median(changes)
            and report['median_floor'] == median(labels[key][pair]['floor'] for key in keys)
            and report['median_abs_pct'] == median(map(abs, changes))
            and report['p90_abs_pct'] == np.percentile(np.abs(changes), 90), pair)
    errors = {}
    for name in ('zero', 'stock', 'traffic', 'serial_l2', *additional):
        values = {key: prices[key]['contrasts'][pair]['log_ratio'][name] for key in keys}
        errors[name] = np.array([abs(values[key] - observed[key]) for key in keys])
        moved = {key for key, value in values.items() if value != 0}
        hits = sum(values[key] * observed[key] > 0 for key in resolved)
        stats = report['methods'][name]
        require(stats['gain'] == precision(values, wins, between) and stats['sign_hits'] == hits
                and stats['nonzero'] == len(moved) and stats['nonzero_resolved'] == len(moved & resolved)
                and stats['median_prediction'] == median(values.values())
                and stats['median_abs_log_error'] == median(errors[name])
                and stats['sign'] == (hits / len(resolved) if resolved else None)
                and stats['sign_if_moved'] == (hits / len(moved & resolved) if moved & resolved else None), (pair, name))
        if min(len(set(values.values())), len(set(observed.values()))) > 1:
            rho = correlation(ranks(list(values.values())), ranks(list(observed.values())))
            require(isclose(stats['spearman'], rho, abs_tol=1e-12), (pair, name, 'ranks'))
        else:
            require(stats['spearman'] is None, 'constant rank')
    return errors


def recovery(keys, labels, prices, nulls, name, report):
    trigger = 'col' if name == 'cap8_vs_col' else 'strict'
    tag = {'cap8_vs_col': 'cap8', 'panel_ablation': 'strip'}.get(name, name)
    group = [key for key in keys if tag == 'all' or prices[key]['proposal'] == tag]
    cases = []
    for key in group:
        arm = 'panel' if name == 'panel_ablation' else prices[key]['proposal']
        source, target, change = [labels[key][pair] for pair in (trigger + '/on', arm + '/on', arm + '/' + trigger)]
        if not (source['resolved'] and source['log_ratio'] > 0):
            continue
        parity = abs(target['log_ratio']) <= target['floor']
        faster = target['resolved'] and target['log_ratio'] < 0
        better = change['resolved'] and change['log_ratio'] < 0
        clean = abs(nulls[key]) <= .01 and all(item['floor'] <= .03 for item in (source, target, change))
        cases.append(dict(id=key, proposal=arm, trigger=trigger, parity=parity, faster=faster, improved=better,
                          slower=target['resolved'] and target['log_ratio'] > 0,
                          between_parity=abs(target['log_ratio']) <= target['between'],
                          unresolved_outside=not parity and not target['resolved'],
                          strict_check=clean and better and (parity or faster)))
    require(report['cases'] == cases and report['opportunities'] == len(cases) and report['n'] == len(group), name)
    for field in ('parity', 'between_parity', 'faster', 'slower', 'unresolved_outside', 'improved', 'strict_check'):
        require(report[field] == sum(row[field] for row in cases), (name, field))


def main(revision):
    receipts = audit(revision)
    items = panel()
    prices = {key: item[1] for key, item in items.items()}
    active = [key for key in items if items[key][0]['cohort'] != 'control']
    controls = [key for key in items if key not in active]
    require((len(active), len(controls)) == (240, 24), 'population')
    report = json.loads(blob(revision, BASE + 'scores.json'))
    for field, path in [('release', 'release.json'), ('prices', 'predictions.jsonl'), ('receipts', 'receipts.jsonl'),
                        ('measurements', 'measurements.jsonl'), ('chunk_digest', 'chunks.jsonl')]:
        require(report[field] == sha(blob(revision, BASE + path)), field)
    runs = {'primary': {}, 'replica': {}}
    nulls = {}
    for row in receipts:
        key = row['id']
        runs[row['run']][key], null = reconstruct(prices[key], row['event_us'])
        if row['run'] == 'primary':
            nulls[key] = null
    first, repeats = runs['primary'], runs['replica']
    gaps = defaultdict(list)
    for key in active:
        if key in repeats:
            for pair, (value, _) in first[key].items():
                gaps[pair].append(repeats[key][pair][0] - value)
    floors = {pair: median(map(abs, samples)) for pair, samples in gaps.items()}
    require(floors.keys() == report['between'].keys(), 'between coverage')
    for pair, samples in gaps.items():
        require(report['between'][pair] == dict(n=len(samples), floor=floors[pair], median_signed_gap=median(samples),
                                                p90_abs_gap=np.percentile(np.abs(samples), 90)), pair)
    labels = {key: {pair: classify(data, repeats.get(key, {}).get(pair), floors[pair]) for pair, data in pairs.items()}
              for key, pairs in first.items()}
    for key, raw in zip(items, blob(revision, BASE + 'measurements.jsonl').splitlines(), strict=True):
        row = json.loads(raw)
        require(row['id'] == key and row['deltas'] == labels[key] and row['null_median'] == nulls[key]
                and bool(row['replica']) == (key in repeats), key)
        if key in repeats:
            for pair, (value, within) in repeats[key].items():
                delta = row['replica']['deltas'][pair]
                require((value, within) == (delta['log_ratio'], delta['floor']), (key, pair))
    subsets = json.loads(blob(SEAL, BASE + 'release.json'))['secondary']['stock_exact_zero']
    for group, population in [('active', active), ('controls', controls), ('stock_exact_zero', active)]:
        require(report[group].keys() == {pair for key in population for pair in labels[key]}, group)
        for pair, stats in report[group].items():
            keys = [key for key in population if pair in labels[key]]
            if group == 'stock_exact_zero':
                subset = [key for key in keys if prices[key]['contrasts'][pair]['log_ratio']['stock'] == 0]
                require(subset == subsets[pair] and (keys == subset) == (stats == 'all'), pair)
                if stats == 'all':
                    continue
                keys = subset
            errors = compare(keys, labels, prices, pair, floors[pair], stats)
            if group == 'active' and pair == 'strict/on':
                draws = bootstrap({name: errors[name] for name in ('serial_l2', 'zero')}, 1217)
                interval = np.percentile(draws['serial_l2'] - draws['zero'], [2.5, 97.5]).tolist()
                gap = median(errors['serial_l2']) - median(errors['zero'])
                require(report['primary'] == dict(n=240, contrast=pair, method='serial_l2', reference='zero',
                                                 difference_of_medians=gap, paired_gap_ci95=interval,
                                                 passed=interval[1] < 0), 'primary')
    expected = {prices[key]['proposal'] for key in active} | {'all', 'panel_ablation', 'cap8_vs_col'}
    require(expected == report['recovery'].keys(), 'recovery coverage')
    for name in expected:
        recovery(active, labels, prices, nulls, name, report['recovery'][name])
    print('verified', report['primary'], 'recovery groups', len(expected))


def checks():
    price = dict(arms=['on', 'strict'], contrasts=['strict/on'])
    values = [[2, 3, 2][arm] for _, _, arm in schedule(3)]
    deltas, null = reconstruct(price, values)
    require(null == 0 and isclose(deltas['strict/on'][0], log(1.5)) and not deltas['strict/on'][1], 'mirror')
    for repeat, expected in [(None, False), ((-.05, .001), False), ((.02, .02), False), ((.02, .01), True)]:
        require(classify((log1p(.029), 0), repeat, .01)['resolved'] == expected, 'two runs')
    require(not classify((.05, 0), None, .05)['resolved'] and classify((.05, 0), None, .049)['resolved'], 'floor')
    estimates = {key: -.02 if key else -.03 for key in range(20)}
    require(precision(estimates, set(range(16)), .01)['s94_ids'] == [0] and
            not precision(estimates, set(range(15)), .01)['s94_ids'], 'precision threshold')
    estimates.pop(19)
    require(not precision(estimates, set(range(19)), .01)['s94_ids'], 'minimum calls')
    print('synthetic mirror, drift, two-run and gain thresholds passed')


if __name__ == '__main__':
    checks()
    if sys.argv[1:]:
        main(*sys.argv[1:])
