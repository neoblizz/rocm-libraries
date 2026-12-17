"""Usage: shared by underfill.score and underfill.test_score. All comparisons are descriptive."""

from collections import defaultdict
from math import log1p
from statistics import median

import numpy as np

from graph_origami.evidence import require
from splitcost.statistics import quantiles, rank_correlation
from underfill.arms import METHODS
from underfill.design import CAP, UNCAPPED


SEED, DRAWS = 7107, 10000


class Clusters:
    def __init__(self, rows):
        require(rows and len({row['id'] for row in rows}) == len(rows)
                and len({row['arch'] for row in rows}) == 1, 'empty, duplicate or mixed cluster population')
        groups = defaultdict(list)
        for row in rows:
            require(row['uid'] and row['body'] and type(row['index']) is int and row['index'] >= 0,
                    'bad cluster identity')
            groups[row['uid']].append(row)
        self.groups = [groups[key] for key in sorted(groups)]
        require(all(len({(row['index'], row['body'], row['symbol']) for row in group}) == 1
                    for group in self.groups), 'inconsistent UID')
        self.count = len(self.groups)
        self.draws = np.random.default_rng(SEED).integers(self.count, size=(DRAWS, self.count))

    def vector(self, select):
        values = np.array([median(select(row) for row in group) for group in self.groups], dtype=float)
        require(np.isfinite(values).all(), 'nonfinite statistic')
        return values

    def estimate(self, select):
        values = self.vector(select)
        return np.r_[np.median(values), np.median(values[self.draws], axis=1)]

    def statistic(self, select):
        return quantiles(self.estimate(select))

    def correlation(self, first, second):
        weights = np.zeros((DRAWS + 1, self.count), dtype=np.int32)
        weights[0] = 1
        np.add.at(weights[1:], (np.arange(DRAWS)[:, None], self.draws), 1)
        return rank_correlation(self.vector(first), self.vector(second), weights)


def arm_summary(rows, name):
    observed = [row for row in rows if name in row]
    valid = [row for row in observed if row[name]['identified']]
    result = dict(assigned=len(rows), observed=len(observed), identified=len(valid))
    if not observed:
        return result
    all_times = Clusters(observed)
    busy = Clusters(valid) if valid else None
    result.update(time_uids=all_times.count, busy_uids=busy.count if busy else 0, models={})
    for key in ('busy_per_counter_ns', 'counter_over_event', 'busy_per_event_ns'):
        result[key] = all_times.statistic(lambda row: row[name][key]['median'])
    for method in METHODS:
        values = {}
        for key, population in (('pred_over_event', all_times), ('abs_relative_time', all_times),
                                ('pred_over_busy', busy), ('abs_relative_busy', busy)):
            values[key] = population.statistic(lambda row: row[name]['models'][method][key]) if population else None
        result['models'][method] = values
    return result


def endpoint_summary(rows):
    report = {name: arm_summary(rows, name) for name in ('base_arm', 'split_arm')}
    for scope in ('busy', 'time'):
        joined = [row for row in rows if 'paired_errors' in row and row['paired_errors'][UNCAPPED][scope] is not None]
        report[scope] = dict(pairs=len(joined), complete=len(joined) == len(rows), models={})
        if not joined:
            continue
        group = Clusters(joined)
        report[scope]['uids'] = group.count
        for method in METHODS:
            contrast = group.statistic(lambda row: row['paired_errors'][method][scope])
            low, high = contrast['ci95']
            verdict = 'unresolved'
            if len(joined) < len(rows) or group.count < 2:
                verdict = 'not identified'
            elif low > 0:
                verdict = 'base'
            elif high < 0:
                verdict = 'split'
            quotient = group.statistic(lambda row: row['paired_errors'][method][scope + '_quotient'])
            report[scope]['models'][method] = dict(base_minus_split_abs_relative=contrast, larger_error=verdict,
                                                   relative_quotient=quotient)
    return report


def accuracy(rows):
    observed = [row for row in rows if row.get('measured_delta_pct') is not None]
    if not observed:
        return dict(assigned=len(rows), observed=0)
    population = Clusters(observed)
    methods = set(observed[0]['predicted_delta_pct'])
    require(methods == ({*METHODS, 'zero', CAP} if observed[0]['arch'] == 'gfx1201' else {*METHODS, 'zero'})
            and all(set(row['predicted_delta_pct']) == methods and row['predicted_delta_pct']['zero'] == 0
                    and row['floor'] >= 0 for row in observed), 'inconsistent comparison')
    resolved = [row for row in observed if abs(row['measured_delta_pct']) > row['floor']]
    sized = [row for row in observed if abs(row['measured_delta_pct']) > 2 * row['floor']]
    result = dict(assigned=len(rows), observed=len(observed), uids=population.count, sign_resolved=len(resolved),
                  size_resolved=len(sized), sign_faster=sum(row['measured_delta_pct'] < 0 for row in resolved),
                  change_pct=population.statistic(lambda row: row['measured_delta_pct']),
                  noise_sd_pp=population.statistic(lambda row: row['noise_sd_pp']),
                  floor_pp=population.statistic(lambda row: row['floor']), models={})
    draws = {}
    for method in sorted(methods):
        def prediction(row, model=method):
            return row['predicted_delta_pct'][model]

        def residual(row):
            return log1p(prediction(row) / 100) - log1p(row['measured_delta_pct'] / 100)

        def signed(row):
            return prediction(row) - row['measured_delta_pct']

        def size(row):
            return abs(prediction(row)) - abs(row['measured_delta_pct'])

        draws[method] = population.estimate(lambda row: abs(residual(row)))
        result['models'][method] = dict(loss=quantiles(draws[method]), bias_log=population.statistic(residual),
            change_pct=population.statistic(prediction), signed_error_pp=population.statistic(lambda row: abs(signed(row))),
            absolute_size_error_pp=population.statistic(lambda row: abs(size(row))),
            spearman=population.correlation(prediction, lambda row: row['measured_delta_pct']),
            sign_hits=sum(prediction(row) * row['measured_delta_pct'] > 0 for row in resolved),
            signed_within_floor=sum(abs(signed(row)) <= row['floor'] for row in sized),
            size_within_floor=sum(abs(size(row)) <= row['floor'] for row in sized),
            signed_within_floor_all=sum(abs(signed(row)) <= row['floor'] for row in observed),
            size_within_floor_all=sum(abs(size(row)) <= row['floor'] for row in observed))
    for method, values in draws.items():
        result['models'][method]['vs_zero'] = quantiles(values - draws['zero'])
        if method == CAP:
            result['models'][method]['vs_uncapped'] = quantiles(values - draws[UNCAPPED])
    return result
