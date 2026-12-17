#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools python3 -B -m detaxis.column [--write] (D4 selection)."""

import argparse
from math import ceil

from detaxis.register import audit, candidates, cpu_lines, distance, freeze
from detaxis.registry import DATA, OUT, pool
from graph_origami.evidence import encode, parse, publish, require, sha, verified


AXIS = '8c3216f0dac3f1f2ec6fc3a640061dda46648447'
KEYS = ('uid', 'symbol', 'index', 'macro', 'problem', 'body')


def identities(row, kernel):
    return ({(name, row[name]) for name in KEYS}
            | {(name, alias[name]) for alias in kernel['aliases'] for name in KEYS[:4]})


def stratum(row):
    cell = row['cell']
    if row['layout'] not in ('TT', 'NT') or row['driver'] != 'N' or row['release'] != 'GridBased' \
            or cell['dtype'] != 'f16' or cell['K'] % cell['DU']:
        return None
    reaim = min(row['effective'], ceil(cell['M'] / cell['MT0']))
    limit = 1 << (row['starts'] - 1).bit_length()
    if limit >= reaim:
        return 'control'
    return 'exact' if limit == row['starts'] else 'rounded'


def select(rows, kernels, previous):
    prior = set()
    for row in previous['rows']:
        prior.update(identities(row, previous['kernels'][row['uid']]))
    eligible = []
    for row in rows:
        kind = stratum(row)
        if kind is not None:
            kernel = kernels[row['release'], row['index']]
            if prior.isdisjoint(identities(row, kernel)):
                eligible.append(dict(row, stratum=kind))
    ordered = sorted(eligible, key=distance)
    chosen, counts, seen = [], {}, set()
    for kind, limit in (('exact', 2), ('rounded', 2), ('control', 4)):
        for layout in ('TT', 'NT'):
            group = [row for row in ordered if row['layout'] == layout and row['stratum'] == kind]
            selected = 0
            for row in group:
                keys = identities(row, kernels[row['release'], row['index']])
                if seen.isdisjoint(keys):
                    seen.update(keys)
                    chosen.append(row)
                    selected += 1
                    if selected == limit:
                        break
            counts[f'{layout}/{kind}'] = dict(keys=len(group), texts=len({row['body'] for row in group}),
                                               requested=limit, selected=selected)
    return chosen, counts, eligible


def registration(kernels, releases, counts, rows):
    raw = verified(OUT / 'axis.json', AXIS)
    previous = parse(raw)
    require(encode(previous['release']) == encode(releases), 'device release changed')
    chosen, strata, eligible = select(rows, kernels, previous)
    plan = freeze('column', chosen, kernels, releases, counts, eligible)
    plan.update(axis=AXIS, axis_sha256=sha(raw), strata=strata)
    for row in plan['rows']:
        predictions = row['predictions']
        changed = (predictions['off']['word'] ^ predictions['e1']['word']) & (255 << 16)
        require(bool(changed) == (row['stratum'] != 'control') and predictions['off']['preserved'] == ['rows']
                and predictions['e1']['preserved'] == ['cols'] and predictions['uso1']['preserved'] == ['rows', 'cols'],
                'unexpected graph prediction')
    return plan


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    plan = registration(*pool())
    screen = audit(plan)
    print(plan['strata'], screen['admit'][-2:], screen['disjoint'])
    for prefix, contents in [('', plan), ('CANDIDATES-', candidates(plan)), ('screen-', screen)]:
        publish(OUT / f'{prefix}column.json', encode(contents), args.write)
    (DATA / 'column.in').write_bytes(cpu_lines(plan))


if __name__ == '__main__':
    main()
