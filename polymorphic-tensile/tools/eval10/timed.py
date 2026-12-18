#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools python3 -B -m eval10.timed stage|run E|F|G|L|L2 NEW_DIR"""

import argparse
from datetime import datetime
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

from eval10 import gate
from perfwave9 import worker
from perfwave9.worker import LEDGER, PTQ, ROOT, committed, digest, distinct, output, require


OWN = 'origin/pt/codex-eval10'
PEER = 'origin/pt/codex-ga3-10'
REGISTRY = 'polymorphic-tensile/orchestration/ledger/frozen.json'
FORECASTS = {group: f'polymorphic-tensile/graph/ga3-10/held-{group.lower()}.json' for group in gate.PANELS}
ARCHIVED = {'E': 'ccb1fd674158360414f162cacf345bb8b18bf73e',
            'F': '96010590473c0a0f762a222fd16d9bc1f686bf79',
            'G': '36450bb0f45a2b247ee3892349385d02575aaaf4',
            'L': 'fbc9545d2b8f33ecca1101dac8c70e192ee83a0c',
            'L2': 'd2cd32de53a9eb75551e4a09670fc9c3a98c1b15'}
GATES = {'E': 'f7e67f00e5b0f8056808d45412de1d173c26657113980c9c47828a64006dace8',
         'F': 'eef5bd48ea04eeba3a9a85303c321d4598e73f9d883eb8349ed7b22a6cab9462',
         'G': '52362dbc38caa116c08d501bd18d7f31a10fffd76b32db06cbb1f55204b9faa7',
         'L': '05bd71e2dbfa25a1b43c63ba86f8a9a3b0f70e07f540a258254046652b56cc0b',
         'L2': '66afdf31680f68698d3176eabc26048e0a33f87dbf315cabe8a2e36c42fc479d'}
CUTOFF = datetime.fromisoformat('2026-12-17T20:30:00-08:00')
L_FORECAST = datetime.fromisoformat('2026-12-17T19:50:00-08:00')
DEADLINES = {'L': L_FORECAST, 'L2': datetime.fromisoformat('2026-12-17T19:55:00-08:00')}
CLOCK_MARGIN_S = 120


def path(group, item):
    return gate.OUT / f'{group.lower()}-{item}'


def inputs(group):
    plan = worker.RECORDS / 'e-plan.json' if group == 'E' else path(group, 'plan.json')
    scripts = [ROOT / 'tools/eval10' / (name + '.py') for name in ('timed', 'release', 'score', 'panel', 'audit', 'report')]
    prior = [path('E', 'score.json'), path('E', 'release.json')] if group == 'F' else []
    if group in DEADLINES:
        prior = [path('L', 'census.json'), path(group, 'screen.json'), path(group, 'coverage.json')]
    if group == 'L2':
        prior.extend([path(group, 'kernels.json'), path('L', 'screen.json')])
    return [*gate.files(group), PTQ, plan, path(group, 'packets.tsv'), path(group, 'gate.json'),
            ROOT / 'tools/perfwave9/trace.py', *scripts, *prior]


def staged(group, revision=None):
    if revision:
        return {file.relative_to(ROOT).as_posix(): hashlib.sha256(blob(revision, file.relative_to(ROOT.parent))).hexdigest()
                for file in inputs(group)}
    return {file.relative_to(ROOT).as_posix(): digest(file) for file in inputs(group)}


def blob(revision, name):
    return subprocess.check_output(['git', 'show', f'{revision}:{name}'], cwd=ROOT)


def forecasts(group):
    return {key: FORECASTS[key] for key in (('E', 'F') if group in ('E', 'F') else (group,))}


def forecast_cutoff(group, peer):
    if group in DEADLINES:
        require(datetime.fromisoformat(peer['pushed']) <= DEADLINES[group], f'late {group} forecast')


def launch_window(now):
    require(now + 900 < CUTOFF.timestamp(), 'insufficient L session margin')


def clock_bounds(bracket):
    before, pool, after = bracket
    launch_window(after)
    require(-CLOCK_MARGIN_S < before - pool <= after - pool < CLOCK_MARGIN_S, 'pool clock outside L margin')
    return before - pool, after - pool


def completion(bracket, ended):
    low, high = clock_bounds(bracket)
    stop = datetime.fromisoformat(ended).timestamp()
    require(bracket[1] <= stop and stop + high < CUTOFF.timestamp(), 'L suite exceeds cutoff')
    return [datetime.fromtimestamp(stop + offset, CUTOFF.tzinfo).isoformat(timespec='milliseconds')
            for offset in (low, high)]


def verify_joint(peer, group):
    forecast_cutoff(group, peer)
    revision = peer['revision']
    require(peer['branch'] == PEER and peer['observed_tip'] == revision and len(revision) == 40, 'joint push')
    output('git', 'merge-base', '--is-ancestor', revision, PEER)
    stamp = output('git', 'log', '-1', '--no-walk', '--format=%cI', revision)
    require(stamp == peer['committed'] and datetime.fromisoformat(stamp) <= datetime.fromisoformat(peer['pushed'])
            <= datetime.fromisoformat(peer['verified_at']), 'peer chronology')
    registry = json.loads(blob(revision, REGISTRY), object_pairs_hook=distinct)
    documents = {}
    expected = forecasts(group)
    require(set(peer['joint']) == expected.keys(), 'missing peer panel')
    for key, name in expected.items():
        raw = blob(revision, name)
        require(hashlib.sha256(raw).hexdigest() == registry[name]['sha256'] == peer['joint'][key], 'peer ptq freeze')
        documents[key] = json.loads(raw, object_pairs_hook=distinct)
    return documents


