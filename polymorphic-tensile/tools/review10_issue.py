#!/usr/bin/env python3
"""Usage: python3 -B tools/review10_issue.py [4661396bca6] (S18 freeze or complete replay)."""

import json
import sys
from math import ceil, isclose, log
from statistics import median

from review9_rdna import close, inspect
from review10_follow import BASE, blob, chunks, lines, require, sha
from review10_local_score import classify, compare, reconstruct
from review10_score import primary_interval
from review10_timed import ROOT
from review10_wgm import verify


PIN = '4e9f0ca677e'
PREFIX = BASE + 'single/'
RELEASE = '137ce6b8e71'


def forecast():
    windows = {entry['id']: entry for entry in lines(PIN, 'single/paths')}
    aliases, rows = inspect(PIN, ROOT.parents[1] / 'pt-build/gfx1201/release/Tensile/library/gfx1201', 10, True, windows)
    blocked = {index for group in json.loads(blob('117f0c31d76', 'graph/gfx1201-9/archive.json')).values()
               for index in group['indices']}
    close(aliases, blocked)
    items = {}
    values = []
    require(len(windows) == len(rows) == 96, 'single-start plan')
    for row, price in zip(rows, lines(PIN, 'single/predictions'), strict=True):
        key = row['id']
        branch = windows[key]
        require(row['uid'] == price['uid'] and row['uid'] not in blocked and row['starts'] == 1 and
                row['effective'] == 0 and key == price['id'] and sum(branch['vector'].values()) ==
                branch['valu_slots'] == 33 and price['window'] == branch['window'], key)
        for arm, slots in [('on', 33), ('wgm1', 0)]:
            endpoint = price['ends'][arm]
            issue = endpoint['issue']
            cycles = endpoint['cycles']
            waves = row['threads']//32
            cost = slots * ceil(waves/2) * issue['rounds']
            require(issue['simds'] == 2 and issue['waves'] == waves and issue['valu_cycles'] == 1 and
                    issue['slots'] == slots and issue['additive'] == cycles['issue']-cycles['stock'] and
                    cycles['issue'] == cycles['stock']+cost,
                    (key, arm))
        delta = price['contrasts']['wgm1/on']
        for model in ('issue', 'stock', 'traffic', 'serial_l2'):
            original, edited = (price['ends'][arm]['cycles'][model] for arm in ('on', 'wgm1'))
            require(isclose(delta['log_ratio'][model], log(edited/original), abs_tol=1e-12) and
                    delta['delta_cycles'][model] == edited-original, (model, key))
        values.append(delta['log_ratio']['issue'])
        items[key] = row, price
    repeats = sorted(items, key=lambda key: sha(('gfx1201-10/single/1217:repeat:' + items[key][0]['uid']).encode()))
    require(repeats == json.loads(blob(PIN, PREFIX + 'inventory.json'))['replicas'], 'repeat draw')
    print('issue min/median/max', min(values), median(values), max(values))
    return items, repeats


def review(revision=None):
    items, repeats = forecast()
    raw = blob(RELEASE, PREFIX + 'release.json')
    release = json.loads(raw)
    require(release['between_ids'] == repeats[:32] and release['forecasts'].startswith(PIN) and
            release['jobs'] == sha(blob(RELEASE, PREFIX+'jobs.jsonl')), 'seal')
    for path, digest in release['plan'].items():
        require(sha(blob(revision or RELEASE, path)) == digest, path)
    pilots = chunks(RELEASE, 'single/gates', PIN, PIN, '18:25:15', sha(blob(PIN, PREFIX+'probe.json')), ['issue_gate'])
    gates = {}
    for key, row in zip(items, pilots, strict=True):
        require(row['id'] == key, key)
        verify(row, *items[key], False)
        gates[key] = row['header']
    pair = 'wgm1/on'
    prices = {key: item[1] for key, item in items.items()}
    flat = median(price['contrasts'][pair]['log_ratio']['issue'] for price in prices.values())
    jobs = lines(RELEASE, 'single/jobs')
    for index, (key, job) in enumerate(zip([*items, *repeats], jobs, strict=True)):
        costs = prices[key]['contrasts'][pair]['log_ratio']
        costs['flat_issue'] = flat
        require(job['id'] == key and job['run'] == ('issue_primary' if index < 96 else 'issue_replica') and
                job['log_latency'] == costs and job['header'] == sha(gates[key].encode()), key)
    if not revision:
        return
    attempts = chunks(revision, 'single/timed', PIN, RELEASE, '18:27:55', sha(raw), ['issue_primary', 'issue_replica'])
    first, second = {}, {}
    for job, row in zip(jobs, attempts, strict=True):
        key = job['id']
        require(row['header'] == gates[key] and all(job[field] == row[field] for field in
                ('run', 'id', 'identity', 'packets', 'uid', 'index')), key)
        verify(row, *items[key], True)
        readings = first if job['run'] == 'issue_primary' else second
        readings[key] = reconstruct(prices[key], row['event_us'])[0][pair]
    report = json.loads(blob(revision, PREFIX+'scores.json'))
    between = median(abs(second[key][0]-first[key][0]) for key in repeats[:32])
    labels = {key: {pair: classify(value, second[key], between)} for key, value in first.items()}
    errors = compare(list(items), labels, prices, pair, between, report['single'], ('issue', 'flat_issue'))
    for key, reference in [('primary', 'zero'), ('vs_flat', 'flat_issue')]:
        point, low, high, passed = primary_interval(errors, 'issue', reference, 1217)
        test = report[key]
        require(test['difference_of_medians'] == point and test['paired_gap_ci95'] == [low, high] and
                test['closer'] == sum(errors['issue'] < errors[reference]) and
                test['worse'] == sum(errors['issue'] > errors[reference]) and
                (key != 'primary' or passed == test['passed']), key)
        print(key, point, low, high)
    print('issue', report['single']['methods']['issue']['gain'])


if __name__ == '__main__':
    review(*sys.argv[1:])
