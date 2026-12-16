#!/usr/bin/env python3
"""Usage: codex_review_overlap_scores.py 75f9ffcb964. Verify every frozen score and decision from the sources."""

import argparse
from collections import Counter, defaultdict
from math import log1p
from statistics import median

from codex_review_baselines import spearman
from codex_review_folds import contrast, indexed, metrics, partitions, predict, role, shape
from codex_review_graphrows import PREFIX, Snapshot, audit, exact, match
from codex_review_overlap import FREEZE, METHODS, audit as verify_prices, digest
from codex_review_phase3 import keyed
from codex_review_queue import require
from codex_review_recovery import links, opportunities, replay_card


def statistics(frame, data, observed, predicted):
    results = metrics(frame, data, observed, predicted)
    buckets = defaultdict(list)
    counts = Counter()
    for key, price in zip(frame, predicted, strict=True):
        truth = log1p(observed[key] / 100)
        estimate = log1p(price / 100)
        gap = abs(estimate - truth)
        counts['equal' if gap == abs(truth) else 'better' if gap < abs(truth) else 'worse'] += 1
        buckets[shape(data[key])].append((truth, estimate, gap, abs(truth)))
    equal_weight = [tuple(map(median, zip(*values, strict=True))) for values in buckets.values()]
    actual, forecast, errors, base = zip(*equal_weight, strict=True)
    rho = (spearman(list(zip(actual, forecast, strict=True)))
           if len(set(actual)) > 1 and len(set(forecast)) > 1 else None)
    results.update({name: counts[name] for name in ('better', 'equal', 'worse')})
    results.update(problem_rho=rho, problem_log=median(errors), problem_zero=median(base))
    return results


def scores(snapshot, data, observed, fixed, series='overlap'):
    table = keyed(snapshot.csv(PREFIX + series + '-scores.csv').values(), 'axis', 'fold', 'model')
    values = indexed(snapshot, 'predictions', 'key')
    scales = keyed(snapshot.csv(PREFIX + 'folds.csv').values(), 'axis', 'fold', 'model')
    frames, traces = defaultdict(list), {}
    for key, row in data.items():
        if row['scope'] != 'test':
            continue
        traces[key] = contrast(row)
        frames['pool', 'all'].append(key)
        if row['case'] != 'policy':
            frames['pool', 'without-policy'].append(key)
        if 'null CI fails' not in row['detail']:
            frames['pool', 'null-clean'].append(key)
        for pair in partitions(row).items():
            frames[pair].append(key)
    require(len(table) == 172 and len(frames) == 43 and len(traces) == 720, 'score roster')
    signs = Counter()
    for (axis, label), frame in sorted(frames.items()):
        if axis in ('case', 'pool'):
            old = [float(values[key]['predicted_pct']) for key in frame]
        else:
            exposure = float(scales[axis, label, 'purged']['exposure'])
            old = [predict(traces[key], exposure) for key in frame]
        methods = dict(purged=old, prior=[predict(traces[key], .5) for key in frame],
                       zero=[0.] * len(frame), overlap=[fixed[key] for key in frame])
        for method in METHODS:
            saved = table.pop((axis, label, series if method == 'overlap' else method))
            result = statistics(frame, data, observed, methods[method])
            require(saved.keys() == result.keys() | {'axis', 'fold', 'model'}, 'score fields')
            for field, value in result.items():
                try:
                    match(saved, **{field: value})
                except ValueError as error:
                    raise ValueError((axis, label, method, field, saved[field], value)) from error
            if method == 'overlap' and (axis == 'pool' or (axis, label) == ('token', 'large')):
                print(axis, label, *(saved[key] for key in ('n', 'rho', 'med_abs_log', 'zero_med_abs_log',
                                                           'better', 'equal', 'worse', 'problem_log', 'problem_zero')))
            if method == 'overlap' and axis not in ('case', 'pool'):
                gap = float(saved['med_abs_log']) - float(saved['zero_med_abs_log'])
                signs['better' if gap < 0 else 'worse' if gap > 0 else 'equal'] += 1
    require(not table, 'unconsumed scores')
    print('verified 43 partitions including 34 strata x 4 models; strata vs zero', dict(signs))


