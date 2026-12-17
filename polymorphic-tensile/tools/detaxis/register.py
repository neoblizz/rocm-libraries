#!/usr/bin/env python3
"""Usage: cd polymorphic-tensile; PYTHONPATH=tools python3 -B -m detaxis.register axis [--write]."""

import argparse
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from detaxis.axis import predict
from detaxis.packet import FIELDS, controls, launch, uid_number
from detaxis.registry import BASE, DATA, HOST, LAYOUTS, LEDGER, LIBRARIES, OUT, PEER, STEER, blob, pool
from detaxis.registry import ledger as exclusions
from graph_core import e1_start_count
from graph_origami.evidence import encode, parse, publish, require, sha, unique


def distance(row):
    return sum(abs(row['cell'][axis] - 2048) for axis in ('M', 'N', 'K')), row['id']


def select(rows):
    seen, chosen = set(), []

    def take(layout, driver, limit):
        count = 0
        for row in ordered:
            if count == limit:
                break
            if (layout and row['layout'] != layout) or row['driver'] != driver:
                continue
            identity = {(field, row[field]) for field in ('uid', 'symbol', 'index', 'body', 'problem')}
            if seen.isdisjoint(identity):
                chosen.append(row)
                seen.update(identity)
                count += 1
        return count

    ordered = sorted(rows, key=distance)
    for driver in ('M', 'N'):
        for layout in LAYOUTS:
            take(layout, driver, 8)
    singles = sum(take(layout, 'single', 2) for layout in LAYOUTS)
    take(None, 'single', 8 - singles)
    return chosen


def predictions(row, kernel, cohort):
    size, cell = kernel['recipe']['size'], row['cell']
    off, strict, _ = controls(size)
    result = dict(off=predict(cell, size, off),
                  uso1=predict(cell, dict(size, staggerU=0, staggerUMapping=0, staggerStrideShift=0), strict))
    require(result['off']['starts'] == row['starts'] and result['off']['effective'] == row['effective'],
            'start mismatch')
    if cohort == 'column':
        derived = e1_start_count(dict(cell, SU=size['staggerU'], shift=size['staggerStrideShift'],
                                      mapping=size['staggerUMapping'], PGR=size['PrefetchGlobalRead']))
        edited = dict(size, staggerUMapping=0, staggerU=derived or size['staggerU'])
        result['e1'] = predict(cell, edited, controls(edited)[0])
    elif row['starts'] > 1:
        result['flip'] = predict(cell, dict(size, staggerUMapping=1 - size['staggerUMapping']), off ^ (1 << 29))
    return result


def freeze(cohort, rows, kernels, releases, counts, pool_rows):
    selected = unique((row['uid'], kernels[row['release'], row['index']]) for row in rows)
    frozen = []
    for row in rows:
        kernel = selected[row['uid']]
        entry = dict(row, predictions=predictions(row, kernel, cohort))
        entry['launch'] = launch(entry, kernel, cohort)
        frozen.append(entry)
    coverage = {}
    for layout in LAYOUTS:
        for driver in ('M', 'N', 'single'):
            group = [row for row in pool_rows if row['layout'] == layout and row['driver'] == driver]
            support = [row for row in frozen if row['layout'] == layout and row['driver'] == driver]
            coverage[layout + '/' + driver] = dict(keys=len(group), bodies=len({row['body'] for row in group}),
                                                    selected=len(support))
    return dict(schema='codex-detaxis/plan/1', cohort=cohort, base=BASE, host=HOST, libraries=LIBRARIES,
                ledger=LEDGER, steering=STEER, underfill=PEER, release=releases, inventory=dict(counts),
                coverage=coverage, rows=frozen, kernels=selected, lane='bare', physical=2, visible=1)


def candidates(plan):
    result = []
    for row in plan['rows']:
        kernel = plan['kernels'][row['uid']]
        require(encode(row['launch']) == encode(launch(row, kernel, plan['cohort']))
                and encode(row['predictions']) == encode(predictions(row, kernel, plan['cohort'])), 'plan changed')
        result.append(dict({key: row[key] for key in FIELDS}, build=LIBRARIES['library/libhipblaslt.so'],
                           declared_soft=[]))
    for field in ('id', 'uid', 'index', 'symbol', 'body', 'problem'):
        unique((row[field], None) for row in result)
    require(len(result) == len(plan['kernels']) > 0, 'non-exhaustive candidate file')
    return result


