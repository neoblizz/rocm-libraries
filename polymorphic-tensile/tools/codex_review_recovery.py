#!/usr/bin/env python3
"""Usage: codex_review_recovery.py b3813c84368 — verify all accepted and rejected menu prices."""

import argparse
from collections import Counter, defaultdict
import json
from math import log1p
from statistics import median

from codex_review_baselines import spearman
from codex_review_folds import contrast, decisions, folds, indexed, partitions, predict, role, shape
from codex_review_graphrows import PREFIX, Snapshot, audit, delta, exact, match
from codex_review_queue import require


def opportunities(data):
    frames = defaultdict(set)
    for row in data.values():
        if row['scope'] in ('test', 'control'):
            frames[row['study'], row['cell']].add(row['edit'])
    for (study, cell), arms in frames.items():
        if study == 'ws':
            cases = [('optional', ('keep', 'queue', 'steal')), ('increment', ('keep', 'steal_increment'))]
        elif study.startswith('p2-'):
            cases = [('optional', ('keep', 'sk3') + (('hybrid_static',) if 'hybrid_static' in arms else ()))]
        elif 'clamp' not in arms or len(arms) < 2:
            continue
        elif study.startswith('graph_delta_'):
            cases = [('column', ('clamp', 'map0')), ('row', ('clamp', 'map1'))]
        elif 'column' in arms:
            cases = [('column', ('clamp', 'column'))]
        elif study == 'r2':
            cases = [('policy', ('clamp', 'extent_rule'))]
        elif study.endswith('-cost'):
            cases = [('both', ('clamp', arm)) for arm in arms if '+' in arm]
        else:
            candidates = ('clamp', 'panel', 'strip', 'pitch', 'b4', 'b4c', 'b8', 'b16')
            cases = [('both', tuple(arm for arm in candidates if arm in arms))]
        for requirement, actions in cases:
            require(len(actions) >= 2 and set(actions) - {'keep'} <= arms, (study, cell, arms))
            family = data[f'{study}/{cell}/{actions[1]}']['case']
            for label in [family] + (['removal'] if actions[0] == 'clamp' and family != 'policy' else []):
                yield (label, study, cell, requirement, frozenset(actions)), actions


def links(snapshot):
    graph = json.loads(snapshot.text('graph/edits/codex-graph-recovery.json'))
    lookup = {entry['id']: entry['row_keys'] for entry in graph['edits']}
    result = {}
    for pattern in graph['patterns']:
        for name in lookup[pattern['compensation_edit_id']]:
            require(name not in result, name)
            result[name] = pattern['id']
    return result


def replay_card(row, arms, keys, patterns, data, observed, terms, scale, fixed=None):
    fallback = arms[0]
    projections = {arm: (predict(terms[key], scale) if fixed is None else fixed[key]) for arm, key in keys.items()}
    truth = {arm: observed[key] for arm, key in keys.items()}
    if fallback == 'keep':
        projections['keep'] = truth['keep'] = 0
    ranked = sorted(arms, key=projections.get)
    chosen = ranked[0]
    cheapest = projections[chosen]
    tie = cheapest == projections[ranked[1]]
    winners = sorted(arm for arm in arms if truth[arm] == min(truth.values()))
    projected = delta(100 + cheapest, 100 + projections[fallback])
    measured = delta(100 + truth[chosen], 100 + truth[fallback])
    if chosen == fallback:
        source = 'identity'
    elif fallback == 'keep':
        source = 'direct'
    elif data[keys[chosen]]['vs_clamp_pct']:
        measured = float(data[keys[chosen]]['vs_clamp_pct'])
        source = 'paired'
    else:
        source = 'normalized'
    ids = {arm: patterns[keys[arm]] if arm != fallback else '' for arm in arms}
    invalid = any('null CI fails' in data[key]['detail'] for key in keys.values())
    active = role(data[keys[arms[1]]]) not in {'mapping identity', 'previously safe flip', 'clamp bypass', 'repeated clamp'}
    possible = not invalid and truth[fallback] - min(truth.values()) > 1
    right = possible and winners == [chosen] and not tie
    arm_hit = right and abs(cheapest - truth[chosen]) <= 1
    both = arm_hit and abs(projected - measured) <= 1
    events = dict(failed_null=invalid, offers=not invalid and chosen != fallback,
                  harms=not invalid and truth[chosen] - truth[fallback] > 1,
                  opportunities=possible, unique_best=right, priced_arm=arm_hit, priced_both=both,
                  active_opportunities=active and possible, active_hits=active and both)
    exact(row, choice=chosen, tie=tie, pattern=ids[chosen], best=';'.join(winners), increment=source,
          best_pattern=';'.join(ids[arm] for arm in winners if ids[arm]), **events)
    match(row, predicted_pct=cheapest, observed_pct=truth[chosen], predicted_increment_pct=projected,
          observed_increment_pct=measured)
    return events, active, measured, projected


