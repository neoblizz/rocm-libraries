"""Usage: from cpu11.evaluate import evaluate. Cross-check after eval11 disclosure, not an acquisition tool."""

from collections import defaultdict
import math
from statistics import median

import numpy as np
from scipy.stats import rankdata

from cpu11 import contrast, forecast, wire
from graph_origami.evidence import require, unique


def primary(seed):
    require(isinstance(seed, int) and seed > 0 and seed != wire.SEED, 'need distinct W bootstrap seed from eval11')
    return dict(forecast.PRIMARY, seed=seed)


def paired_gap(observed, predicted, reference, draws):
    loss = np.abs(np.subtract(observed, predicted))
    base = np.abs(np.subtract(observed, reference))
    differences = np.median(loss[draws], axis=1) - np.median(base[draws], axis=1)
    interval = np.quantile(differences, [.025, .975]).tolist()
    return dict(gap=float(np.median(loss) - np.median(base)), interval=interval, passed=interval[1] < 0)


def correlation(actual, predicted):
    if len(set(actual)) < 2 or len(set(predicted)) < 2:
        return None
    return float(np.corrcoef(rankdata(actual), rankdata(predicted))[0, 1])


def method_summary(deltas, values):
    require(len(deltas) == len(values) > 0 and all(map(math.isfinite, values)), 'incomplete predictions')
    actual = [delta['log_ratio'] for delta in deltas]
    resolved = [index for index, delta in enumerate(deltas) if delta['resolved']]
    calls = [index for index, estimate in enumerate(values) if estimate < 0]
    strong = [index for index in calls if -values[index] > 2 * deltas[index]['between']]
    wins = {index for index in resolved if actual[index] < 0}
    hits = sum(values[index] * actual[index] > 0 for index in resolved)
    successes = len(wins.intersection(calls))
    precision = successes / len(calls) if calls else None
    supported = len(calls) >= 20 and precision >= .8
    return dict(n=len(values), median_prediction=median(values), median_observed=median(actual),
                median_abs_error=median(abs(label - prediction) for label, prediction in zip(actual, values, strict=True)),
                spearman=correlation(actual, values), resolved=len(resolved), sign_hits=hits,
                sign_accuracy=hits / len(resolved) if resolved else None,
                calls=len(calls), wins=successes, precision=precision, above_twice_between=len(strong),
                above_wins=len(wins.intersection(strong)), precision_gate=supported,
                s94_count=len(strong) if supported else 0)


def margins(cases, grades, prices):
    buckets = defaultdict(list)
    for case in cases:
        for group in ('all', 'K=' + str(case['K']), 'work=' + case['budget']):
            buckets[group].append(case['id'])
    return {group: method_summary([grades[key]['B/N'] for key in ids],
                                  [prices[key]['contrasts']['B/N']['log_ratio']['total'] for key in ids])
            for group, ids in buckets.items()}


def evaluate(cases, prices, first, repeat, seed):
    contract = primary(seed)
    count = contract['n']
    ids = [case['id'] for case in cases]
    require(len(cases) == count and set(ids) == prices.keys() == first.keys() == repeat.keys(), 'incomplete panel')
    for field in ('id', 'index', 'uid', 'symbol', 'body', 'code', 'problem'):
        unique((case[field], case['id']) for case in cases)
    for case in cases:
        key = case['id']
        require(all(prices[key][field] == case[field] for field in ('id', 'index', 'code', 'uid')) and
                all(rows[key]['id'] == key and rows[key]['phase'] == phase
                    for rows, phase in ((first, 'first'), (repeat, 'repeat'))), 'not a paired body')
    observed = contrast.panel(first, repeat)
    grades = observed['rows']
    draws = np.random.default_rng(seed).integers(count, size=(contract['draws'], count))
    scores = {}
    for pair in wire.PAIRS:
        deltas = [grades[key][pair] for key in ids]
        labels = np.array([delta['log_ratio'] for delta in deltas])
        predictions = {method: [prices[key]['contrasts'][pair]['log_ratio'][method] for key in ids]
                       for method in ('zero', *forecast.METHODS)}
        results = {method: method_summary(deltas, values) for method, values in predictions.items()}
        limits = np.quantile(np.median(labels[draws], axis=1), [.025, .975]).tolist()
        scores[pair] = dict(median_log_ci95=limits, methods=results, **observed['summary'][pair])
        if pair == contract['contrast']:
            comparison = {reference: paired_gap(labels, predictions['total'], predictions[reference], draws)
                          for reference in contract['references']}
    passed = observed['controls_clear'] and all(check['passed'] for check in comparison.values())
    return dict(primary=contract, comparison=comparison, controls_clear=observed['controls_clear'],
                control_failures=observed['failures'], passed=passed, contrasts=scores,
                margins=margins(cases, grades, prices), dispatch=False)