def aliases(plan, blocked):
    count = 0
    for row in plan['rows']:
        family = plan['kernels'][row['uid']]['aliases']
        require({field: row[field] for field in ('uid', 'symbol', 'index', 'release', 'macro')} in family,
                'missing selected alias')
        require(row['body'] not in blocked['body'] and row['problem'] not in blocked['problem']
                and f"gfx942|{row['index']}" not in blocked['index'], 'prior exposure')
        for entry in family:
            require(str(uid_number(entry['uid'])) not in blocked['uid']
                    and entry['symbol'] not in blocked['symbol'] and entry['macro'] not in blocked['macro'],
                    'prior alias')
            count += 1
    return count


def audit(plan):
    with TemporaryDirectory() as folder:
        root = Path(folder)
        for version in (6, 7):
            tool = root / f'steer{version}/exposure_ledger.py'
            tool.parent.mkdir()
            tool.write_bytes(blob(STEER, 'tools/' + str(tool.relative_to(root))))
        ledger = root / 'ledger.json'
        ledger.write_bytes(blob(STEER, 'graph/steer7/exposure-ledger.json'))
        peers = [root / f'CANDIDATES-{arch}.json' for arch in ('gfx942', 'gfx1201')]
        for peer in peers:
            peer.write_bytes(blob(PEER, 'graph/underfill/' + peer.name))
        reserved = parse(blob(PEER, 'graph/underfill/plan.json'))['rows']
        published = [row for peer in peers for row in parse(peer.read_bytes())]
        unique((row['id'], None) for row in published)
        expected = {tuple(row[field] for field in FIELDS[1:-1]) + (row[problem],)
                    for row in reserved for problem in ('problem', 'source')}
        require({tuple(row[field] for field in FIELDS[1:]) for row in published} == expected
                and len(published) == len(expected) > 0, 'incomplete peer registration')
        own = root / (plan['cohort'] + '.json')
        own.write_bytes(encode(candidates(plan)))
        command = [sys.executable, '-B', tool]
        admission = subprocess.check_output([*command, 'admit', own, '--ledger', ledger, '--ledger-sha256', LEDGER,
                                             '--release', LIBRARIES['library/libhipblaslt.so']], text=True)
        require('0 VIOLATION, 0 SOFT, 0 warning,' in admission, 'exposure')
        inputs = [own, *peers]
        if plan['cohort'] == 'column':
            inputs.append(OUT / 'CANDIDATES-axis.json')
        separation = subprocess.check_output([*command, 'disjoint', *inputs], text=True)
        return dict(ledger=LEDGER, pin=STEER, plan_sha256=sha(encode(plan)),
                    candidates_sha256=sha(own.read_bytes()), peer_sha256={peer.name: sha(peer.read_bytes()) for peer in peers},
                    aliases=aliases(plan, exclusions()), admit=admission.splitlines(), disjoint=separation.splitlines())


def cpu_lines(plan):
    lines = []
    for row in plan['rows']:
        kernel = plan['kernels'][row['uid']]
        tables = plan['release'][row['release']]['tables']
        solution = kernel['recipe']
        token = {'f16': 'HH', 'bf16': 'BB'}[kernel['dtype']]
        left = 'Alik' if solution['transA'] == 'T' else 'Ailk'
        right = 'Bjlk' if solution['transB'] == 'T' else 'Bljk'
        prefix, = [key for key in tables if f'_{left}_{right}_' in key and key.startswith('TensileLibrary_' + token)]
        fields = [row['id'], row['release'], prefix, *row['launch'][:12]]
        lines.append(' '.join(map(str, fields)))
    return ('\n'.join(lines) + '\n').encode()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('cohort', choices=['axis'])
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    kernels, releases, counts, rows = pool()
    chosen = select(rows)
    plan = freeze('axis', chosen, kernels, releases, counts, rows)
    screen = audit(plan)
    print(plan['coverage'], screen['admit'][-3:], screen['disjoint'])
    OUT.mkdir(exist_ok=True)
    for name, contents in [('axis', plan), ('CANDIDATES-axis', candidates(plan)), ('screen-axis', screen)]:
        publish(OUT / f'{name}.json', encode(contents), args.write)
    (DATA / 'axis.in').write_bytes(cpu_lines(plan))


if __name__ == '__main__':
    main()
