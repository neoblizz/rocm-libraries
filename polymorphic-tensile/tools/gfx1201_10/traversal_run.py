#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools:tools/demand python3 -B -m gfx1201_10.traversal_run seal | audit | run."""

from collections import Counter
from pathlib import Path
import subprocess
import sys

from gfx1201_axis.worker import PTQ
from gfx1201_9.panel import json_lines
from gfx1201_10.acquire import execute, revision
from gfx1201_10.traversal import DATA, INVENTORY, OUT, PRICES, RULE, replicas
from gfx1201_10.traversal_gate import GATES, PROBE, campaign, forecast
from gfx1201_10.traversal_predict import PAIR, PRIMARY
from graph_origami.evidence import ROOT, encode, git, parse, publish, require, sha, unique, verified


JOBS = OUT / 'jobs.jsonl'
RELEASE = OUT / 'release.json'
TIMED = OUT / 'timed'
GATE_FILES = (GATES / 'receipts.jsonl', GATES / 'chunks.jsonl')


def plan(items, admissions):
    primary = [('wgm_primary', key) for key in items]
    repeat = [('wgm_replica', key) for key in replicas(case for case, _ in items.values())]
    require(list(admissions) == list(items) and len(primary) == 264 and len(repeat) == 89, 'incomplete gates')
    jobs = []
    for run, key in primary + repeat:
        case, price = items[key]
        row = admissions[key]
        jobs.append(dict(id=key, run=run, cohort=case['cohort'], uid=case['uid'], index=case['solution_index'],
                         grid=case['grid'], threads=case['threads'], code=case['code'], packets=row['packets'],
                         identity=row['identity'], header=sha(row['header'].encode()),
                         log_latency=price['contrasts'][PAIR]['log_ratio']))
    return primary + repeat, jobs


def release(items, admissions, commit):
    order, jobs = plan(items, admissions)
    rule = parse(RULE.read_bytes())
    multi = [row for row in jobs if row['cohort'] == 'multi' and row['run'] == 'wgm_primary']
    require(len(multi) == PRIMARY['n'] and [row['id'] for row in multi if row['log_latency']['stock'] == 0] ==
            rule['secondary']['stock_exact_zero'] and rule['primary'] == PRIMARY, 'wrong primary or subgroup')
    paths = (RULE, PRICES, PROBE, INVENTORY, *GATE_FILES, Path(__file__))
    metadata = dict(forecasts=commit, primary=PRIMARY, secondary=rule['secondary'], protocol=rule['protocol'],
                    jobs=sha(json_lines(jobs)), runs=Counter(run for run, _ in order),
                    plan={str(path.relative_to(ROOT)): sha(path.read_bytes()) for path in paths},
                    packet='SHA-256 of complete pointer-free v3. Only byte 8 changes. Clone uses natural packet.',
                    admission='All 264 untimed D/packet checks, no holder exceptions; repeat every gate when timed.')
    return order, json_lines(jobs), encode(metadata)


def inputs(live):
    commit, items = forecast(live)
    gates = campaign(items, GATES, commit, commit, PROBE, [('wgm_gate', key) for key in items])
    admissions = unique((row['id'], row) for row in gates.audit())
    order, jobs, metadata = release(items, admissions, commit)
    return commit, items, admissions, order, jobs, metadata


def seal():
    require(not TIMED.exists(), 'timing already started')
    _, _, admissions, _, jobs, metadata = inputs(True)
    for key, row in admissions.items():
        require(sha((DATA / 'wgm_gate' / key).read_bytes()) == row['transcript'], 'untimed transcript drift')
    for path, raw in [(JOBS, jobs), (RELEASE, metadata)]:
        publish(path, raw, True)
        subprocess.run([PTQ, 'freeze', path], check=True)


def prepare(live):
    seal_commit = revision(RELEASE, live)
    require(revision(JOBS, live) == seal_commit, 'unbound jobs')
    commit, items, admissions, order, jobs, metadata = inputs(live)
    git('merge-base', '--is-ancestor', commit, seal_commit)
    require(jobs == JOBS.read_bytes() and metadata == RELEASE.read_bytes(), 'released plan changed')
    for name, digest in parse(metadata)['plan'].items():
        require(sha(verified(name, seal_commit)) == digest, 'evidence differs from timing release')
    return campaign(items, TIMED, seal_commit, commit, RELEASE, order, admissions)


if __name__ == '__main__':
    if sys.argv[1:] == ['seal']:
        seal()
    else:
        execute('gfx1201_10.traversal_run', prepare)
