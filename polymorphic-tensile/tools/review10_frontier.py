#!/usr/bin/env python3
"""Usage: python3 -B tools/review10_frontier.py (exposed P20 replay and unpriced GA2 support)."""

from collections import Counter
import json
from math import ceil, isclose
from statistics import median

from review9_clock import blob, require, sha
from review10_panel import load
from review10_score import metrics, resolutions


PIN = '1d85937ff19'
REFILL_US = 3.7157803271771606


def supported(panel='F'):
    pin = {'F': '71433c1df17', 'L': '509a341a3b5', 'L2': '71679bda6fb'}[panel]
    rows, _ = load(pin, panel)
    rates = blob('117f0c31d76', 'graph/busyrate9/post-rates.json')
    require(sha(rates) == '16aa5657d418b54a0e336bd13363e6ad5678142e5b00aa2e4a8501e578bd610d', 'R17 rates')
    slots = json.loads(rates)['slots']
    status = {}
    for line in blob(pin, f'graph/eval10/{panel.lower()}-packets.tsv').decode().splitlines():
        case, _, _, split, helper, _, groups, width, symbol, _ = line.split()
        if helper == '0':
            continue
        cell = rows[case]['cell']
        elements = cell['M'] * cell['N'] * cell['batch']
        level = slots[rows[case]['out']][split]
        lengths = [item['elements'] for item in level['levels']]
        matches = sha(symbol.encode()) == level['symbol'] and int(groups) == ceil(elements/1024) and width == '256'
        status[case] = (matches, min(lengths) <= elements <= max(lengths), cell['batch'] == 1)
    require(status.keys() == {case for case, row in rows.items() if row['ga'] == 2}, 'GA2 coverage')
    print('R17 identity/length/single', Counter(status.values()))
    return {case for case in rows if case not in status or all(status[case])}


def extra(tiles, occupancy, parts):
    require(occupancy > 0 and tiles > 0 and parts in (1, 2, 4, 8), 'refill inputs')
    return (tiles * parts - 1) // (304 * occupancy) - (tiles - 1) // (304 * occupancy)


def table(pin, name):
    rows = list(map(json.loads, blob(pin, f'graph/ga3-10/{name}.jsonl').splitlines()))
    result = {item['case']: item for item in rows}
    require(len(result) == len(rows), name)
    return result


def replay():
    record = json.loads(blob(PIN, 'graph/edits/codex-ga3-10-frontier.json'))
    for field, path in [('forecast', 'frontier.jsonl'), ('profile', 'refill.json'), ('exposed', 'attribution-prices.jsonl')]:
        require(record['evidence'][field] == sha(blob(PIN, 'graph/ga3-10/' + path)), field)
    require(record['profile'] == json.loads(blob(PIN, 'graph/ga3-10/refill.json')) and
            record['profile']['refill_us'] == REFILL_US, 'stage coefficient')
    first, repeats = (table('2bb7b2968c4', name) for name in ('stages', 'repeats'))
    before, after = table('3dbf6bfcbbd', 'attribution-prices'), table(PIN, 'frontier')
    jobs = json.loads(blob('3dbf6bfcbbd', 'graph/ga3-10/attribution-jobs.json'))['jobs']
    occupancy = {uid: kernel['recipe']['size']['CUOccupancy'] for panel in ('plan', 'c-plan')
                 for uid, kernel in json.loads(blob('117f0c31d76', f'graph/perfwave9/{panel}.json'))['kernels'].items()}
    require(after.keys() == before.keys() == first.keys() == jobs.keys() and len(first) == 528, 'P20 coverage')
    for parts in '1248':
        forecasts, changed = {}, set()
        for case, job in jobs.items():
            item = after[case]
            require(item['body'] == first[case]['body'] and item['uid'] == job['uid'] and
                    item['natural'] == job['natural'], case)
            old = before[case]['arms']
            added = extra(job['tiles'], occupancy[job['uid']], int(parts))
            total = old[parts]['cycles']['F2'] + added * REFILL_US * 2100
            delta = 100 * (total / old['1']['cycles']['F2'] - 1)
            require(item['arms'][parts] == dict(extra=added, cycles=total, delta_pct=delta), case)
            forecasts[case] = {**old[parts]['delta_pct'], 'F2+GA3': delta}
            if added:
                changed.add(case)
        if parts == '1':
            require(not changed, 'unsplit charged')
            continue
        results = resolutions(*({case: row['pairs'][parts] for case, row in data.items()} for data in (first, repeats)))
        for name, single in [('all', None), ('natural_one', True), ('natural_split', False)]:
            keys = [case for case in jobs if single is None or (jobs[case]['natural'] == 1) == single]
            report = record['measured_delta'][parts][name]
            require(report['bodies'] == len(keys) and report['changed'] == len(changed.intersection(keys)) and
                    report['median_pct'] == median(results[key]['observed'] for key in keys) and not report['enable'], name)
            for method in ('F0', 'F1', 'F2', 'F2+GA3'):
                _, stats = metrics(keys, results, forecasts, method, False)
                values = report['methods'][method]
                calls = stats['above']
                require(report['resolved'] == stats['resolved'] and isclose(stats['median_abs_log'], values['median_abs_log'])
                        and values['sign_hits'] == stats['signs'] and values['gain_calls'] == stats['gains']
                        and values['gain_hits'] == stats['hits'] and values['precision'] == stats['precision']
                        and values['over_two'] == calls and values['over_hits'] == stats['above_hits']
                        and values['over_precision'] == (stats['above_hits']/calls if calls else None), (name, method))
            print(parts, name, 'changed', report['changed'], 'gain hits/calls', stats['hits'], stats['gains'])


if __name__ == '__main__':
    replay()
    require(len(supported()) == 82, 'R17 support')
