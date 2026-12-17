#!/usr/bin/env python3
"""Usage: python3 tools/codex_struct/score.py — paired errors, dependence and registered decisions."""

from math import log
from statistics import median

import numpy as np

from panel import require


SEED = 20261216
DRAWS = 10_000
SCOPES = ('cap', 'under', 'full')
PANELS = ('pooled', 'cap', 'split', 'under', 'full', 'grid8', 'grid40')


def interval(samples):
    return np.percentile(samples, [2.5, 97.5], method='linear').tolist()


def rank_correlation(predicted, observed):
    """Last axis = observations. Ties have average ranks. A constant vector has no rank correlation."""
    def centered(values):
        return np.sign(values[..., :, None] - values[..., None, :]).sum(axis=-1) / 2

    forecast, actual = centered(predicted), centered(observed)
    norm = np.sqrt((forecast**2).sum(axis=-1) * (actual**2).sum(axis=-1))
    return np.divide((forecast * actual).sum(axis=-1), norm,
                     out=np.full_like(norm, np.nan, dtype=float), where=norm > 0)


def rank_statistics(predicted, observed, draws):
    point = float(rank_correlation(predicted, observed))
    if not np.isfinite(point):
        return dict(spearman=None, interval=None, defined_resamples=0)
    samples = rank_correlation(predicted[draws], observed[draws])
    valid = samples[np.isfinite(samples)]
    return dict(spearman=point, interval=interval(valid) if valid.size else None, defined_resamples=len(valid))


def paired(loss):
    count = len(loss['zero'])
    require(count > 0 and all(len(column) == count for column in loss.values()), 'unpaired losses')
    indices = np.random.default_rng(SEED).integers(0, count, (DRAWS, count))
    samples = {key: np.median(column[indices], axis=1) for key, column in loss.items()}
    scores = {key: float(np.median(column)) for key, column in loss.items()}
    controls = {}
    for key in scores:
        controls[key] = dict(median=scores[key], interval=interval(samples[key]),
                             gap_vs_zero=scores[key] - scores['zero'],
                             gap_ci=interval(samples[key] - samples['zero']),
                             model_minus_control=scores['model'] - scores[key],
                             model_minus_control_ci=interval(samples['model'] - samples[key]))
        if key.endswith('_on_p3'):
            controls[key].update(gap_vs_p3=scores[key] - scores['p3'],
                                 gap_vs_p3_ci=interval(samples[key] - samples['p3']))
    return controls, indices


def loss(prediction, actual):
    return abs(log((100 + prediction) / (100 + actual)))


def in_panel(row, panel):
    family = row['family']
    if panel == 'pooled':
        return True
    if panel == 'split':
        return family in ('under', 'full')
    if panel in ('grid8', 'grid40'):
        return family == 'under' and row['groups'] == int(panel[4:])
    return family == panel


def score_panel(rows, pooled=False):
    keys = list(rows)
    require(len({tuple(row['problem']) for row in rows.values()}) == len(keys), 'repeated problem')
    pins = [row['index'] for row in rows.values()]
    distinct = sorted(set(pins))
    actual = np.array([row['measured_delta'] for row in rows.values()])
    columns = {key: np.array([row['prices'][key] for row in rows.values()]) for key in rows[keys[0]]['prices']}
    if pooled:
        for scope in SCOPES:
            mask = np.array([row['family'] == scope for row in rows.values()])
            for base in ('zero', 'p3'):
                columns[f'{scope}_on_{base}'] = np.where(mask, columns['model'], columns[base])
    losses = {name: np.array([loss(price, observed) for price, observed in zip(column, actual, strict=True)])
              for name, column in columns.items()}
    problems, indices = paired(losses)
    for name in ('model', 'zero', 'p3'):
        problems[name]['rank'] = rank_statistics(columns[name], actual, indices)
    kernel_losses = {label: np.array([np.median(column[np.equal(pins, pin)]) for pin in distinct])
                     for label, column in losses.items()}
    by_pin, _ = paired(kernel_losses)
    omitted = {}
    for pin in distinct:
        keep = np.not_equal(pins, pin)
        if keep.any():
            omitted[str(pin)] = float(np.median(losses['model'][keep]) - np.median(losses['zero'][keep]))
    return dict(cases=keys, pins=distinct, problems=problems, equal_pin=by_pin,
                gap_omitting_each_pin=omitted, zero_forecasts=int(np.count_nonzero(columns['model'] == 0)))


def ordering(rows):
    pairs, complete = {}, {}
    for label in ('K1', 'K2', 'K3'):
        short, long = label + 's', label + 'l'
        if short not in rows or long not in rows:
            pairs[label] = None
            continue
        lower, upper = rows[short], rows[long]
        require(lower['index'] == upper['index'] and lower['problem'][:2] == upper['problem'][:2]
                and lower['problem'][2] < upper['problem'][2] and lower['groups'] == upper['groups'] == 8,
                'not a K pair')
        actual = lower['measured_delta'] - upper['measured_delta']
        changes = {key: value - upper['prices'][key] for key, value in lower['prices'].items()}
        pairs[label] = dict(index=lower['index'], measured_pp=actual, predicted_pp=changes,
                            correct=bool(actual * changes['model'] > 0))
        complete.update({short: lower, long: upper})
    count = len(complete) // 2
    hits = sum(item['correct'] for item in pairs.values() if item)
    scores = {method: median(loss(row['prices'][method], row['measured_delta']) for row in complete.values())
              for method in ('model', 'no_cold')} if count else {}
    return dict(pairs=pairs, complete=count, hits=hits, median_error=scores,
                passes=count >= 2 and hits * 2 > count and scores['model'] < scores['no_cold'])


def decide(panels, order):
    pooled = panels['pooled']['problems']
    outcome = {}
    for scope in SCOPES:
        report = panels[scope]
        result = report['problems']['model']
        checks = dict(resolved=result['gap_ci'][1] < 0,
                      multiple_pins=len(report['pins']) >= 2,
                      equal_pin=report['equal_pin']['model']['gap_vs_zero'] < 0,
                      pooled_no_worse=pooled[scope + '_on_zero']['gap_vs_zero'] <= 0)
        if scope == 'under':
            checks.update({label: panels[label]['problems']['model']['gap_vs_zero'] < 0
                           for label in ('grid8', 'grid40')})
            checks['cold_order'] = order['passes']
        outcome[scope] = dict(checks=checks, passes=all(checks.values()))
    combined = dict(resolved=pooled['model']['gap_ci'][1] < 0,
                    no_worse_in_any_family=all(panels[scope]['problems']['model']['gap_vs_zero'] <= 0
                                               for scope in SCOPES))
    outcome['combined'] = dict(checks=combined, passes=all(combined.values()))
    return outcome


def evaluate(rows):
    result = {}
    for label in ('primary', 'all_valid'):
        selected = {name: row for name, row in rows.items() if label == 'all_valid' or row['retained']}
        panels = {}
        for key in PANELS:
            subset = {name: row for name, row in selected.items() if in_panel(row, key)}
            require(subset, 'no eligible cases for ' + key)
            panels[key] = score_panel(subset, pooled=key == 'pooled')
        order = ordering(selected)
        result[label] = dict(panels=panels, k_order=order, decision=decide(panels, order))
    return result
