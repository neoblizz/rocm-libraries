#!/usr/bin/env python3
"""Usage: codex_review_mag_id.py REV [--supplement] — check recorded full and fold constants; never fit."""

import argparse
from collections import Counter, defaultdict
import json
import math
from statistics import mean, median

import numpy as np

from codex_review_archive2 import keyed, metrics, rho
from codex_review_corefolds import load
from codex_review_corev3 import strict_json
from codex_review_graphrows import Snapshot
from codex_review_library import unique
from codex_review_mag import FREEZE, PROBES, TRIPLE, by_id, contrast, derivative, digest, dimensions, launch, pair
from codex_review_mag_raw import RESULT, inputs
from codex_review_pub3 import introduced
from codex_review_queue import require


FIT = 'graph/graph-mag-constants.json'
LOCK = {RESULT: 'cd8db31749c87407a27c22bada710b1365cd6c6a50a2fc3a80173305e05b5fde',
        FIT: 'bc4df1a6c453af0950875faa41295d8af9bed62b0328b17063e04f64a3a84c80',
        'graph/eval/graph-mag-id-blind.json': 'b0dcde2a83575e8a946d1da6a0c9436452e26c1394d88e6ecd03eb0979756b62'}
AXES = ('rho_band', 'token_band', 'dtype')


def close(actual, expected, label, tolerance=1e-11):
    if isinstance(expected, dict):
        require(actual.keys() == expected.keys(), (label, actual.keys() ^ expected.keys()))
        for field, truth in expected.items():
            close(actual[field], truth, (label, field), tolerance)
    elif isinstance(expected, float):
        require(actual is not None and abs(actual - expected) <= tolerance, (label, actual, expected))
    else:
        require(actual == expected, (label, actual, expected))


def binding(snapshot, path):
    return dict(path=path, sha256=digest(snapshot, path))


def support(snapshot):
    design, probes = inputs(snapshot)
    require(all(digest(snapshot, path) == expected for path, expected in LOCK.items()), 'ID result drift')
    ledger = by_id(snapshot.csv(RESULT).values())
    rows = {}
    for key, row in ledger.items():
        if row['retained'] == '1':
            rows[key] = dict(row, problem=dimensions(design[key], 'MNK'), observed=float(row['delta_pct']),
                             floor=float(row['floor_pct']), design=design[key], probe=probes[key])
    require(len(rows) == 92 and len({row['problem'] for row in rows.values()}) == 67, 'ID support')
    return rows


def partition(rows, axis):
    groups = defaultdict(dict)
    for key, row in rows.items():
        groups[row[axis]][key] = row
    return groups


def score(rows, prices):
    samples = [(row['observed'], prices[key], row['floor']) for key, row in rows.items()]
    observed, predicted, _ = zip(*samples, strict=True)
    errors = [math.log1p(price / 100) - math.log1p(value / 100) for value, price, _ in samples]
    resolved = [value * price > 0 for value, price, floor in samples if abs(value) > max(1., 3 * floor)]
    return dict(n=len(samples), problems=len({row['problem'] for row in rows.values()}),
                med_abs_log=median(map(abs, errors)), zero_med_abs_log=median(abs(math.log1p(val/100)) for val in observed),
                median_signed_log_error=median(errors), n_resolved=len(resolved), sign_acc=mean(resolved) if resolved else None,
                within_one_floor=mean(abs(price - value) <= floor for value, price, floor in samples),
                zero_within_one_floor=mean(abs(value) <= floor for value, _, floor in samples),
                spearman=rho(observed, predicted) if len(samples) >= 5 else None)


def blind(snapshot, rows):
    published = strict_json(snapshot, 'graph-mag-id-blind')
    frame = by_id(json.loads(snapshot.text(FREEZE), object_pairs_hook=unique)['cells'])
    require(published['frozen'] == binding(snapshot, FREEZE) and published['cells'] == binding(snapshot, RESULT), 'bindings')
    arms = {f'{model}/{window}' for model in ('priors', 'phase1_calibrated') for window in ('primary', 'probe')}
    require(arms == published['arms'].keys(), 'blind arms')
    print('WGM / occupancy', Counter((row['probe']['wgm'], row['probe']['occupancy']) for row in rows.values()))
    for model in ('priors', 'phase1_calibrated'):
        changes = {}
        for key in rows:
            prices = frame[key]['pred_pct']
            changes[key] = abs(prices[model + '/primary'] - prices[model + '/probe'])
        print(model, 'window changes by band', Counter(rows[key]['rho_band'] for key, diff in changes.items() if diff),
              'above floor', sum(diff > rows[key]['floor'] for key, diff in changes.items()),
              'max pp / cell', max((diff, key) for key, diff in changes.items()))
    for arm, result in published['arms'].items():
        prices = {key: frame[key]['pred_pct'][arm] for key in rows}
        stats = dict(all=score(rows, prices))
        for axis in AXES:
            stats[axis] = {name: score(group, prices) for name, group in partition(rows, axis).items()}
        close(stats, result, arm)
        print(arm, 'summaries', 1 + sum(len(stats[axis]) for axis in AXES), 'all', stats['all'])


