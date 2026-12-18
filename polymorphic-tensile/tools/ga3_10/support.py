#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools python3 -B -m ga3_10.support [--write] (frozen forecasts only)."""

import argparse
from collections import Counter

from ga3_10 import forecast, roster
from ga3_10.frame import OUT
from graph_origami.evidence import encode, parse, publish, require, sha, unique, verified


FREEZE = 'c7a432d1b9e7c1120aebcb9a1be180858bd02698'
PLANS = {'E': 'graph/perfwave9/e-plan.json', 'F': 'graph/eval10/f-plan.json'}
CELLS = {'E': ('GA3/g1', 'GA3/g2', 'GA3/g4', 'GA3/g8'), 'F': ('batch/g1', 'batch/g>1', 'large/g1', 'large/g>1')}
SUPPORT = OUT / 'support.json'


def category(row):
    if row['ga'] == 3:
        return 'GA3/g' + str(row['natural'])
    return row['stratum'] + ('/g1' if row['natural'] == 1 else '/g>1')


def frozen(group):
    raw = verified(forecast.PATHS[group], FREEZE)
    held = parse(raw)
    components = verified(forecast.COMPONENTS[group], FREEZE)
    record = parse(verified(forecast.RECORD, FREEZE))['panels'][group]
    plan = roster.blob(PLANS[group], held['plan'])
    require(sha(raw) == record['forecast_sha256'] and sha(plan) == held['plan_sha256'] == record['plan_sha256']
            and sha(components) == held['components_sha256'] == record['components_sha256']
            and held['methods'] == forecast.methods(group) and held['primary'] == forecast.primary(group)
            and held['key_secondary'] == forecast.primary(group, True), 'not the joint freeze')
    bills = unique((item['case'], item['arms']) for item in map(parse, components.splitlines()))
    frame = parse(plan)
    rows = frame['rows']
    require(len({row['body'] for row in rows}) == len({row['uid'] for row in rows}) == len(rows) == roster.COUNTS[group][0]
            and set(bills) == held['rows'].keys() == {row['id'] for row in rows}, 'incomplete or duplicate body')
    return frame, held, bills


def activation(row, recipe, price, arms):
    require(all(row[key] == price[key] for key in ('uid', 'body', 'tiles', 'ga', 'natural', 'parts')), 'wrong job')
    occupancy = recipe['size']['CUOccupancy']
    add = row['natural'] == 1
    split, unsplit = ('T', 'S') if add else ('S', 'T')
    active, base = arms[split]['refill'], arms[unsplit]['refill']
    groups = row['tiles'] * max(row['natural'], row['parts'])
    require(active['groups'] == groups and active['occupancy'] == base['occupancy'] == occupancy
            and base['groups'] == row['tiles'] and base['extra'] == 0, 'not the registered grid')
    if not add:
        require(recipe['size']['globalSplitU'] == -1 and groups <= 304 and active['extra'] == 0,
                'automatic split exceeds first resident cohort')
    delta = price['delta_pct']['gsu_strict']['edit']
    require((active['extra'] > 0) == (delta[5] != delta[6]) and (not active['extra'] or delta[6] > delta[5]),
            'unexpected activation or direction')
    return active


def screen(group):
    frame, held, bills = frozen(group)
    cells = {name: [] for name in CELLS[group]}
    for row in frame['rows']:
        case = row['id']
        item = held['rows'][case]
        term = activation(row, frame['kernels'][row['uid']]['recipe'], item, bills[case])
        cells[category(row)].append((term, item['delta_pct']['gsu_strict']['edit']))
    stats = {}
    for cell, pairs in cells.items():
        gains = {name: sum(values[index] < 0 for _, values in pairs) for index, name in enumerate(held['methods'])}
        stats[cell] = dict(n=len(pairs), max_split_grid=max((term['groups'] for term, _ in pairs), default=None),
                           extra_cohorts=Counter(str(term['extra']) for term, _ in pairs),
                           affected=sum(term['extra'] > 0 for term, _ in pairs), predicted_gains=gains,
                           s94_enough_calls=[name for name, count in gains.items() if count >= 20])
    return stats


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    document = dict(freeze=FREEZE, status='support only; no timings or labels', panels={key: screen(key) for key in CELLS})
    publish(SUPPORT, encode(document), parser.parse_args().write)
