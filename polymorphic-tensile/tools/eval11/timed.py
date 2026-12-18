#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools python3 -B -m eval11.timed stage|check|run PANEL DIR  # ptq guards each timed worker"""

import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys

from eval10 import gate
from eval10.timed import REGISTRY
from eval11 import blind, release
from eval11.blind import OWN, path
from perfwave9 import worker
from perfwave9.worker import LEDGER, ROOT, digest, output, require


def order(receipt, publication):
    committed_at, _, _ = release.chronology(publication)
    require(publication['branch'] == OWN and all(release.chronology(peer)[2] <= committed_at
            for peer in receipt['peers'].values()), 'evaluator freeze must follow all panel forecasts')


def check(group):
    receipt = release.check(group)
    publication = gate.read(ROOT.parent / 'publication.json')
    require(publication['revision'] == output('git', 'rev-parse', 'HEAD')
            and publication['committed'] == output('git', 'log', '-1', '--no-walk', '--format=%cI', 'HEAD'),
            'unpublished snapshot')
    order(receipt, publication)
    return gate.read(path(group, 'jobs.json')), publication, {name: peer['sha256'] for name, peer in receipt['peers'].items()}


def stage(group, folder):
    from perfwave9.stage import snapshot

    require(not path(group, 'commitment.json').exists() and not path(group, 'labels.jsonl').exists(),
            'panel already measured')
    pin = output('git', 'rev-parse', 'HEAD')
    publication = release.push(OWN, pin)
    receipt = release.check(group)
    order(receipt, publication)
    peers = []
    for owner, peer in receipt['peers'].items():
        fresh = release.observe(owner, group, peer['revision'])
        require(all(fresh[key] == value for key, value in peer.items() if key not in ('verified_at', 'verified_tip')),
                'publisher changed before launch')
        peers.append((peer, peer['branch'], [REGISTRY]))
    paths = [*release.inputs(group), release.edit_file(group), path(group, 'release.json'), ROOT.parent / REGISTRY]
    snapshot(folder, pin, paths, additional_peers=peers)
    worker.write(folder / 'publication.json', publication)
    subprocess.run([sys.executable, '-B', '-m', 'eval11.timed', 'check', group, folder], check=True,
                   cwd=folder / ROOT.name, env=dict(os.environ, PYTHONPATH='tools'))
    print('verified snapshot', group, pin, publication['pushed'])


def run(args):
    group = args.mode
    owner, groups, _ = blind.HOLD.read_text().split()
    require(owner == 'codex-eval11' and group in groups.split('+'), 'missing evaluator HOLD')
    args.timed, args.lane, args.gpus = True, group.lower(), gate.GPUS
    config, publication, forecasts = check(group)
    env, binary = worker.runtime(config['build'], blind.binary(group))
    freeze = path(group, 'release.json')
    if args.step == 'locked':
        worker.work(args, config, env, binary, freeze=freeze, repeat=True)
        return
    require(not LEDGER.exists() and not args.folder.exists(), 'already dispatched')
    identity = dict(publication=publication, prices=forecasts, jobs_sha256=digest(path(group, 'jobs.json')))
    command = ['-m', 'eval11.timed', 'locked', group, args.folder]
    marker = args.folder.parent / (group.lower() + '-dispatched.json')
    worker.write(marker, dict(publication=publication, freeze=digest(freeze)))
    try:
        worker.pool(args, config, freeze, command, identity, 'eval11-' + group)
    finally:
        if LEDGER.exists() and args.folder.is_dir():
            shutil.copyfile(LEDGER, args.folder / 'ledger.jsonl')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('step', choices=['stage', 'check', 'run', 'locked'])
    parser.add_argument('mode')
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