def fit(model, rows, window, record):
    constants = model.load_constants(None) | record['constants']
    require(set(record['constants']) == set(TRIPLE) and record['at_bound'] == dict(kappa_camp='', rho0='', I0='upper') and
            0 < constants['kappa_camp'] < 5 and .05 < constants['rho0'] < 50 and 8192 * .999 <= constants['I0'] <= 8192,
            'parameter domain')
    require(record['n_rows'] == len(rows) and record['n_problems'] == 67, 'fit support')
    saved = keyed(record['rows'], 'cell_id')
    require({key for key, in saved} == rows.keys(), 'fit population')
    prices, excluded, residuals, slopes = {}, {}, [], []
    exposure = {name: [] for name in TRIPLE}
    shifts = defaultdict(list)
    for key, row in rows.items():
        arms = pair(model, launch(row['design'], row['probe'], window))
        log_price = contrast(model, arms, constants)
        require(abs(log_price - contrast(model, arms, constants, 'CHANNEL_CAMPING')) < 1e-12, key)
        prices[key] = 100 * math.expm1(log_price)
        result = saved[key,]
        require(result['meas_pct'] == row['observed'] and result['floor_pct'] == row['floor'] and
                result['fit_pct'] == round(prices[key], 4) and -100 < result['lopo_pct'] < math.inf, key)
        excluded[key] = result['lopo_pct']
        scale = math.hypot(row['floor'] / 100, .01)
        residuals.append((log_price - math.log1p(row['observed'] / 100)) / scale)
        slopes.append(derivative(model, arms, constants)[0] / scale)
        for name in TRIPLE:
            step = constants | {name: constants[name] * 1.001}
            if abs(contrast(model, arms, step) - log_price) > 1e-7:
                exposure[name].append(row['problem'])
            smaller = constants | {name: constants[name] * .99}
            effect = abs(100 * math.expm1(contrast(model, arms, smaller)) - prices[key])
            shifts[name].append(effect / row['floor'])
    for name, problems in exposure.items():
        close(record['identification'][name], dict(rows=len(problems), problems=len(set(problems)),
                                                 weakly_identified=len(set(problems)) < 3), name)
    residuals, matrix = np.array(residuals), np.array(slopes)
    cost = np.hypot(1, residuals) - 1
    close(float(cost.sum()), record['cost'], window)
    close(score(rows, prices), record['in_sample'], window)
    gradient = matrix.T @ (residuals / (1 + cost))
    print(window, 'objective', cost.sum(), 'log gradient', gradient, 'condition', np.linalg.cond(matrix))
    for name, values in shifts.items():
        print(name, 'inward 1% above floor / maximum fraction of floor', sum(val > 1 for val in values), max(values))
    return excluded


def lopo(rows, prices, record):
    groups = [('all', rows, record['lopo'])]
    for axis in AXES:
        blocks = partition(rows, axis)
        saved = record['lopo_' + axis]
        require(saved.keys() == blocks.keys(), axis)
        groups.extend((name, group, saved[name]) for name, group in blocks.items())
    for label, group, stated in groups:
        result = score(group, prices)
        tolerance = max(-math.log1p(-.000050001 / (100 + prices[key])) for key in group)
        for field in ('med_abs_log', 'median_signed_log_error'):
            close(result.pop(field), stated[field], (label, field), tolerance)
        rank = result.pop('spearman')
        if rank is not None and abs(rank - stated['spearman']) > 1e-10:
            print(label, 'rounded vs reported LOPO rho', rank, stated['spearman'])
        close(result, {field: stated[field] for field in result}, label)
        if label in record['gate']:
            gate = record['gate'][label]
            zero, price = stated['zero_med_abs_log'], stated['med_abs_log']
            require(abs(price - zero) > tolerance, (label, 'gate ambiguous after rounding'))
            close(gate, dict(identified=result['problems'] >= 6 and price < zero, n=len(group), problems=result['problems'],
                             lopo_med_abs_log=round(price, 6), zero_med_abs_log=round(zero, 6)), label)
        if label == 'all' or label in record['gate']:
            summary = metrics([(row['problem'], row['observed'], prices[key], row['floor']) for key, row in group.items()])
            print(label, 'LOPO row gap / rounding bound / problem gap / drop-one range',
                  *(round(value, 9) for value in (summary['log_gap'], tolerance, summary['problem_gap'],
                                                summary['drop_one_min_gap'], summary['drop_one_max_gap'])))


