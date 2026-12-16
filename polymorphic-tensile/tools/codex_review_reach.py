#!/usr/bin/env python3
"""Usage: codex_review_reach.py 99d7b4a2e30 — exposure-domain impossibility certificates; no fitting."""

import argparse
from collections import Counter, defaultdict
from math import expm1, inf, isfinite, log1p
from statistics import median

from codex_review_folds import TERMS, contrast, indexed, role
from codex_review_graphrows import PREFIX, Snapshot, audit, delta, match
from codex_review_queue import require


def log_band(observation, tolerance):
    require(isfinite(observation) and observation > -100 and isfinite(tolerance) and tolerance >= 0, observation)
    low = log1p((observation - tolerance) / 100) if observation - tolerance > -100 else -inf
    return low, log1p((observation + tolerance) / 100)


def interval(line, observation, tolerance=1):
    slope, offset = line
    low, high = log_band(observation, tolerance)
    if not slope:
        return (0., 1.) if low - 1e-12 <= offset <= high + 1e-12 else (inf, -inf)
    left, right = sorted(((low - offset) / slope, (high - offset) / slope))
    return max(0., left), min(1., right)


def possible(*bounds):
    return max(left for left, _ in bounds) <= min(right for _, right in bounds) + 1e-10


def lower_error(line, observed):
    low, high = sorted((line[1], sum(line)))
    target = log1p(observed / 100)
    return max(0., low - target, target - high)


def report(label, items):
    errors = [lower_error(line, value) for line, value, _ in items]
    fixed = sum(not line[0] for line, _, _ in items)
    one = sum(possible(interval(line, value)) for line, value, _ in items)
    floors = [possible(interval(line, value, float(noise))) for line, value, noise in items if noise]
    print(label, len(items), 'fixed', fixed, 'max possible at 1 pp', one, 'at source', sum(floors), '/', len(floors),
          'log-error floor', round(median(errors), 6))


def assess(snapshot):
    observed = audit(snapshot)
    data = indexed(snapshot, 'measurements', 'study cell edit')
    published = indexed(snapshot, 'predictions', 'key')
    lines, groups = {}, defaultdict(list)
    for key, row in data.items():
        if row['scope'] not in ('control', 'test'):
            continue
        terms = contrast(row)
        slope, offset = lines[key] = terms[0], sum(terms[1:])
        if row['scope'] == 'test':
            forecast = published[key]
            match(forecast, **dict(zip(TERMS, terms, strict=True)), observed_pct=observed[key],
                  no_fit_pct=100 * expm1(offset + slope * .5))
            groups[row['case']].append((lines[key], observed[key], row['noise_pct']))
    for label, items in sorted(groups.items()):
        report(label, items)
    menus = snapshot.csv(PREFIX + 'decisions.csv')
    types = defaultdict(Counter)
    increments = defaultdict(list)
    for card in snapshot.csv(PREFIX + 'recovery-prices.csv').values():
        if card['axis'] != 'case' or card['fold'] == 'removal' or card['failed_null'] != 'False':
            continue
        menu = menus[int(card['decision_line'])]
        base = menu['study'] + '/' + menu['cell'] + '/'
        fallback = menu['baseline']
        ref = (0., 0.) if fallback == 'keep' else lines[base + fallback]
        for group, target in [('offer', card['choice']), ('opportunity', card['best'])]:
            if group == 'offer' and card['offers'] != 'True':
                continue
            if group == 'opportunity' and card['active_opportunities'] != 'True':
                continue
            name = base + target
            if role(data[name]) in {'mapping identity', 'previously safe flip', 'clamp bypass', 'repeated clamp'}:
                require(group == 'offer', name)
                continue
            require(';' not in target and target in menu['ranked'].split('>') and target != fallback, name)
            direct = lines[name]
            difference = tuple(left - right for left, right in zip(direct, ref, strict=True))
            outcome = observed[name]
            if fallback == 'keep':
                relative = outcome
            elif data[name]['vs_clamp_pct']:
                relative = float(data[name]['vs_clamp_pct'])
            else:
                relative = delta(100 + outcome, 100 + observed[base + fallback])
            if group == 'offer':
                match(card, observed_pct=outcome, observed_increment_pct=relative)
            arm, increment = interval(direct, outcome), interval(difference, relative)
            increments[group].append((difference, relative, ''))
            for cohort in (group, group + '/' + card['fold']):
                types[cohort].update(count=1, arm=possible(arm), increment=possible(increment),
                                     both=possible(arm, increment), fixed_increment=not difference[0])
            if card['active_hits'] == 'True':
                require(possible(arm, increment), name)
    for cohort, counts in sorted(types.items()):
        print(cohort, dict(counts))
    for group, items in increments.items():
        report(group + '/increment', items)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('rev')
    assess(Snapshot(parser.parse_args().rev))
