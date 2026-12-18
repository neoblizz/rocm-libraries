#!/usr/bin/env python3
"""Usage: masked python3 -B -m eval12.long draw|forecast [--write]. Freeze the S-only LK draw first."""

import argparse
from collections import Counter

from eval11 import registry
from eval12 import forecast, plan
from eval12.history import path
from graph_origami.evidence import parse, require, sha, verified
from perfwave9.panel import compact, save


def select(rows, bills):
    require(len(rows) == len(bills) and {row['id'] for row in rows} == bills.keys(), 'wrong parent set')
    counts = Counter('long' if bill['long_ga3'] else 'short' for bill in bills.values())
    quota = min(counts['long'], counts['short'])
    taken = Counter()
    selected = []
    for row in rows:
        name = 'long' if bills[row['id']]['long_ga3'] else 'short'
        if taken[name] < quota:
            selected.append(dict(row, stratum=name, noise_cell='LK/' + name))
            taken[name] += 1
    require(len(selected) == quota * 2, 'unbalanced draw')
    return selected, counts


def draw(parent, config, screen):
    require(parent['cohort'] == 'LK' and parent['contract'] == plan.CONTRACTS['LK'] and len(parent['rows']) == 2000
            and screen['s_only'] is True and screen['panel'] == 'LK' and screen['jobs_sha256'] == sha(compact(config))
            and screen['plan_sha256'] == config['plan_sha256'] == sha(compact(parent)) and
            screen['gate_sha256'] == sha(verified(path('LK', 'gate.json'), 'HEAD')) and
            screen['packets_sha256'] == config['packets_sha256'], 'changed parent or incomplete gate')
    for row in parent['rows']:
        case = row['id']
        require((row['ga'], row['natural'], row['parts']) == (3, 1, 2), 'not X1 GA3 addition')
        forecast.check_price(row, screen['rows'][case], config['jobs'][case], True)
    chosen, counts = select(parent['rows'], screen['rows'])
    ids = [row['id'] for row in chosen]
    return dict(schema='eval12/lk-draw/1', parent_sha256=sha(compact(parent)), s_only_sha256=sha(compact(screen)),
                gate_sha256=screen['gate_sha256'], counts=counts, timed=Counter(row['stratum'] for row in chosen),
                threshold_cycles=262144, order='first min(long, short) per stratum in parent order',
                ordered_ids=sha(compact(ids)), cases=ids, strata={row['id']: row['stratum'] for row in chosen},
                replicate=registry.replicas(chosen, 'LK'), excluded_parents=len(parent['rows']) - len(chosen))


def selected_frame(parent, choice=None):
    if parent['cohort'] != 'LK':
        return parent
    choice = choice or parse(path('LK', 'draw.json').read_bytes())
    strata = choice['strata']
    rows = [dict(row, stratum=strata[row['id']], noise_cell='LK/' + strata[row['id']])
            for row in parent['rows'] if row['id'] in strata]
    require([row['id'] for row in rows] == choice['cases'] and len(rows) == len(strata) and
            choice['parent_sha256'] == sha(compact(parent)) and choice['replicate'] == registry.replicas(rows, 'LK'),
            'changed draw or replicate roster')
    return dict(parent, rows=rows, replicate=choice['replicate'])


def inputs(screen):
    frame = parse(verified(path('LK', 'plan.json'), 'HEAD'))
    config = forecast.admitted('LK', screen['witnesses'])
    frozen = draw(frame, config, screen)
    require(compact(frozen) == verified(path('LK', 'draw.json'), 'HEAD') and len(frozen['replicate']) >= 2,
            'not the committed paired strata')
    return selected_frame(frame, frozen), config


def price(screen, witness):
    frame, config = inputs(screen)
    builder = forecast.provenance(screen['witnesses']['builder'])
    require(builder == screen['builder'] and verified(path('LK', 'draw.json'), witness['revision']) ==
            verified(path('LK', 'draw.json'), 'HEAD'), 'different screen or unpublished selection')
    kernels = parse(verified(path('LK', 'kernels.json'), 'HEAD'))
    reduced = compact({row['uid']: kernels[row['uid']] for row in frame['rows']})
    packets = forecast.packets_for(verified(path('LK', 'packets.tsv'), 'HEAD'), {row['id'] for row in frame['rows']})
    child = dict(frame, packets_sha256=sha(packets), kernels_sha256=sha(reduced))
    with forecast.archive(forecast.P1, forecast.ARCHIVE) as (root, env):
        rows, call = forecast.run_p1(root, env, (compact(child), reduced, packets), False)
    require(rows.keys() == {row['id'] for row in frame['rows']}, 'different priced subset')
    for row in frame['rows']:
        case = row['id']
        forecast.check_price(row, rows[case], config['jobs'][case], False)
        require(screen['rows'][case]['s_f0_cycles'] == rows[case]['cycles']['S']['F0'] and
                rows[case]['long_ga3'] is (row['stratum'] == 'long'), 'different S bill or cut')
    return dict(screen, witnesses=dict(screen['witnesses'], draw=witness), s_only=False, rows=rows,
                calls=dict(x1=call), draw_sha256=sha(verified(path('LK', 'draw.json'), 'HEAD')),
                s_only_sha256=sha(compact(screen)))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('step', choices=['draw', 'forecast'])
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    if args.step == 'draw':
        document = parse(path('LK', 's-only.json').read_bytes())
        choice = draw(parse(verified(path('LK', 'plan.json'), 'HEAD')),
                      forecast.admitted('LK', document['witnesses']), document)
        save(path('LK', 'draw.json'), compact(choice), args.write)
        print('LK draw', sha(compact(choice)), choice['counts'], choice['timed'], len(choice['replicate']), 'repeats')
    else:
        prices = path('LK', 'prices.json')
        published = (forecast.publication(path('LK', 'draw.json')) if args.write else
                     parse(prices.read_bytes())['witnesses']['draw'])
        result = price(parse(verified(path('LK', 's-only.json'), 'HEAD')), published)
        save(prices, compact(result), args.write)
        print('LK forecast', sha(compact(result)), len(result['rows']))
