#!/usr/bin/env python3
"""Usage: codex_review_cross.py 8ac4c8e47ea f3cd486b7e1 (fixed 334 and purged fold scores; CPU)."""

import argparse
from collections import Counter, defaultdict
from contextlib import redirect_stdout
import io
import json
from math import expm1, log1p
from statistics import correlation, median

from codex_review_common import cohort, locked
from codex_review_corefolds import EXCLUDED, load, ranks
from codex_review_corev3 import ARMS, FULL, audit as replay, partitions, split, strict_json
from codex_review_folds import contrast, indexed, metrics, predict, shape
from codex_review_graphrows import Snapshot, audit, exact, match
from codex_review_library import unique
from codex_review_phase3 import keyed
from codex_review_queue import require


def check_folds(core, peer, model, rows, held):
    reports = keyed(strict_json(core, 'folds'), 'fold')
    scores = indexed(peer, 'v3-folds', 'fold arm')
    bounds = json.loads(core.text('graph/constants-v2.json'), object_pairs_hook=unique)['constants']
    active, saturated = Counter(), Counter()
    for label, column, test in partitions(rows):
        fold = reports.pop((label,))
        pool = split(rows, label, test)[0]
        trained = [row for row in pool if row['usable'] and row['case'] not in EXCLUDED]
        for arm in ARMS:
            record = scores.pop(label + '/' + arm)
            detail = fold['arms'][arm]
            constants = detail['constants']
            near = []
            for name, value in constants.items():
                lower, upper = bounds[name]['bounds']
                require(lower <= value <= upper, (label, name))
                if min(value - lower, upper - value) < .00001 * (upper - lower):
                    near.append(name)
            if arm == 'structure' and label != FULL:
                active.update(constants.keys())
                saturated.update(near)
            changes = ''
            if label == 'LOCO:su_removal':
                off = model.load_constants(None) | constants | {'kappa_camp': 0.}
                neutral = [row['price'](off, arm) for row in test.values() if row['usable']]
                require(not any(neutral), 'not a pure camping prior')
                changes = sum(abs(held[arm][mid]) > 1e-10 for mid, row in test.items() if row['usable'])
            exact(record, parameters=len(constants), at_bound=';'.join(near), camping_prior_changes=changes,
                  problems=len({row['problem'] for row in trained}), fitted_rows=len(trained))
            match(record, band_pp=detail['band_pp'], zero_log=fold['zero']['med_abs_log'],
                  zero_within=fold['zero']['within_one_floor'], **detail['model'])
    require(not scores and not reports, 'unmatched fold')
    print('verified 56 arms; at bound / active', {name: (saturated[name], active[name]) for name in saturated})


def rank(frame):
    measured, predicted = zip(*frame, strict=True)
    if min(len(set(measured)), len(set(predicted))) < 2:
        return None
    return correlation(ranks(measured), ranks(predicted))


def balanced(keys, data, observed, estimates, profile):
    groups = defaultdict(list)
    for key in keys:
        groups[shape(data[key])].append((log1p(observed[key] / 100), log1p(estimates[key] / 100)))
    errors = [median(abs(actual - price) for actual, price in group) for group in groups.values()]
    center = [tuple(map(median, zip(*group, strict=True))) for group in groups.values()]
    reduced = [rank(center[:pos] + center[pos + 1:]) for pos in range(len(center))]
    defined = [value for value in reduced if value is not None]
    result = (rank(center), median(errors), min(defined, default=None), max(defined, default=None))
    if profile is not None:
        match(profile, rho=result[0], median_abs_log=result[1], omit_one_min=result[2], omit_one_max=result[3],
              omit_one_defined=len(defined), n=len(keys), problems=len(groups))
    return tuple(round(value, 5) if value is not None else None for value in result), len(defined)


