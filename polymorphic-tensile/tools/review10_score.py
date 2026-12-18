#!/usr/bin/env python3
"""Usage: python3 -B tools/review10_score.py [calibration_revision] (boundaries and optional exposed C)."""

from collections import Counter
import json
from math import expm1, isfinite, log1p
from statistics import correlation, median
import sys

import numpy as np

from review9_clock import blob, sha
from review9_score import paired, ranks, require
from review10_pressure import bootstrap, resolve


def measurement(events):
    require(len(events) == 32, 'not eight ABBA/BAAB blocks')
    blocks = []
    for offset in range(0, 32, 4):
        left, middle, inner, right = events[offset:offset+4]
        block = [(left, right), (middle, inner)]
        blocks.append(block[::-1] if offset % 8 else block)
    value, floor, sd = paired(blocks)
    return dict(observed=value, floor=floor, sd_pp=sd)


def resolutions(primary, repeats):
    require(len(repeats) >= 2 and repeats.keys() <= primary.keys(), 'missing replicas')
    drift = {key: abs(log1p(item['observed']/100) - log1p(primary[key]['observed']/100))
             for key, item in repeats.items()}
    output = {}
    for key, item in primary.items():
        noise = expm1(median(value for other, value in drift.items() if other != key))
        output[key] = dict(**item, between_pp=100*noise, combined=max(item['floor'], (100+item['observed'])*noise),
                           resolved=resolve(item, repeats.get(key), noise))
    return output


def metrics(keys, results, forecasts, method, exact_cell):
    actual = [results[key]['observed'] for key in keys]
    prediction = [forecasts[key][method] for key in keys]
    require(len(set(keys)) == len(keys) > 0 and all(isfinite(value) and value > -100 for value in actual + prediction),
            'invalid ratio or duplicate key')
    errors = np.array([abs(log1p(value/100) - log1p(call/100)) for value, call in zip(actual, prediction, strict=True)])
    resolved = {key for key in keys if results[key]['resolved']}
    calls = {key for key in keys if forecasts[key][method] < 0}
    wins = {key for key in resolved if results[key]['observed'] < 0}
    large = {key for key in calls if -forecasts[key][method] > 2 * results[key]['between_pp']}
    hits = len(wins & calls)
    eligible = exact_cell and len(calls) >= 20 and 5 * hits >= 4 * len(calls)
    return errors, dict(n=len(keys), median_abs_log=median(errors), resolved=len(resolved),
                        signs=sum(results[key]['observed'] * forecasts[key][method] > 0 for key in resolved),
                        gains=len(calls), hits=hits, precision=hits/len(calls) if calls else None,
                        above=len(large), above_hits=len(large & wins), enabled=sorted(large) if eligible else [])


def primary_interval(errors, candidate='F2+GA3', reference='F0', seed=10030):
    draws = bootstrap({name: errors[name] for name in (candidate, reference)}, seed)
    low, high = np.percentile(draws[candidate] - draws[reference], [2.5, 97.5])
    return median(errors[candidate]) - median(errors[reference]), float(low), float(high), bool(high < 0)


def check_group(keys, results, forecasts, methods, published, eligible):
    observed = [results[key]['observed'] for key in keys]
    resolved = {key for key in keys if results[key]['resolved']}
    slower = {key for key in resolved if results[key]['observed'] > 0}
    require(published['n'] == len(keys) and published['resolved'] == len(resolved) and
            published['always_slower']['hits'] == len(slower) and set(methods) == published['methods'].keys(), 'group')
    if keys:
        require(np.allclose([published['median_observed_pct'], published['median_floor_pp']],
                            [median(observed), median(results[key]['combined'] for key in keys)],
                            rtol=0, atol=1e-11), 'group medians')
    errors = {}
    for method in methods:
        item = published['methods'][method]
        if not keys:
            require(not item['s94']['passed'] and not item['s94']['qualified'] and item['gains']['calls'] == 0
                    and item['median_abs_log_error'] is None, 'unsupported cell')
            continue
        errors[method], stats = metrics(keys, results, forecasts, method, eligible)
        estimates = [forecasts[key][method] for key in keys]
        require(np.allclose([item['median_abs_log_error'], item['median_predicted_pct']],
                            [stats['median_abs_log'], median(estimates)], rtol=0, atol=1e-11), method)
        if min(len(set(estimates)), len(set(observed))) > 1:
            require(abs(item['spearman'] - correlation(ranks(estimates), ranks(observed))) < 1e-11, method)
        else:
            require(item['spearman'] is None, method)
        require(item['hits'] == stats['signs'] and item['resolved'] == len(resolved) and
                item['sign_accuracy'] == (stats['signs']/len(resolved) if resolved else None), method)
        for name, factor in [('gains', 0), ('above_two_floors', 2)]:
            calls = {key for key in keys if forecasts[key][method] < -factor * results[key]['between_pp']}
            wins = len((calls & resolved) - slower)
            require(item[name] == dict(calls=len(calls), losses=len(calls & slower), unresolved=len(calls - resolved),
                                       wins=wins, precision=wins/len(calls) if calls else None), (method, name))
        gate = item['s94']
        require(gate['held_out_cell'] == eligible and gate['passed'] == bool(stats['enabled']) and
                sorted(gate['qualified']) == stats['enabled'] and gate['precision_support'] ==
                (stats['gains'] >= 20 and stats['precision'] >= .8), method)
    return errors