def context_of(row, arms):
    if row['case'] == 'stream':
        if 'steal_increment' in arms:
            return 'steal vs queue'
        if 'queue' in arms:
            return 'queue vs DP'
        return 'unsplit DP' if row['gsu'] == '1' else 'auto/explicit GSU'
    if row['case'] == 'remap':
        return 'pack per call' if any('+' in action for action in arms) else 'prepacked'
    if row['case'] == 'split':
        return 'explicit split'
    return role(row)


def menus(snapshot, data, observed, fixed, series='overlap', limits=None):
    patterns = links(snapshot)
    expected = dict(opportunities(data))
    cards = indexed(snapshot, series + '-decisions', 'decision_line')
    totals = Counter()
    profiles = defaultdict(Counter)
    active_chosen = []
    for line, menu in snapshot.csv(PREFIX + 'decisions.csv').items():
        family, study, cell, requirement = [menu[name] for name in ('fold', 'study', 'cell', 'requirement')]
        names = menu['ranked'].split('>')
        actions = expected.pop((family, study, cell, requirement, frozenset(names)))
        require(len(actions) == len(names) and actions[0] == menu['baseline'], line)
        if family == 'removal':
            continue
        keys = {arm: f'{study}/{cell}/{arm}' for arm in actions if arm != 'keep'}
        require(len({(shape(data[key]), data[key]['pin']) for key in keys.values()}) == 1, line)
        details = cards.pop(str(line))
        context = context_of(data[keys[actions[1]]], actions)
        exact(details, case=family, context=context)
        exact(menu, context=context)
        events, active, measured, projected = replay_card(details, actions, keys, patterns, data, observed,
                                                         None, None, fixed=fixed)
        exact(menu, null_failed=events['failed_null'])
        if limits is not None:
            ranges = {arm: limits[key] for arm, key in keys.items()}
            if 'keep' in actions:
                ranges['keep'] = (0., 0.)
            _, high = ranges.pop(details['choice'])
            worst = min(low for low, _ in ranges.values()) - high
            dominates = not events['failed_null'] and worst > 0
            match(details, worst_gap_pp=worst)
            exact(details, dominates=dominates)
            if dominates and events['offers']:
                totals['dominant offers'] += 1
                totals['dominant harms'] += events['harms']
                totals['dominant RDNA harms'] += events['harms'] and family != 'stream'
                totals['dominant active hits'] += events['active_hits']
        totals.update(menus=1, ties=details['tie'] == 'True', **events)
        profiles['active' if active else 'control'].update(menus=1, **events)
        if active and events['offers']:
            active_chosen.append((measured, projected))
        if events['active_hits']:
            row = data[keys[details['choice']]]
            print('active hit', line, study, cell, details['choice'], row['pin'], details['increment'],
                  round(projected, 5), round(measured, 5), 'source', row['source'])
    require(not cards and not expected and totals['menus'] == 344, 'decision roster')
    for label, results in [('all', totals), *sorted(profiles.items())]:
        print(label, dict(results))
    prices = [abs(log1p(actual / 100) - log1p(estimate / 100)) for actual, estimate in active_chosen]
    zero = [abs(log1p(actual / 100)) for actual, _ in active_chosen]
    print('active offer increments', len(prices), 'rho', round(spearman(active_chosen), 6), 'log vs zero',
          round(median(prices), 6), round(median(zero), 6))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('revision', nargs='?', default='75f9ffcb964')
    args = parser.parse_args()
    snapshot = Snapshot(args.revision)
    for name in ('predictions', 'folds', 'decisions'):
        path = PREFIX + name + '.csv'
        require(digest(Snapshot(FREEZE), path) == digest(snapshot, path), path)
    data, _, _, _ = verify_prices(snapshot)
    paired = {}
    observed = audit(snapshot, paired)
    require(observed.keys() == data.keys() == paired.keys(), 'raw roster')
    fixed = {key: float(row['predicted_pct']) for key, row in indexed(snapshot, 'overlap-plan', 'key').items()}
    scores(snapshot, data, observed, fixed)
    menus(snapshot, data, observed, fixed)


if __name__ == '__main__':
    main()
