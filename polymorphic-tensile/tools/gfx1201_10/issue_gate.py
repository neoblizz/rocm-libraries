#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools:tools/demand python3 -B -m gfx1201_10.issue_gate seal | audit | run. Untimed."""

from pathlib import Path
import subprocess
import sys

from gfx1201_axis.worker import PTQ
from gfx1201_9.panel import read_lines
from gfx1201_10.acquire import execute, revision
from gfx1201_10.issue_decode import WINDOWS
from gfx1201_10.issue_predict import PRIMARY
from gfx1201_10.single import BASE, CASES, COUNT, INVENTORY, OUT, PRICES, RULE
from gfx1201_10.traversal_gate import PROBE as WGM_PROBE, campaign, manifest
from gfx1201_10.traversal_predict import PAIR
from gfx1201_10.worker import checked
from graph_origami.evidence import ROOT, encode, git, parse, publish, require, sha, unique, verified


PROBE = OUT / 'probe.json'
GATES = OUT / 'gates'
SOURCES = [Path(__file__), Path(__file__).with_name('traversal_gate.py')]


def seal():
    require(not GATES.exists(), 'gates already started')
    original = parse(verified(WGM_PROBE, BASE))
    require(original['signatures'] == manifest(), 'different probe or device build')
    native = Path.home() / 'pt-data/codex-gfx1201-10'
    extension, = (native / 'issue').glob('_wgm_issue*.so')
    spec = dict(primary=PRIMARY, baseline_commit=original['baseline_commit'], base=BASE,
                benchmark_set=str(PRICES.relative_to(ROOT)),
                inputs={str(path.relative_to(ROOT)): sha(path.read_bytes())
                        for path in (PRICES, RULE, CASES, WINDOWS, INVENTORY, WGM_PROBE, *SOURCES)},
                native_module=sha(extension.read_bytes()),
                native_manifest=sha((native / 'native/artifacts.sha256').read_bytes()),
                pilot='96 untimed single-start bodies, no replacement, complete checks including final snapshots',
                **{key: original[key] for key in ('signatures', 'repeat_count', 'cycles', 'clocks', 'power_cap_w',
                                                 'pattern_check_result')})
    publish(PROBE, encode(spec), True)
    for path in (PRICES, RULE, PROBE):
        subprocess.run([PTQ, 'freeze', path], check=True)


def forecast(live):
    commit = revision(PROBE, live)
    git('merge-base', '--is-ancestor', BASE, commit)
    spec = parse(PROBE.read_bytes())
    for path in (PRICES, RULE):
        checked(path)
    for group in (spec['inputs'], spec['signatures']['sources'], parse(RULE.read_bytes())['evidence']):
        for name, digest in group.items():
            require(sha(verified(name, commit)) == digest, 'input changed: ' + name)
    if live:
        require(spec['signatures'] == manifest(), 'different binary from approved WGM run')
    rows = unique((row['id'], row) for row in read_lines(CASES))
    prices = unique((row['id'], row) for row in read_lines(PRICES))
    windows = unique((row['id'], row) for row in read_lines(WINDOWS))
    inventory = parse(INVENTORY.read_bytes())
    require(len(rows) == COUNT and list(rows) == list(prices) == list(windows) and
            sorted(inventory['replicas']) == sorted(rows) and not any(inventory['exposure']['hits'].values())
            and spec['primary'] == PRIMARY, 'wrong panel')
    for key, case in rows.items():
        price = prices[key]
        require(case['uid'] == price['uid'] == windows[key]['uid'] and price['window'] == windows[key]['window']
                and case['effective'] == 0 and case['starts'] == 1 and list(price['contrasts']) == [PAIR]
                and price['ends']['on']['issue']['slots'] == windows[key]['valu_slots']
                and price['ends']['wgm1']['issue']['slots'] == 0, 'unbound path')
    return commit, {key: (case, prices[key]) for key, case in rows.items()}


def gates(commit, items):
    return campaign(items, GATES, commit, commit, PROBE, [('issue_gate', key) for key in items])


def prepare(live):
    return gates(*forecast(live))


if __name__ == '__main__':
    if sys.argv[1:] == ['seal']:
        seal()
    else:
        execute('gfx1201_10.issue_gate', prepare)