def comparisons(errors, report, candidate, seed):
    draws = bootstrap(errors, seed)
    contrasts = {(method, 'F0') for method in errors if method != 'F0'} | {('F2', 'F1')}
    if 'Fp' in errors:
        contrasts.add(('F2', 'Fp'))
    if 'Fp+M' in errors:
        contrasts.add(('Fp+M', 'Fp'))
    contrasts.update((name, 'F2') for name in errors if name.startswith('F2+'))
    require(set(report['contrasts']) == {' minus '.join(pair) for pair in contrasts}, 'contrasts')
    for left, right in contrasts:
        item = report['contrasts'][left + ' minus ' + right]
        interval = np.percentile(draws[left] - draws[right], [2.5, 97.5])
        require(np.allclose([item['difference'], *item['interval95']],
                            [median(errors[left]) - median(errors[right]), *interval], rtol=0, atol=1e-11), (left, right))
    inference = report['inference']
    name = candidate + ' minus F0'
    require(inference['contrast'] == name and inference['seed'] == seed and inference['draws'] == 10000 and
            inference['n'] == len(errors[candidate]) and inference['upper_below_zero'] == (inference['interval95'][1] < 0)
            and all(inference[key] == value for key, value in report['contrasts'][name].items()), name)
    print(name, inference['difference'], inference['interval95'], 'pass', inference['upper_below_zero'])


def calibration(revision):
    report = json.loads(blob(revision, 'graph/eval10/c-calibration.json'))
    def source(name):
        raw = blob('117f0c31d76', 'graph/perfwave9/c-' + name + '.json')
        if name in ('C', 'strict-projection'):
            require(sha(raw) == report['trace_sha256' if name == 'C' else 'forecast_sha256'], name)
        return json.loads(raw)
    plan = source('plan')['rows']
    jobs, trace, projection = source('jobs')['jobs'], source('C'), source('strict-projection')
    methods = projection['ordered_methods']
    keys = [row['id'] for row in plan]
    require(report['exposed'] and report['panel'] == 'C' and methods == report['methods'] and
            len(set(keys)) == len(plan) == 512 and set(keys) == trace['rows'].keys() == projection['rows'].keys(), 'C plan')
    forecasts = {key: dict(zip(methods, projection['rows'][key], strict=True)) for key in keys}
    aliases = {key: jobs[key]['pairs']['gsu_strict']['edit'] for key in keys}
    require(Counter(aliases.values()) == {'ST': 360, 'AG': 152}, 'strict aliases')
    primary, repeats = [{key: measurement(row['pairs'][aliases[key]][0]) for key, row in trace[name].items()}
                        for name in ('rows', 'replicates')]
    results = resolutions(primary, repeats)
    gaps = [abs(log1p(row['observed']/100) - log1p(primary[key]['observed']/100)) for key, row in repeats.items()]
    noise = report['noise']
    require(len(gaps) == noise['replicated'] == 52 and np.allclose([noise['median_drift_pct'], noise['p90_drift_pct']],
            100 * np.expm1(np.percentile(gaps, [50, 90])), rtol=0, atol=1e-11), 'drift')
    for key, field in [('mirror_resolved', 'floor'), ('drift_resolved', 'combined')]:
        require(noise[key] == sum(abs(row['observed']) > row[field] for row in results.values()), key)
    small = [row for row in results.values() if abs(row['observed']) < 3]
    require(noise['below_three'] == len(small) and noise['below_three_resolved'] == sum(row['resolved'] for row in small), 'small')
    groups = {'all': keys, 'new_macro': [row['id'] for row in plan if row['novel_macro']]}
    for row in plan:
        name = f"GA{row['ga']}/" + ('g1' if row['natural'] == 1 else 'g>1')
        groups.setdefault(name, []).append(row['id'])
    published = {**report['cells'], **report['summaries']}
    require(groups.keys() == published.keys(), 'calibration groups')
    for name, group in groups.items():
        errors = check_group(group, results, forecasts, methods, published[name], False)
        if name == 'all':
            comparisons(errors, report, 'F2', 9315)


def boundaries():
    events = [100, 97, 97, 100, 97, 100, 100, 97] * 4
    require(abs(measurement(events)['observed'] + 3) < 1e-12, 'orientation')
    small = dict(observed=-2, floor=1)
    require(resolve(small, small, 0) and not resolve(small, None, 0)
            and not resolve(small, dict(observed=2, floor=1), 0)
            and not resolve(small, dict(observed=-2, floor=2), 0)
            and resolve(dict(observed=-3, floor=1), None, 0), 'small effect')
    one = dict(observed=0, floor=0)
    first = {0: one, 1: one, 2: one}
    floors = resolutions(first, {0: dict(observed=10, floor=0), 1: one})
    require(floors[0]['between_pp'] == 0 and abs(floors[1]['between_pp'] - 10) < 1e-12, 'own UID drift')
    keys = list(range(20))
    results = {key: dict(observed=-4, resolved=key < 16, between_pp=1) for key in keys}
    forecasts = {key: dict(model=-2 if key == 0 else -4, zero=0) for key in keys}
    errors, full = metrics(keys, results, forecasts, 'model', True)
    zero, flat = metrics(keys, results, forecasts, 'zero', True)
    require(full['precision'] == .8 and full['enabled'] == keys[1:] and flat['precision'] is None and flat['signs'] == 0
            and not metrics(keys[:-1], results, forecasts, 'model', True)[1]['enabled']
            and not metrics(keys, results, forecasts, 'model', False)[1]['enabled'], 'precision or threshold')
    results[15]['resolved'] = False
    require(not metrics(keys, results, forecasts, 'model', True)[1]['enabled'], 'unresolved call')
    values = {'model': errors, 'zero': zero}
    require(primary_interval(values, 'model', 'zero')[-1] and not primary_interval(values, 'zero', 'model')[-1], 'CI')
    print('PASS: paired orientation, repeat, own-UID exclusion, precision, strict floor, exact cell, bootstrap')


if __name__ == '__main__':
    boundaries()
    if len(sys.argv) > 1:
        calibration(sys.argv[1])
