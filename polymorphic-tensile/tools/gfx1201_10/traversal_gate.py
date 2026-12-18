#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools:tools/demand python3 -B -m gfx1201_10.traversal_gate seal | audit | run. Untimed only."""

from pathlib import Path
import subprocess
import sys

from gfx1201_axis.worker import PTQ
from gfx1201_9.panel import read_lines
from gfx1201_9.worker import signatures
from gfx1201_10.acquire import Batch, execute, revision
from gfx1201_10.traversal import BASE, CASES, DATA, INVENTORY, OUT, PRICES, RULE, replicas
from gfx1201_10.traversal_predict import CYCLES, PAIR, PRIMARY
from gfx1201_10.traversal_receipt import DEVICE, replay, run
from gfx1201_10.worker import checked
from graph_origami.evidence import ROOT, encode, git, parse, publish, require, sha, unique, verified


PROBE = OUT / 'probe.json'
GATES = OUT / 'gates'
EXTRA = ('acquire.py', 'audit.py', 'panel.py', 'predict.py', 'worker.py', 'checked.patch', 'wgm.patch',
         'wgm_build.sh', 'traversal.py', 'traversal_predict.py', 'traversal_receipt.py', 'traversal_gate.py')


def manifest():
    extra = [Path(__file__).with_name(name) for name in EXTRA]
    extra.extend(ROOT / 'tools' / name for name in ('gfx1201_9/panel.py', 'gfx1201_9/screen.py', 'gfx1201_9/predict.py',
                                                   'graph_origami/backend.py', 'graph_origami/extensions.py'))
    return signatures(DATA, INVENTORY, extra)


def seal():
    require(not GATES.exists(), 'pilot already started')
    build = manifest()
    original = parse(verified('graph/gfx1201-10/release.json', BASE))['signatures']
    require(all(build[key] == original[key] for key in ('host', 'device_manifest', 'device_files')), 'release drift')
    spec = dict(baseline_commit='9adc6cf75025dfc31a29d9a20cd549ba87c15ea9', drawing_base=BASE,
                inputs={str(path.relative_to(ROOT)): sha(path.read_bytes()) for path in (CASES, INVENTORY, PRICES, RULE)},
                benchmark_set=str(PRICES.relative_to(ROOT)), signatures=build, primary=PRIMARY, cycles=CYCLES,
                pilot='untimed all 264 in panel order; all postchecks required, no holder exceptions',
                repeat_count='3 cycles x 6 mirrored blocks x 6 slots, 4 checked warmups and 1 checked call per slot',
                pattern_check_result='skipped', clocks='property only; no SMI telemetry or pin', power_cap_w=None)
    publish(PROBE, encode(spec), True)
    for path in (PRICES, RULE, PROBE):
        subprocess.run([PTQ, 'freeze', path], check=True)


def forecast(live):
    commit = revision(PROBE, live)
    git('merge-base', '--is-ancestor', BASE, commit)
    spec = parse(PROBE.read_bytes())
    checked(PRICES)
    checked(RULE)
    for group in (spec['inputs'], spec['signatures']['sources'], parse(RULE.read_bytes())['evidence']):
        for name, digest in group.items():
            require(sha(verified(name, commit)) == digest, 'probe source or input drift: ' + name)
    if live:
        require(manifest() == spec['signatures'], 'probe executable drift')
    cases = unique((row['id'], row) for row in read_lines(CASES))
    prices = unique((row['id'], row) for row in read_lines(PRICES))
    inventory = parse(INVENTORY.read_bytes())
    require(len(cases) == 264 and list(cases) == list(prices) and not any(inventory['exposure']['hits'].values())
            and replicas(cases.values()) == inventory['replicas'] and spec['primary'] == PRIMARY, 'draw drift')
    require(all(case['uid'] == prices[key]['uid'] and list(prices[key]['contrasts']) == [PAIR]
                for key, case in cases.items()), 'wrong body or contrast')
    return commit, {key: (case, prices[key]) for key, case in cases.items()}


def campaign(items, folder, seal_commit, forecast_commit, protocol, order, admissions=None):
    timed = admissions is not None
    device = parse(verified('graph/gfx1201-10/scores.json', BASE))['device']

    def launch(directory, key):
        return run(directory, *items[key], timed)

    def validate(row):
        key = row['id']
        replay(*items[key], row, timed)
        require(all(row[field] == device[field] for field in DEVICE), 'different device')
        if timed:
            require(row['header'] == admissions[key]['header'] and row['packets'] == admissions[key]['packets'],
                    'WGM launch or D hash drift')

    return Batch(folder, DATA, seal_commit, forecast_commit, sha(protocol.read_bytes()), order, launch, validate)


def prepare(live):
    commit, items = forecast(live)
    return campaign(items, GATES, commit, commit, PROBE, [('wgm_gate', key) for key in items])


if __name__ == '__main__':
    if sys.argv[1:] == ['seal']:
        seal()
    else:
        execute('gfx1201_10.traversal_gate', prepare)
