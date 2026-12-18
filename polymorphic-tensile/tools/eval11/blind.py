#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools python3 -B -m eval11.blind stage|run|audit A DIR [--write]"""

import argparse
import os
from pathlib import Path

from eval10 import gate
from perfwave9 import worker
from perfwave9.worker import ROOT, committed, digest, output, require


GPUS = [4, 5]
OWN = 'origin/pt/codex-eval11'
HOLD = Path.home() / 'pt-locks/pool/HOLD'
OUT = ROOT / 'graph/eval11'
PROBES = {'L3': 'abi1', 'L4': 'abi1', 'L5': 'abi2v', 'L6': 'abi2i', 'L7': 'abi2g', 'L8': 'abi3f', 'L9': 'abi3s',
          'L11': 'abi1'}
BUILDERS = {'L8': 'codex-xcov11', 'L9': 'codex-xcov11', 'L11': 'codex-tcov11'}


def path(group, artifact):
    return OUT / f'{group.lower()}-{artifact}'


def binary(group):
    if group == 'A':
        return gate.WORK / 'l-src'
    if group in PROBES:
        return gate.WORK.parent / BUILDERS.get(group, 'codex-cover11') / PROBES[group]
    raise ValueError('no typed probe registered')


def files(group):
    return [worker.POOL, Path(worker.__file__).resolve(), Path(gate.__file__).resolve(), Path(__file__).resolve(),
            *(path(group, name) for name in ('plan.json', 'packets.tsv', 'jobs.json'))]


def checked(group):
    for source in files(group):
        committed(source)
    manifest = path(group, 'jobs.json')
    config = gate.read(manifest)
    plan = gate.read(path(group, 'plan.json'))
    require(group == 'A' or group in PROBES and plan['abi'] == PROBES[group], 'wrong panel ABI')
    require(config['plan_sha256'] == digest(path(group, 'plan.json')) and group == plan['cohort']
            and config['build']['packets_sha256'] == digest(path(group, 'packets.tsv'))
            and config['jobs'].keys() == {row['id'] for row in plan['rows']}
            and config['replicate'] == plan['replicate'], 'unbound panel')
    return config, digest(manifest)


def stage(group, folder):
    from perfwave9.stage import snapshot

    pin = output('git', 'rev-parse', 'HEAD')
    output('git', 'merge-base', '--is-ancestor', pin, OWN)
    config, signature = checked(group)
    output('git', 'merge-base', '--is-ancestor', config['registration'], pin)
    snapshot(folder, pin, files(group))
    print('blind snapshot', pin, signature)


def run(group, folder, locked):
    require(not HOLD.exists(), 'pool reserved for an exclusive suite')
    config, signature = checked(group)
    runtime = worker.runtime(config['build'], binary(group))
    if locked:
        gate.run_shard(folder, group, GPUS, config['jobs'], *runtime)
    else:
        gate.run_blind(folder, signature, GPUS, ['-m', 'eval11.blind', 'locked', group, folder])


def audit(group, folder, write):
    from eval10.timed import blob
    from graph_origami.evidence import sha, verified
    from perfwave9.panel import compact, save

    jobs = path(group, 'jobs.json')
    result = gate.audit_blind(folder, digest(jobs), GPUS, jobs)
    result['schema'] = 'eval11/blind/1'
    pin = result['run']['commit']
    result['snapshot'] = {str(file.relative_to(ROOT)): sha(verified(file, pin) if file.parent == OUT else
                          blob(pin, file.relative_to(ROOT.parent))) for file in files(group)}
    raw = compact(result)
    require(len(raw) < 5_000_000, 'oversized blind evidence')
    save(path(group, 'gate.json'), raw, write)
    print(group, sha(raw), len(result['rows']), len(result['batches']), result['device'])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('step', choices=['stage', 'run', 'locked', 'audit'])
    parser.add_argument('group')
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
