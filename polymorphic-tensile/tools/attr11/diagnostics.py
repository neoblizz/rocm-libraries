"""Usage: imported by attr11.atlas; signed log costs, paired ranks and declared L4 intervals."""

from collections import defaultdict
from statistics import median

import numpy as np

from attr11 import released
from eval10.score import correlations, gains
from graph_origami.evidence import require, sha
from graph_origami.score import bounds, spearman
from perfwave9.panel import compact
from perfwave9.score import log_ratio


SEED, DRAWS = 11114, 10000


def bind(panel, forecast, labels):
    data = []
    for case in sorted(forecast):
        price, label = forecast[case], labels[case]
        observed = log_ratio(label['observed'])
        methods = {key: log_ratio(value) for key, value in price['delta_pct'].items()}
        residual = {key: observed - value for key, value in methods.items()}
        category = 'win' if observed < 0 else 'loss'
        if not label['resolved']:
            category = 'unresolved'
        else:
            require(observed != 0, 'resolved timing tie')
        pressure = panel in ('A', 'L7', 'L8', 'L9') and price['dtype'].split('/')[0] in ('f16', 'bf16')
        active = panel in ('L3', 'L4', 'L11') or pressure
        if not pressure:
            require(methods['Fp'] == methods['F0'], 'unexpected pressure treatment')
        row = dict(case=case, panel=panel, cell=released.cell(price), dtype=price['dtype'], padded=price['padded'],
                   natural=price['natural'], partial=price['partial_each_way'] * 512 / price['padded'],
                   active=active, arms=price['arms'], resolved=label['resolved'], category=category,
                   observed=observed, predicted=methods, residual=residual, first_us=label['first']['median_us'])
        for arm in 'ST':
            row['grid_' + arm] = row['arms'][arm]['grid']
            row['input_' + arm] = row['arms'][arm]['pressure']
        row['input_change'] = row['input_T'] - row['input_S']
        data.append(row)
    return data


def groups(data):
    strata = defaultdict(list)
    for row in data:
        for dtype in ('all', row['dtype']):
            strata[row['cell'], dtype].append(row)
    for (cell, dtype), rows in sorted(strata.items(), key=lambda item: (item[0][1] != 'all', *item[0])):
        yield dict(panel=rows[0]['panel'], cell=cell, dtype=dtype, bodies=len(rows)), rows


def support(rows):
    return sha(compact([row['case'] for row in rows]))


def med(values):
    return median(values) if values else None


def directions(values):
    return dict(n=len(values), median=med(values), negative=sum(value < 0 for value in values),
                positive=sum(value > 0 for value in values))


def movement(rows, field, rank=True):
    available = [row for row in rows if field in row]
    values = [row[field] for row in available]
    result = directions(values)
    if rank and available:
        result['rho'] = {method: spearman(values, [row['residual'][method] for row in available])
                         for method in available[0]['residual']}
    return result


def agreement(predicted, measured, *, log_level=False):
    from math import log

    pairs = list(zip(predicted, measured, strict=True))
    gaps = [log(actual / model) if log_level else actual - model for model, actual in pairs]
    return dict(n=len(pairs), predicted=med(predicted), measured=med(measured), gap=med(gaps),
                abs_gap=med(list(map(abs, gaps))), rho=spearman(predicted, measured))


def prices(rows):
    methods = {}
    base = 'F0'
    observed = [row['observed'] for row in rows]
    for method in rows[0]['predicted']:
        costs = [row['predicted'][method] for row in rows]
        calls = [row for row in rows if row['predicted'][method] < 0]
        shift = [row['predicted'][method] - row['predicted'][base] for row in rows]
        hits = sum(row['observed'] * row['predicted'][method] > 0 for row in rows if row['resolved'])
        methods[method] = dict(**agreement(costs, observed), hits=hits, gains=gains(calls),
                               shift=directions(shift), delta_error=median(abs(row['residual'][method]) for row in rows)
                               - median(abs(row['residual'][base]) for row in rows))
    return dict(n=len(rows), resolved=sum(row['resolved'] for row in rows),
                always_slower=sum(row['category'] == 'loss' for row in rows),
                wins=sum(row['category'] == 'win' for row in rows), methods=methods)


def draws(rows):
    require([row['case'] for row in rows] == sorted({row['case'] for row in rows}), 'sort unique body IDs')
    random = np.random.default_rng(SEED)
    for _ in range(DRAWS // 250):
        yield random.integers(len(rows), size=(250, len(rows)))


def interval(values):
    valid = values[np.isfinite(values)]
    return dict(draws=len(valid), interval95=bounds(valid) if len(valid) else None)


def bootstrap_errors(rows):
    methods = list(rows[0]['predicted'])
    errors = np.abs([[row['residual'][key] for key in methods] for row in rows])
    samples = np.concatenate([np.median(errors[indices], axis=1) for indices in draws(rows)])
    pairs = [(key, 'F0') for key in methods if key != 'F0'] + [('Fp8', 'Fp-reuse')]
    return {f'{left} minus {right}': interval(samples[:, methods.index(left)] - samples[:, methods.index(right)])
            for left, right in pairs}


def bootstrap_rho(rows, feature, targets):
    values = np.array([[row[feature], *[row[key] if key in row else row['residual'][key] for key in targets]]
                       for row in rows])
    samples = np.concatenate([correlations(values[indices]) for indices in draws(rows)])
    result = {key: interval(samples[:, index]) for index, key in enumerate(targets)}
    if 'F0' in targets:
        result['F0 minus Fp8'] = interval(samples[:, targets.index('F0')] - samples[:, targets.index('Fp8')])
    return result