def compare(core, peer, model):
    with redirect_stdout(io.StringIO()):
        rows, held = replay(core, model)
    check_folds(core, peer, model, rows, held)
    observed = audit(peer)
    data = indexed(peer, 'measurements', 'study cell edit')
    fixed = Snapshot('11692bb7c61')
    require(peer.text('graph/codex/paired-priors.csv') == fixed.text('graph/codex/paired-priors.csv'), 'lock changed')
    panel = locked(fixed, cohort(core, peer, data, observed), data, observed)
    prices = indexed(peer, 'v3-prices', 'key')
    prior = indexed(peer, 'predictions', 'key')
    scales = indexed(peer, 'folds', 'axis fold model')
    scores = indexed(peer, 'v3-common', 'case model')
    profiles = indexed(peer, 'v3-profiles', 'case model') if 'v3-profiles.csv' in peer.text('graph/codex/schema.md') else None
    forecasts = {'independent': {}, 'core': {}, 'zero': {}}
    cases = defaultdict(list)
    require(len(panel) == len({row['mid'] for row in panel.values()}), 'MID collision')
    for key, line in panel.items():
        mid = line['mid']
        local = data[key]
        case = local['case']
        require(rows[mid]['usable'] and local['scope'] == 'test', mid)
        record = prices.pop(key)
        exact(record, mid=mid, prior_mid=line['mid_a5dd3377f7b'], family=case, reference=local['reference'],
              evidence=local['source'])
        point = 100 * expm1(held['structure'][mid])
        independent = float(prior[key]['predicted_pct'])
        scale = float(scales['case/' + case + '/purged']['exposure'])
        require(abs(predict(contrast(local), scale) - independent) < 2e-5, ('peer terms', key))
        match(record, core_pct=point, observed_pct=observed[key], independent_pct=independent,
              floor_pct=float(local['noise_pct']))
        forecasts['core'][key] = point
        forecasts['independent'][key] = independent
        forecasts['zero'][key] = 0.
        cases[case].append(key)
    require(not prices, 'unmatched prices')
    for case, keys in sorted(cases.items()):
        for label, values in forecasts.items():
            card = scores.pop(case + '/' + label)
            actual = metrics(keys, data, observed, [values[key] for key in keys])
            match(card, **actual)
            profile = profiles.pop(case + '/' + label) if profiles is not None else None
            print(case, label, len(keys), actual['groups'], *balanced(keys, data, observed, values, profile))
    require(not scores and not profiles, 'unmatched scorecards')
    return panel, forecasts, data, observed


def coverage(core, peer):
    initial = Snapshot('8ac4c8e47ea')
    fields = set(initial.csv('graph/measurements.csv')[2])
    require(fields == set(core.csv('graph/measurements.csv')[2]), 'ledger columns')
    with redirect_stdout(io.StringIO()):
        with load(initial) as model:
            panel, prices, data, observed = compare(initial, peer, model)
        with load(core) as model:
            rows, held = replay(core, model)
    cards = indexed(peer, 'coverage-common', 'case model')
    roster = defaultdict(list)
    retired = []
    for key, source in panel.items():
        mid = source['mid']
        revised = rows[mid]
        allowed = {'exclude', 'coverage', 'cell_key', 'problem_key', 'dtypeB'}
        require(all(revised[field] == source[field] for field in fields - allowed), mid)
        if not revised['usable']:
            require(revised['exclude'].startswith('singleton arm') and revised['n'] == '4+1', mid)
            retired.append(mid)
            continue
        roster[data[key]['case']].append(key)
        prices['core'][key] = 100 * expm1(held['structure'][mid])
    require(retired == ['m23298ba0c4'] and sum(map(len, roster.values())) == 333, retired)
    print('retired', retired)
    for case, keys in sorted(roster.items()):
        for label, vector in prices.items():
            check = metrics(keys, data, observed, [vector[key] for key in keys])
            match(cards.pop(case + '/' + label), **check)
            print(case, label, len(keys), check['rho'], check['med_abs_log'], 'balanced',
                  *balanced(keys, data, observed, vector, None))
    require(not cards, 'unused coverage cards')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('core')
    parser.add_argument('peer')
    parser.add_argument('--coverage', action='store_true', help='verify the revised 333 and their scorecards')
    args = parser.parse_args()
    source = Snapshot(args.core)
    if args.coverage:
        coverage(source, Snapshot(args.peer))
    else:
        with load(source) as graph:
            compare(source, Snapshot(args.peer), graph)