def supplement(model, rows, window, report, saved):
    close({field: report[field] for field in ('constants', 'at_bound', 'cost')}, saved['full_fit'], window)
    published = keyed(saved['rows'], 'cell_id')
    original = keyed(report['rows'], 'cell_id')
    require(list(published) == list(original) == [(key,) for key in rows], 'row order')
    arms = {key: pair(model, launch(row['design'], row['probe'], window)) for key, row in rows.items()}
    priors = model.load_constants(None)
    full = priors | report['constants']
    groups = partition(rows, 'problem')
    values = {}
    parameters = defaultdict(list)
    for fold in saved['folds']:
        problem = tuple(fold['left_out'][axis] for axis in 'MNK')
        held = groups.pop(problem)
        require(sorted(held) == fold['cells'] and fold['n_train_rows'] == len(rows)-len(held), problem)
        params = fold['constants']
        require(set(params) == set(TRIPLE) and 0 < params['kappa_camp'] < 5 and .05 < params['rho0'] < 50 and
                8192 * .999 <= params['I0'] <= 8192 and fold['at_bound'] == report['at_bound'], problem)
        for name, value in params.items():
            parameters[name].append(value)
        cost = []
        for key, row in rows.items():
            price = contrast(model, arms[key], priors | params)
            if key not in held:
                residual = (price - math.log1p(row['observed']/100)) / math.hypot(row['floor']/100, .01)
                cost.append(math.hypot(1, residual) - 1)
                continue
            fitted = contrast(model, arms[key], full)
            values[key] = 100 * math.expm1(price)
            predicted = dict(cell_id=key, problem=list(problem), band=row['rho_band'], meas_pct=row['observed'],
                             floor_pct=row['floor'], fit_log=fitted, fit_pct=100 * math.expm1(fitted),
                             lopo_log=price, lopo_pct=values[key])
            close(predicted, published[key,], key)
            require(all(round(predicted[field], 4) == original[key,][field] for field in ('fit_pct', 'lopo_pct')), key)
        close(math.fsum(cost), fold['cost'], problem)
    require(not groups and values.keys() == rows.keys() and saved['folds_at_I0_upper'] == 67, 'missing folds')
    close({key: [min(series), max(series)] for key, series in parameters.items()}, saved['fold_constant_range'], window)
    summary = score(rows, values)
    close(summary, report['lopo'], window)
    for axis in AXES:
        results = {name: score(group, values) for name, group in partition(rows, axis).items()}
        close(results, report['lopo_' + axis], axis)
    bands = {}
    rounded = {key: round(value, 4) for key, value in values.items()}
    for band, subset in partition(rows, 'rho_band').items():
        ordered = sorted(values[key] for key in subset)
        bands[band] = dict(n=len(subset), spearman_from_published_4dp=score(subset, rounded)['spearman'],
                           spearman_unrounded=score(subset, values)['spearman'],
                           min_gap_between_lopo_pct=min(right-left for left, right in zip(ordered, ordered[1:])))
    close(bands, saved['band_spearman'], window)
    groups = partition(rows, 'problem')
    losses, reference = [], []
    for group in groups.values():
        losses.append(mean(abs(math.log1p(values[key]/100) - math.log1p(row['observed']/100))
                           for key, row in group.items()))
        reference.append(mean(abs(math.log1p(row['observed']/100)) for row in group.values()))
    vote = dict(problems=len(groups), median_lopo_abs_log=median(losses), median_zero_abs_log=median(reference),
                difference_of_medians_lopo_minus_zero=median(losses)-median(reference),
                median_of_paired_gaps_lopo_minus_zero=median(loss-ref for loss, ref in zip(losses, reference, strict=True)),
                rows_view_gap_lopo_minus_zero=summary['med_abs_log']-summary['zero_med_abs_log'])
    close(vote, saved['per_problem'], window)
    print(window, 'verified folds', len(groups), 'unrounded rho', summary['spearman'], 'compute', bands['compute'], vote)


def audit(snapshot, check_folds=False):
    rows = support(snapshot)
    blind(snapshot, rows)
    fitted = json.loads(snapshot.text(FIT), object_pairs_hook=unique)
    require(tuple(fitted['fitted']) == TRIPLE and fitted['cells'] == binding(snapshot, RESULT) and
            fitted['probe'] == binding(snapshot, PROBES) and set(fitted['windows']) == {'primary', 'probe'}, 'fit manifest')
    evaluator = Snapshot(introduced(snapshot, FIT).rev + '^')
    require(digest(evaluator, 'tools/graph_core.py') == '61c1f1ba0f7abad7347a42c94328b5e57d371c35d326a90832730c0ceffcb8d9',
            'unreviewed model')
    if check_folds:
        require(digest(snapshot, 'graph/eval/graph-mag-lopo-supplement.json') ==
                '17c998f421fa597878f3c7938fff48bb6d9aa5af149803f8a4a8efc0fb37a561', 'supplement drift')
        extra = strict_json(snapshot, 'graph-mag-lopo-supplement')
        require(extra['supplements'] == binding(snapshot, FIT) and extra['windows'].keys() == fitted['windows'].keys(),
                'supplement binding')
    with load(evaluator) as model:
        for window, report in fitted['windows'].items():
            lopo(rows, fit(model, rows, window, report), report)
            if check_folds:
                supplement(model, rows, window, report, extra['windows'][window])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('revision')
    parser.add_argument('--supplement', action='store_true')
    options = parser.parse_args()
    audit(Snapshot(options.revision), options.supplement)