def ordering(group, receipt, publication):
    forecast_cutoff(group, receipt['peer'])
    committed_at = datetime.fromisoformat(publication['committed'])
    pushed = datetime.fromisoformat(publication['pushed'])
    require(publication['branch'] == OWN and datetime.fromisoformat(receipt['peer']['verified_at'])
            <= committed_at <= pushed <= datetime.fromisoformat(publication['verified_at']), 'receipt chronology')
    if group == 'F':
        prior = receipt['e_scored']
        require(prior['branch'] == OWN and datetime.fromisoformat(prior['pushed']) <= min(committed_at, CUTOFF)
                and prior['score_sha256'] == digest(path('E', 'score.json'))
                and receipt['peer'] == gate.read(path('E', 'release.json'))['peer'], 'S1.1 prerequisite')
    else:
        require(receipt['e_scored'] is None, 'unexpected prior panel')
    if group in DEADLINES:
        launch_window(datetime.fromisoformat(publication['verified_at']).timestamp())


def check(group):
    release = path(group, 'release.json')
    output(PTQ, 'check-frozen', release)
    for file in inputs(group):
        committed(file)
    receipt = gate.read(release)
    publication = gate.read(ROOT.parent / 'publication.json')
    require(publication['revision'] == output('git', 'rev-parse', 'HEAD')
            and publication['committed'] == output('git', 'log', '-1', '--no-walk', '--format=%cI', 'HEAD')
            and receipt['decision'] == 'released' and receipt['panel'] == group
            and receipt['staged'] == staged(group), 'unpublished or changed snapshot')
    ordering(group, receipt, publication)
    forecast = verify_joint(receipt['peer'], group)[group]
    config = gate.read(path(group, 'jobs.json'))
    jobs = config['jobs']
    require(digest(path(group, 'jobs.json')) == gate.PANELS[group][0]
            and digest(path(group, 'gate.json')) == GATES[group]
            and config['plan_sha256'] == receipt['plan_sha256']
            and config['build']['packets_sha256'] == digest(path(group, 'packets.tsv')) == receipt['packets_sha256']
            and config['replicate'] == receipt['replicate'] and receipt['methods'] == forecast['methods']
            and jobs.keys() == receipt['rows'].keys() == forecast['rows'].keys()
            and all(receipt['rows'][case] == forecast['rows'][case]['delta_pct']['gsu_strict']['edit'] for case in jobs),
            'wrong forecast or cases')
    return config, publication, receipt['peer']['joint'][group]


def stage(group, folder):
    from eval10.release import publication, validate
    from perfwave9.stage import snapshot

    require(group not in ARCHIVED and group in GATES, 'already measured or not admitted')
    if group in DEADLINES:
        launch_window(datetime.now().timestamp())
    pin = output('git', 'rev-parse', 'HEAD')
    released = publication(OWN, pin)
    receipt = validate(group, pin)
    ordering(group, receipt, released)
    files = [*inputs(group), path(group, 'release.json'), ROOT.parent / REGISTRY]
    peer = dict(receipt['peer'], path=FORECASTS[group])
    snapshot(folder, pin, files, peer, PEER, [*forecasts(group).values(), REGISTRY])
    worker.write(folder / 'publication.json', released)
    subprocess.run([sys.executable, '-B', '-m', 'eval10.timed', 'check', group, folder], check=True,
                   cwd=folder / ROOT.name, env=dict(os.environ, PYTHONPATH='tools'))
    print('verified snapshot', group, pin, released['pushed'])


def run(args):
    group = args.mode
    args.timed, args.lane, args.gpus = True, group.lower(), gate.GPUS
    if group in DEADLINES:
        launch_window(datetime.now().timestamp() + CLOCK_MARGIN_S)
        args.batch_deadline = CUTOFF.timestamp() - CLOCK_MARGIN_S
    config, publication, forecast = check(group)
    env, binary = worker.runtime(config['build'], gate.PANELS[group][2])
    freeze = path(group, 'release.json')
    if args.step == 'locked':
        worker.work(args, config, env, binary, freeze=freeze, repeat=True)
        return
    require(not LEDGER.exists() and not args.folder.exists(), 'already dispatched')
    identity = dict(publication=publication, prices=forecast, jobs_sha256=gate.PANELS[group][0])
    command = ['-m', 'eval10.timed', 'locked', group, args.folder]
    try:
        worker.pool(args, config, freeze, command, identity, 'eval10-' + group)
    finally:
        if LEDGER.exists():
            shutil.copyfile(LEDGER, args.folder / 'ledger.jsonl')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('step', choices=['stage', 'check', 'run', 'locked'])
    parser.add_argument('mode', choices=GATES)
    parser.add_argument('folder', type=Path)
    args = parser.parse_args()
    args.folder = args.folder.resolve()
    os.environ['PATH'] = '/opt/rocm/bin:' + os.environ['PATH']
    if args.step == 'stage':
        stage(args.mode, args.folder)
    elif args.step == 'check':
        check(args.mode)
    else:
        run(args)
