#!/usr/bin/env python3
"""Usage: tools/tcov11/disk.py tools/cover11/cpu.sh python3 -B -m tcov11.boundaries [--write --ledger]."""

import argparse
from collections import Counter, defaultdict

from eval10 import library
from graph_origami.evidence import parse, require, sha
from perfwave9.panel import compact, save
from tcov11 import census, closure, fresh, serial


TARGET = census.OUT / 'boundaries.json'


def diagnostic(kernel, shape, blocked):
    """Explain a refusal without changing the schedule or returning a dispatchable row."""
    size = kernel['recipe']['size']
    depth = serial.MI_K.get(kernel['recipe']['types']['mi'])
    if size['matrixInstruction'] != [16, 16, depth, 1]:
        return 'instruction'
    require(kernel['threads'] not in (128, 256), 'unexplained instruction guard')
    reason = serial.service_guard(kernel)
    if reason:
        return reason
    if shape[2] != 1:
        return 'outside_X1_batch'
    reason, _ = library.candidate(shape, kernel, blocked)
    return 'workgroup_only' if reason == 'eligible' else reason


def inspect(directory, screen, blocked):
    result = {}
    for header, items, choices in directory:
        expected = screen['files'][header['path']]
        actual, _ = serial.scan(header, items, choices, blocked)
        require(all(value == expected[field] for field, value in header.items()) and actual == expected['reasons'],
                'different serialization or closure')
        types, limits, hits = Counter(), Counter(), 0
        for shape, index, refusal in choices:
            rows, cols, batch, depth = shape
            hits += f'gfx942|{rows}|{cols}|{depth}|{batch}' in blocked['problem']
            kernel = items[index]
            reason = refusal or serial.guard(kernel, blocked)
            if reason == 'matrix_or_workgroup':
                limits[diagnostic(kernel, shape, blocked)] += 1
                recipe = kernel['recipe']
                triple = ','.join(map(str, recipe['size']['matrixInstruction']))
                types[f"{recipe['types']['mi']}:{triple}:{kernel['threads']}"] += 1
        require(sum(limits.values()) == sum(types.values()) == actual['matrix_or_workgroup'], 'matrix recount drift')
        result[header['path']] = dict(class_name=header['class_name'], keys=header['keys'], fresh=actual['eligible'],
                                      problems_exposed=hits, reasons=actual, matrix=types, within_matrix=limits)
    require(result.keys() == screen['files'].keys(), 'missing table')
    return result


def report():
    screens = {name: parse((census.OUT / (name + '-dense.json')).read_bytes())
               for name in ('converted', 'integer', 'side')}
    ledgers, plans, pending = fresh.declared(screens['side']['cut'])
    pool, codes = closure.universe(ledgers)
    blocked, prior = closure.closure(ledgers, plans, catalog=(pool, codes))
    files, groups = {}, defaultdict(list)
    for name, screen in screens.items():
        require(screen['prior'] == prior and screen['pending'] == {key: sha(raw) for key, raw in pending.items()},
                'changed proof or evaluation cut')
        base = {key: set(values) for key, values in blocked.items() if key != 'code'}
        texts = dict(codes)
        fresh.extra_plans(base, texts, pending)
        directory = list(serial.directory(name))
        _, joint = fresh.augment(directory, base, texts, list(pool))
        require(joint == screen['joint'], 'different aliases')
        files.update(inspect(directory, screen, base))
    for item in files.values():
        groups[item['class_name']].append(item)
    totals = {}
    for name, entries in groups.items():
        counts = {key: sum(entry[key] for entry in entries) for key in ('keys', 'fresh', 'problems_exposed')}
        totals[name] = dict(files=len(entries), **counts, fresh_files=sum(bool(entry['fresh']) for entry in entries),
                            **{key: sum((entry[key] for entry in entries), Counter())
                               for key in ('reasons', 'matrix', 'within_matrix')})
    return dict(schema='tcov11/boundaries/1', files=files, totals=totals,
                inputs={name: sha(compact(screen)) for name, screen in screens.items()},
                units='Exact keys, not distinct problems. Problem hits independent of first refusal. Within matrix: '
                      'first remaining check after setting aside the C48 workgroup restriction for diagnosis only; '
                      'no guard removed and no policy, eligible key, packet or price produced by that diagnostic.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    parser.add_argument('--ledger', action='store_true')
    args = parser.parse_args()
    data = report()
    save(TARGET, compact(data), args.write)
    print(sha(compact(data)))
    for name, group in sorted(data['totals'].items()):
        print(name, group['keys'], group['fresh'], group['problems_exposed'], group['within_matrix'])
    if args.ledger:
        census.ledger('boundaries', TARGET, data['units'], inputs=data['inputs'])
