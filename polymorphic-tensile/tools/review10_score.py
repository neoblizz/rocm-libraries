#!/usr/bin/env python3
"""Usage: python3 -B tools/review10_score.py (boundary checks only; no E inputs)."""

from math import expm1, isfinite, log1p
from statistics import median

import numpy as np

from review9_score import paired, require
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
