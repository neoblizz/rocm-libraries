#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools:tools/demand python3 -B -m gfx1201_10.issue_run seal | audit | run."""

from pathlib import Path
import subprocess
import sys

from gfx1201_axis.worker import PTQ
from gfx1201_9.panel import json_lines
from gfx1201_10.acquire import execute, revision
from gfx1201_10.issue_gate import GATES, PROBE, forecast, gates
from gfx1201_10.issue_predict import PRIMARY
from gfx1201_10.single import COUNT, INVENTORY, OUT, PRICES, RULE
from gfx1201_10.traversal import DATA
from gfx1201_10.traversal_gate import campaign
from gfx1201_10.traversal_predict import PAIR
from graph_origami.evidence import ROOT, encode, git, parse, publish, require, sha, unique, verified


JOBS = OUT / 'jobs.jsonl'
RELEASE = OUT / 'release.json'
TIMED = OUT / 'timed'
GATE_FILES = (GATES / 'receipts.jsonl', GATES / 'chunks.jsonl')


def inputs(live):
    commit, items = forecast(live)
    admissions = unique((row['id'], row) for row in gates(commit, items).audit())
    require(list(admissions) == list(items) and len(items) == COUNT, 'not all gates passed')
    rule = parse(RULE.read_bytes())
    require(rule['primary'] == PRIMARY and rule['secondary']['stock_exact_zero'] == list(items), 'wrong test')
    repeats = parse(INVENTORY.read_bytes())['replicas']
    order = [('issue_primary', key) for key in items] + [('issue_replica', key) for key in repeats]
    jobs = []
    for run, key in order:
        case, price = items[key]
        row = admissions[key]
        estimates = dict(price['contrasts'][PAIR]['log_ratio'], flat_issue=rule['secondary']['flat_issue'])
        jobs.append(dict(run=run, id=key, uid=case['uid'], index=case['solution_index'], code=case['code'],
                         grid=case['grid'], threads=case['threads'], packets=row['packets'], identity=row['identity'],
                         header=sha(row['header'].encode()), path=price['window'], log_latency=estimates))
    binding = (RULE, PRICES, PROBE, INVENTORY, *GATE_FILES, Path(__file__))
    metadata = dict(forecasts=commit, primary=PRIMARY, secondary=rule['secondary'], protocol=rule['protocol'],
                    between_ids=repeats[:32], jobs=sha(json_lines(jobs)), runs={'issue_primary': COUNT,
                    'issue_replica': COUNT}, packet='only WGM byte 8 differs, repeat full header + output gates',
                    plan={str(path.relative_to(ROOT)): sha(path.read_bytes()) for path in binding})
    return commit, items, admissions, order, json_lines(jobs), encode(metadata)


def seal():
    require(not TIMED.exists(), 'timing already started')
    _, _, admissions, _, jobs, metadata = inputs(True)
    for key, row in admissions.items():
        require(sha((DATA / 'issue_gate' / key).read_bytes()) == row['transcript'], 'raw gate drift')
    for path, raw in [(JOBS, jobs), (RELEASE, metadata)]:
        publish(path, raw, True)
        subprocess.run([PTQ, 'freeze', path], check=True)


def prepare(live):
    seal_commit = revision(RELEASE, live)
    require(revision(JOBS, live) == seal_commit, 'unbound release')
    commit, items, admissions, order, jobs, metadata = inputs(live)
    git('merge-base', '--is-ancestor', commit, seal_commit)
    require(jobs == JOBS.read_bytes() and metadata == RELEASE.read_bytes(), 'release drift')
    for name, digest in parse(metadata)['plan'].items():
        require(sha(verified(name, seal_commit)) == digest, 'different plan')
    return campaign(items, TIMED, seal_commit, commit, RELEASE, order, admissions)


if __name__ == '__main__':
    if sys.argv[1:] == ['seal']:
        seal()
    else:
        execute('gfx1201_10.issue_run', prepare)
