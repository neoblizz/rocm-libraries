#!/usr/bin/env python3
"""Usage: tools/attr11/cpu.sh python3 -B -m attr11.plan19 [--draft | --write]."""

import argparse
from collections import Counter

from attr11 import common, plan, released, run19
from attr11.suite19 import DATA, FROZEN, OUT, PANELS, PROGRAM, REVEALS
from cover11 import wire as gradient
from graph_origami.evidence import ROOT, encode, git, parse, publish, require, sha, unique, verified
from perfwave9.panel import compact
from tcov11 import wire as explicit
from xcov11 import wire as native


SOURCES = {'L8': (2000, 'codex-xcov11', native), 'L7': (384, 'codex-cover11', gradient),
           'L9': (1927, 'codex-xcov11', native), 'L11': (405, 'codex-tcov11', explicit)}


def dependencies(first):
    binaries = unique((name, digest) for digest, name in
                      (line.split() for line in (PROGRAM / 'build.log').read_text().splitlines()))
    for name, digest in first['binaries'].items():
        if name.startswith(('/', 'abi1/')) or name in ('control', 'instrument'):
            require(binaries[name] == digest, 'changed stack, controls or scalar ABI')
    revisions = {'add11': common.ADD, 'xcov11': '430f4fb55be93945c3840883de8db7c419ed0c2c',
                 'tcov11': '08f1a4d15bf164f8493f4dc737b18310fd0026a5'}
    peers = {}
    for path in sorted((PROGRAM / 'peer').glob('*/*')):
        if path.suffix in ('.py', '.patch'):
            key = str(path.relative_to(PROGRAM / 'peer'))
            content = plan.blob(revisions[path.parent.name], 'tools/' + key)
            require(content == path.read_bytes(), 'changed peer code')
            peers[key] = sha(content)
    require(len(peers) == 17, 'prepare19.sh peers required')
    return binaries, peers, revisions


def freeze(args):
    first = parse(verified(released.FORECAST, released.PIN))
    built, peers, revisions = dependencies(first)
    profiles = parse(plan.blob(common.COVER, 'graph/cover11/fp8-array-rates.json'))['profiles']
    forecasts, files, bodies, cases = {}, {}, set(), set()
    for panel, definition in SOURCES.items():
        tasks, prices, labels, proof = plan.census(panel, built, profiles,
                    source=(REVEALS[panel], *definition), program=PROGRAM)
        bodies.update(row['body'] for row in labels.values())
        cases.update(labels)
        for key, (cohort, mode, expected) in PANELS.items():
            if cohort != panel:
                continue
            selected = {case: price for case, price in prices.items() if price['ga'] == mode}
            require(len(selected) == expected, 'T19 population drift')
            vector = b''.join(map(compact, selected.values()))
            jobs = compact(dict(tasks, panel=key, order=common.order(selected),
                                jobs={case: tasks['jobs'][case] for case in selected}))
            path = OUT / f'{key.lower()}-predicted.jsonl'
            groups = Counter(map(released.cell, selected.values()))
            forecasts[key] = dict(panel=panel, ga=mode, bodies=expected, groups=groups, passes='RWC', evidence=proof,
                                  path=str(path.relative_to(ROOT)), sha256=sha(vector), jobs_sha256=sha(jobs))
            files[path], files[DATA / f'{key}-jobs.json'] = vector, jobs
            print(key, groups, 'rows', expected, 'resolved', sum(labels[case]['resolved'] for case in selected))
    require(len(bodies) == len(cases) == sum(value[2] for value in PANELS.values()) == 4716, 'body collision')
    record = {key: first[key] for key in ('ops', 'nodes', 'edges', 'path', 'regime', 'structural_changes',
                                         'units', 'metrics', 'definitions')}
    require(record['metrics'] == common.METRICS and run19.staged().items() >=
            dict(first['staged'], **{'tools/attr11/run.py': parse((common.OUT / 'ledger-read.json').read_bytes())['runner']}).items(),
            'T1 controls changed')
    record.update(schema='attr11/t19/forecast/1', status='previously exposed, not a price', deployment=False,
                  measured_delta=None, predicted_delta=forecasts, binaries=built, peers=peers,
                  staged=run19.staged(), sources=revisions, contract=dict(revision=git('rev-parse', '41008baf7f0'),
                  section='notes/codex-attr11.md:T19', priority=list(PANELS), bodies=4716, max_seconds=300,
                  jobs=14148, seed=11114, draws=10000, cuts=first['contract']['cuts'],
                  primary='GA2 additions by panel: positive rank of EA change vs F0 residual; compare main reads and refill',
                  caveat='L9 ties do not imply no ordering. No HBM, causality, deployment, or held-out inference.'))
    run19.validate(record)
    if not args.draft:
        OUT.mkdir(parents=True, exist_ok=True)
        for path, raw in files.items():
            if path.parent == DATA:
                if args.write:
                    with path.open('xb') as stream:
                        stream.write(raw)
                require(path.read_bytes() == raw, 'job drift')
            else:
                publish(path, raw, args.write)
        publish(FROZEN, encode(record), args.write)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--draft', action='store_true')
    mode.add_argument('--write', action='store_true')
    freeze(parser.parse_args())
