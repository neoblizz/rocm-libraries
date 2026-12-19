#!/usr/bin/env python3
"""Usage: masked python3 -B -m eval12.timed stage PANEL DIR; use transfer.sh to run under HOLD and ptq."""

import argparse
from datetime import datetime
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

from eval10 import gate
from eval12 import pool
from eval12.pool import HOLD, path
from perfwave9 import worker
from perfwave9.worker import LEDGER, PTQ, ROOT, committed, digest, output, require


def bindings(group):
    if group == 'DR':
        source = ROOT / 'graph/eval11'
        return source / 'l3-jobs.json', source / 'l3-release.json'
    return path(group, 'jobs.json'), path(group, 'prices.json')


def config_for(group, config):
    if group == 'DR':
        require(len(config['jobs']) == 2000 and len(config['replicate']) == 200, 'incomplete L3 instrument')
        return dict(config, replicate=[], builds={'x1': config['build']})
    if group == 'LK':
        choice = gate.read(path(group, 'draw.json'))
        jobs = {case: config['jobs'][case] for case in choice['cases']}
        require(choice['parent_sha256'] == config['plan_sha256'] and len(jobs) == len(choice['cases']) and
                set(choice['replicate']) <= jobs.keys(), 'changed LK subset')
        return dict(config, jobs=jobs, replicate=choice['replicate'])
    if group != 'ST':
        return config
    jobs = {case: dict(job, forced_gpu=job['timed_gpu']) for case, job in config['jobs'].items()}
    require(all((job['wire'] == 'x4m' and job['forced_gpu'] == 7) or
                (job['wire'] == 'x3s' and 0 <= job['forced_gpu'] < 7) for job in jobs.values()), 'ST-F placement')
    return dict(config, jobs=jobs)


def check(group):
    freeze = path(group, 'release.json')
    output(PTQ, 'check-frozen', freeze)
    receipt = gate.read(freeze)
    jobs, prices = bindings(group)
    config = config_for(group, gate.read(jobs) if group == 'DR' else pool.checked(group))
    for name, expected in receipt['inputs'].items():
        file = ROOT / name
        committed(file)
        require(digest(file) == expected, 'forecast input drift')
    require(receipt['panel'] == group and receipt['decision'] == 'released'
            and receipt['rows'].keys() == config['jobs'].keys() and receipt['replicate'] == config['replicate']
            and receipt['jobs_sha256'] == digest(jobs) and receipt['prices_sha256'] == digest(prices),
            'unregistered jobs')
    proof = gate.read(ROOT.parent / 'publication.json')
    published = proof['snapshot']
    require(published['revision'] == output('git', 'rev-parse', 'HEAD') and published['branch'] == pool.branch(group)
            and published['committed'] == output('git', 'log', '-1', '--no-walk', '--format=%cI', 'HEAD')
            and proof['seal']['branch'] == pool.branch(group) and proof['sha256'] == digest(freeze), 'different publication')
    require(not path(group, 'commitment.json').exists() and not path(group, 'labels.jsonl').exists(), 'already run')
    return config, proof


def stage(group, folder):
    from eval10.release import origin_push
    from eval11.release import chronology
    from eval12 import forecast, release
    from perfwave9.stage import snapshot

    require(not path(group, 'commitment.json').exists() and not path(group, 'labels.jsonl').exists(), 'already run')
    pin = output('git', 'rev-parse', 'HEAD')
    published = origin_push(pool.branch(group), pin)
    freeze = path(group, 'release.json')
    seal = forecast.publication(freeze)
    if group == 'DR':
        from eval12 import drift

        receipt = drift.check(pin)
        sources = [ROOT / name for name in receipt['inputs']]
    else:
        receipt = release.check(group, pin)
        sources = [*pool.files(group), *release.inputs(group)]
    output('git', 'merge-base', '--is-ancestor', seal['revision'], pin)
    require(chronology(seal)[1] <= chronology(published)[1] and all(chronology(witness)[2] <= chronology(seal)[0]
            for witness in receipt['witnesses'].values()), 'seal order')
    files = [*sources, PTQ, LEDGER.with_name('frozen.json'),
             Path(__file__).resolve(), release.edit_file(group), freeze]
    snapshot(folder, pin, list(dict.fromkeys(files)))
    worker.write(folder / 'publication.json', dict(snapshot=published, seal=seal, sha256=digest(freeze)))
    subprocess.run([sys.executable, '-B', '-m', 'eval12.timed', 'check', group, folder], check=True,
                   cwd=folder / ROOT.name, env=dict(os.environ, PYTHONPATH='tools'))
    require(time.time() >= chronology(seal)[1].timestamp() + 60, '60 s clock guard after forecast push')
    print('published snapshot', group, pin, 'seal', seal['revision'], seal['pushed'])


def run(args):
    group = args.mode
    owner, target, stamp = HOLD.read_text().split()
    require(owner == pool.owner(group) and target == group, 'missing evaluator HOLD')
    if pool.sweep(group):
        require(pool.pci() == gate.read(path(group, 'gate.json'))['pci'], 'different physical devices')
    args.timed, args.lane, args.gpus = True, group.lower(), pool.timed_lanes(group)
    config, proof = check(group)
    freeze = path(group, 'release.json')
    require(time.time() >= datetime.fromisoformat(proof['seal']['pushed']).timestamp(), 'pool clock guard')
    if args.step == 'locked':
        if group == 'DR':
            runtime = worker.runtime(config['build'], gate.WORK.parent / pool.BINARIES['x1'])
        else:
            runtime = pool.runtime(config, int(os.environ['PT_GPU']), args.gpus)
        worker.work(args, config, *runtime, freeze=freeze, repeat=group != 'DR')
        return
    require(not LEDGER.exists() and not args.folder.exists(), 'already dispatched')
    for wire, build in config['builds'].items():
        worker.runtime(build, gate.WORK.parent / pool.binary(wire, build))
    jobs, prices = bindings(group)
    identity = dict(publication=proof['snapshot'], seal=proof['seal'], prices=digest(prices), jobs_sha256=digest(jobs))
    command = ['-m', 'eval12.timed', 'locked', group, args.folder]
    marker = args.folder.parent / (group.lower() + '-dispatched.json')
    worker.write(marker, proof)
    try:
        worker.pool(args, config, freeze, command, identity, 'eval12-' + group)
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