def check(snapshot):
    observed = audit(snapshot)
    data = indexed(snapshot, 'measurements', 'study cell edit')
    terms = {key: contrast(row) for key, row in data.items() if row['scope'] in ('test', 'control', 'intent')
             or (row['scope'] in ('history', 'repeat') and row['alternative_mt'])}
    replay = {}
    scales = folds(snapshot, data, observed, terms, replay)
    decisions(snapshot, data, observed, terms, scales)
    patterns = links(snapshot)
    prices = indexed(snapshot, 'recovery-prices', 'axis fold decision_line')
    summaries = indexed(snapshot, 'recovery-folds', 'axis fold')
    require(set(summaries) == {'/'.join(pair) for pair in replay}, 'fold coverage')
    totals = {key: Counter() for key in replay}
    pool, diagnostics, increments = defaultdict(Counter), defaultdict(Counter), defaultdict(list)
    expected = dict(opportunities(data))
    for line, menu in snapshot.csv(PREFIX + 'decisions.csv').items():
        family, study, cell, requirement = [menu[key] for key in ('fold', 'study', 'cell', 'requirement')]
        actions = expected.pop((family, study, cell, requirement, frozenset(menu['ranked'].split('>'))))
        exact(menu, baseline=actions[0])
        keys = {arm: f'{study}/{cell}/{arm}' for arm in actions if arm != 'keep'}
        strata = [dict(partitions(data[key]), case=family) for key in keys.values()]
        require(all(item == strata[0] for item in strata), line)
        held = {'case': family} if family == 'removal' else strata[0]
        for axis, label in held.items():
            scale, train = replay[axis, label]
            names = set(keys.values())
            require(not {shape(data[key]) for key in names}.intersection(shape(data[key]) for key in train), line)
            require(not {data[key]['source'] for key in names}.intersection(data[key]['source'] for key in train), line)
            row = prices.pop(f'{axis}/{label}/{line}')
            events, active, measured, projected = replay_card(row, actions, keys, patterns, data, observed, terms, scale)
            totals[axis, label].update(menus=1, **events)
            if family == 'removal':
                continue
            pool[axis].update(menus=1, **events)
            if active and events['offers']:
                increments[axis].append((measured, projected))
                diagnostics[axis].update(offers=1, positive=measured > 1, negative=measured < -1,
                                         multi=len(actions) > 2, multi_hit=len(actions) > 2 and events['active_hits'],
                                         priced=abs(measured - projected) <= 1,
                                         zero=abs(measured) <= 1)
            if events['active_hits']:
                print('active', axis, label, study, cell, row['choice'], row['increment'])
    require(not expected and not prices, 'unconsumed menus or forecasts')
    for pair, counts in totals.items():
        row = summaries['/'.join(pair)]
        exact(row, **{key: int(counts[key]) for key in pool[pair[0]]})
    print('folds', len(totals), 'cards', sum(count['menus'] for count in totals.values()))
    for axis, counts in pool.items():
        print(axis, dict(counts))
        errors = [abs(log1p(obs / 100) - log1p(pred / 100)) for obs, pred in increments[axis]]
        zero = [abs(log1p(obs / 100)) for obs, _ in increments[axis]]
        print(' active proposals', dict(diagnostics[axis]), 'rho', round(spearman(increments[axis]), 6),
              'med-log vs zero', round(median(errors), 6), round(median(zero), 6))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('rev')
    check(Snapshot(parser.parse_args().rev))
