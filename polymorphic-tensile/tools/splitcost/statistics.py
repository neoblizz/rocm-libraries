"""Usage: imported by splitcost.score; paired UID cluster bootstrap, no fitting or sampling of kernels."""

import numpy as np

from graph_origami.evidence import require
from graph_origami.score import bounds
from splitx.score import paired


SEED = 6106
SAMPLES = 10_000


def pair(record):
    events = []
    for turn, block in enumerate(record['blocks']):
        first, second = block[turn % 2], block[1 - turn % 2]
        events.extend((first[0], second[0], second[1], first[1]))
    host = [value / event for value, event in zip(record['host_slots'], events, strict=True)]
    return paired(record['blocks'], host)


def quantiles(draws):
    require(np.isfinite(draws).all(), 'nonfinite statistic')
    return dict(estimate=float(draws[0]), ci95=bounds(draws[1:]))


def weighted_median(values, weights):
    order = np.argsort(values)
    cumulative = np.cumsum(weights[:, order], axis=1, dtype=np.int32)
    count = cumulative[:, -1:]
    low = np.argmax(cumulative >= ((count + 1) // 2), axis=1)
    high = np.argmax(cumulative >= ((count + 2) // 2), axis=1)
    return (values[order[low]] + values[order[high]]) / 2


def ranks(values, weights):
    _, inverse, counts = np.unique(values, return_inverse=True, return_counts=True)
    offsets = np.cumsum(counts) - counts
    masses = np.add.reduceat(weights[:, np.argsort(values)], offsets, axis=1)
    ranked = masses.cumsum(axis=1) - (masses - 1) / 2
    return ranked[:, inverse.ravel()] - (weights.sum(axis=1, keepdims=True) + 1) / 2


def rank_correlation(first, second, weights):
    left, right = ranks(first, weights), ranks(second, weights)
    denominator = np.sqrt(np.sum(weights * left ** 2, axis=1) * np.sum(weights * right ** 2, axis=1))
    valid = denominator > 0
    rho = np.divide(np.sum(weights * left * right, axis=1), denominator, where=valid, out=np.zeros(len(weights)))
    return dict(estimate=float(rho[0]) if valid[0] else None, defined_draws=int(valid[1:].sum()),
                ci95=bounds(rho[1:][valid[1:]]) if valid[1:].any() else None)


def cluster_weights(inverse, unit, samples=SAMPLES):
    require(unit in ('uid', 'problem'), 'unknown unit')
    count = int(inverse.max()) + 1
    indices = np.random.default_rng(SEED).integers(count, size=(samples, count))
    offsets = indices + count * np.arange(samples)[:, None]
    draws = np.bincount(offsets.ravel(), minlength=count * samples).reshape(samples, count)
    weights = np.vstack([np.ones(count, dtype=int), draws])
    return weights if unit == 'uid' else weights[:, inverse]


def score(rows, unit, samples=SAMPLES):
    require(rows and len({row['arch'] for row in rows}) == 1 and len({row['problem'] for row in rows}) == len(rows),
            'mixed population or duplicate problem')
    methods = sorted(rows[0]['prices'])
    require({'ext', 'ext+cost', 'stock', 'zero'} <= set(methods)
            and all(sorted(row['prices']) == methods and row['prices']['zero'] == 0 and row['uid'] for row in rows),
            'missing paired arm or UID')
    ordered = sorted(rows, key=lambda row: (row['uid'], row['problem']))
    uids, inverse = np.unique([row['uid'] for row in ordered], return_inverse=True)
    inverse = inverse.ravel()
    groups = [np.flatnonzero(inverse == index) for index in range(len(uids))]
    weights = cluster_weights(inverse, unit, samples)
    denominators = weights.sum(axis=1)

    def aggregate(values, reducer=np.median):
        return values if unit == 'problem' else np.array([reducer(values[group]) for group in groups])

    def medians(values):
        return weighted_median(aggregate(values), weights)

    def mass(indicator):
        return np.sum(weights * aggregate(indicator, np.mean), axis=1)

    def rate(indicator):
        return quantiles(mass(indicator) / denominators)

    def conditional(eligible, hits):
        numerator = mass(eligible & hits)
        denominator = mass(eligible)
        valid = denominator > 0
        results = np.divide(numerator, denominator, where=valid, out=np.zeros(len(weights)))
        return dict(estimate=float(results[0]) if valid[0] else None, defined_draws=int(valid[1:].sum()),
                    hit_mass=float(numerator[0]), eligible_mass=float(denominator[0]),
                    ci95=bounds(results[1:][valid[1:]]) if valid[1:].any() else None)

    observed = np.array([row['observed'] for row in ordered], dtype=float)
    floor = np.array([row['floor'] for row in ordered], dtype=float)
    require(np.isfinite(observed).all() and (observed > -100).all() and (floor >= 0).all() and np.isfinite(floor).all(),
            'malformed changes')
    sign = abs(observed) > floor
    magnitude = abs(observed) > 2 * floor
    summary = dict(count=int(denominators[0]), clusters=len(uids), observed=quantiles(medians(observed)),
                   floor=quantiles(medians(floor)), sign_resolved=rate(sign), size_resolved=rate(magnitude),
                   speedups=rate(observed < -floor), models={})
    draws = {}
    for name in methods:
        predicted = np.array([row['prices'][name] for row in ordered], dtype=float)
        require(np.isfinite(predicted).all() and (predicted > -100).all(), 'malformed forecast')
        signed = predicted - observed
        size = abs(predicted) - abs(observed)
        residual = np.log1p(predicted / 100) - np.log1p(observed / 100)
        draws[name] = dict(loss=medians(abs(residual)), signed_change_mae_pp=medians(abs(signed)),
                           absolute_size_mae_pp=medians(abs(size)))
        summary['models'][name] = dict(
            **{key: quantiles(value) for key, value in draws[name].items()},
            predicted=quantiles(medians(predicted)), bias_log=quantiles(medians(residual)),
            bias_pp=quantiles(medians(signed)), size_bias_pp=quantiles(medians(size)),
            rank=rank_correlation(aggregate(predicted), aggregate(observed), weights),
            sign_accuracy=conditional(sign, observed * predicted > 0),
            signed_within_floor=conditional(magnitude, abs(signed) <= floor),
            absolute_within_floor=conditional(magnitude, abs(size) <= floor),
            signed_within_floor_all=rate(abs(signed) <= floor), absolute_within_floor_all=rate(abs(size) <= floor),
            predicted_speedups=rate(predicted < 0), forecast_resolved=rate(abs(predicted) > floor))
    for name in methods:
        for benchmark in ('zero', 'ext'):
            summary['models'][name]['vs_' + benchmark] = {
                key: quantiles(value - draws[benchmark][key]) for key, value in draws[name].items()}
    return summary


def contrasts(primary):
    model = primary['uid']['models']['ext+cost']
    first = model['vs_zero']['loss']
    second = model['vs_ext']['loss']
    passed = first['ci95'][1] < 0
    return dict(H1=first | dict(passed=passed), H2=second | dict(confirmatory=passed,
                passed=passed and second['ci95'][1] < 0))
