#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools python3 -B -m eval11.multiples L12 [--write]  # hidden device, no timing."""

import argparse
from collections import Counter

from eval11 import followup, registry
from graph_origami.evidence import require, sha
from perfwave9 import inventory
from perfwave9.panel import compact, save, uid_number


AXES = {'BoundSizeMultiple': 'K', 'Free0SizeMultiple': 'M', 'Free1SizeMultiple': 'N'}


def checks(row, solution):
    require(solution['index'] == row['index'] and solution['solutionUid'] == uid_number(row['uid'])
            and sha(solution['kernelName'].encode()) == row['symbol'], 'wrong solution')
    tree = solution['problemPredicate']
    require(tree['type'] == 'And', 'unsupported predicate composition')
    result = {}
    for predicate in tree['value']:
        kind = predicate['type']
        if kind not in AXES:
            continue
        axis = AXES[kind]
        divisor, index = predicate['value'], predicate['index']
        require(kind not in result and index in (-1, 0) and isinstance(divisor, int) and not isinstance(divisor, bool)
                and divisor > 0,
                'unsupported multiple predicate')
        size = row['cell'][axis]
        result[kind] = dict(index=index, axis=axis, size=size, divisor=divisor, remainder=size % divisor)
    return result


def scan(frame, interface):
    rows = {row['id']: row for row in frame['rows']}
    records, rejected, counts = {}, [], Counter()
    for job in interface.index.tables(sorted(frame['releases'])):
        name, directory, prefix = job
        header, _, choices = interface.index.load(job)
        require(header == frame['releases'][name]['tables'][prefix], 'changed predicate source')
        file = directory / (prefix + '.dat.zlib')
        source = inventory.read(file)
        require(header['table'] == sha(file.read_bytes()), 'changed matching table')
        solutions = {item['index']: item for item in source['solutions']}
        require(len(solutions) == len(source['solutions']), 'duplicate solution index')
        for case, row in rows.items():
            if row['logic_file'] != header['path']:
                continue
            shape = [row['cell'][axis] for axis in ('M', 'N', 'batch', 'K')]
            require(row['release'] == name and case not in records and [index for key, index in choices
                    if list(key) == shape] == [row['index']], 'different exact key')
            tested = checks(row, solutions[row['index']])
            counts.update(tested.keys())
            if any(item['remainder'] for item in tested.values()):
                rejected.append(case)
            records[case] = dict(table=header['table'], index=row['index'], predicates=tested)
    require(records.keys() == rows.keys(), 'incomplete predicate audit')
    return dict(schema='eval11/multiples/1', panel=frame['cohort'], rows=records, refused=sorted(rejected),
                tested=counts, scope='Necessary alignment only. Not sufficient for live PICK, BIND or gates.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('panel')
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    frame, digest = registry.plan(args.panel)
    report = scan(frame, followup.interface_for(frame['extension'], frame['cover_revision']))
    raw = compact(dict(report, plan_sha256=digest))
    save(registry.path(args.panel, 'multiples.json'), raw, args.write)
    print(sha(raw), len(report['rows']), len(report['refused']), report['tested'])
