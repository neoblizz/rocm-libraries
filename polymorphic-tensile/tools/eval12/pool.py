#!/usr/bin/env python3
"""Usage: python3 -B -m eval12.pool stage|run|audit SG DIR [--write]. Full untimed identity gate."""

import argparse
import os
from pathlib import Path

from eval10 import gate
from perfwave9 import worker
from perfwave9.worker import ROOT, committed, digest, output, require


OWN = 'origin/pt/codex-eval12'
GPUS = [4, 5, 6, 7]
HOLD = Path.home() / 'pt-locks/pool/HOLD'
OUT = ROOT / 'graph/eval12'
BINARIES = dict(x1='codex-cover11/abi1', x3s='codex-xcov11/abi3s', x4m='codex-tcov11/abi4m',
                x3f='codex-xcov11/abi3f', sk11='codex-sk11/probe')


def path(group, suffix):
    return OUT / (group.lower() + '-' + suffix)


def files(group):
    packets = 'packets.json' if group == 'K2' else 'packets.tsv'
    return [worker.POOL, Path(worker.__file__).resolve(), Path(gate.__file__).resolve(), Path(__file__).resolve(),
            ROOT / 'tools/eval12/transfer.sh', *(path(group, name) for name in
            ('screen.json', 'plan.json', 'jobs.json', packets, 'kernels.json'))]


def checked(group):
    for file in files(group):
        committed(file)
    plan = gate.read(path(group, 'plan.json'))
    config = gate.read(path(group, 'jobs.json'))
    packets = path(group, 'packets.json' if group == 'K2' else 'packets.tsv')
    require(plan['cohort'] == group and config['plan_sha256'] == digest(path(group, 'plan.json'))
            and plan['kernels_sha256'] == digest(path(group, 'kernels.json'))
            and config['packets_sha256'] == plan['packets_sha256'] == digest(packets)
            and plan['screen_sha256'] == digest(path(group, 'screen.json'))
            and plan['replicate'] == config['replicate'], 'incomplete registration')
    require(len(plan['rows']) == len(config['jobs']) and {row['id'] for row in plan['rows']} == config['jobs'].keys()
            and set(plan['extensions']) == config['builds'].keys() == {item['wire'] for item in config['jobs'].values()}
            and (config['blocks'], config['warm'], config['hot']) == (8, 4, 48), 'changed panel or protocol')
    return config


def runtime(config, gpu, lanes):
    shard = worker.partition(config['jobs'], lanes)[gpu]
    wires = {config['jobs'][case]['wire'] for cases in shard.values() for case in cases}
    require(len(wires) == 1, 'mixed or empty ABI on a lane')
    wire, = wires
    return worker.runtime(config['builds'][wire], gate.WORK.parent / BINARIES[wire])


def stage(group, folder):
    from perfwave9.stage import snapshot

    pin = output('git', 'rev-parse', 'HEAD')
    output('git', 'merge-base', '--is-ancestor', pin, OWN)
    checked(group)
    snapshot(folder, pin, files(group))
    print('blind snapshot', pin, digest(path(group, 'jobs.json')))


def run(group, folder, locked):
    require(not HOLD.exists(), 'pool under HOLD')
    config = checked(group)
    if locked:
        gpu = int(os.environ['PT_GPU'])
        gate.run_shard(folder, group, GPUS, config['jobs'], *runtime(config, gpu, GPUS))
    else:
        for wire, build in config['builds'].items():
            worker.runtime(build, gate.WORK.parent / BINARIES[wire])
        gate.run_blind(folder, digest(path(group, 'jobs.json')), GPUS,
                       ['-m', 'eval12.pool', 'locked', group, folder])


def audit(group, folder, write):
    from eval10.timed import blob
    from graph_origami.evidence import sha
    from perfwave9.panel import compact, save

    jobs = path(group, 'jobs.json')
    proof = gate.audit_blind(folder, digest(jobs), GPUS, jobs)
    pin = proof['run']['commit']
    proof['schema'] = 'eval12/blind/1'
    proof['snapshot'] = {str(item.relative_to(ROOT)): sha(blob(pin, item.relative_to(ROOT.parent)))
                         for item in files(group)}
    for row in proof['rows'].values():
        require(not row['failed'] and not row['pairs'] and row['gates'].keys() == {'S', 'T'}
                and all(len(patterns) == 4 and all(len(check) == 2 and check[0] == 8 for check in patterns)
                        for patterns in row['gates'].values()), 'missing or failed four-pattern gate')
        if group == 'K2':
            require(row['gates']['S'][0] == row['gates']['T'][0], 'SK3 first-pattern mismatch')
    raw = compact(proof)
    require(len(raw) < 5_000_000 and not proof['replicates'], 'oversized or repeated gate')
    save(path(group, 'gate.json'), raw, write)
    print(group, sha(raw), len(proof['rows']), len(proof['batches']), proof['device'])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('step', choices=['stage', 'run', 'locked', 'audit'])
    parser.add_argument('group', choices=['SG', 'ST', 'LK', 'K2', 'FB'])
    parser.add_argument('folder', type=Path)
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    os.environ['PATH'] = '/opt/rocm/bin:' + os.environ['PATH']
    if args.step == 'stage':
        stage(args.group, args.folder.resolve())
    elif args.step == 'audit':
        audit(args.group, args.folder, args.write)
    else:
        run(args.group, args.folder.resolve(), args.step == 'locked')
