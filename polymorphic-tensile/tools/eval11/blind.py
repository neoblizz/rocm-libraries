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
STREAM_PIN = 'f647b5253a4e47a940835ac2764d98c2580621f4'
STREAM_JOBS = 'be4c757b958e04f158fc0033ee8e045788eaca94e200db77e14f17f5ba75d837'
PROBES = {'L3': 'abi1', 'L4': 'abi1', 'L5': 'abi2v', 'L6': 'abi2i', 'L7': 'abi2g', 'L8': 'abi3f', 'L9': 'abi3s',
          'L11': 'abi1', 'L12': 'abi4m', 'L13': 'abi4m', 'L14': 'abi4p', 'L15': 'probe'}
BUILDERS = {'L8': 'codex-xcov11', 'L9': 'codex-xcov11', 'L11': 'codex-tcov11', 'L12': 'codex-tcov11',
            'L13': 'codex-tcov11', 'L14': 'codex-tcov11', 'L15': 'codex-sk11'}


def path(group, artifact):
    return OUT / f'{group.lower()}-{artifact}'


def binary(group):
    if group == 'A':
        return gate.WORK / 'l-src'
    if group in PROBES:
        return gate.WORK.parent / BUILDERS.get(group, 'codex-cover11') / PROBES[group]
    raise ValueError('no typed probe registered')


def files(group):
    bindings = ('packets.json', 'screen.json') if group == 'L15' else ('packets.tsv',)
    return [worker.POOL, Path(worker.__file__).resolve(), Path(gate.__file__).resolve(), Path(__file__).resolve(),
            *(path(group, name) for name in ('plan.json', *bindings, 'jobs.json'))]


def registration(group, config):
    return STREAM_PIN if group == 'L15' else config['registration']


def checked(group):
    for source in files(group):
        committed(source)
    manifest = path(group, 'jobs.json')
    config = gate.read(manifest)
    plan = gate.read(path(group, 'plan.json'))
    if group == 'L15':
        require(digest(manifest) == STREAM_JOBS and config['build']['probe_inputs'] is True
                and plan['screen_sha256'] == digest(path(group, 'screen.json'))
                and plan['packets_sha256'] == config['packets_sha256'] == digest(path(group, 'packets.json')),
                'wrong K6 registration')
    else:
        require(group == 'A' or group in PROBES and plan['abi'] == PROBES[group], 'wrong panel ABI')
        require(config['build']['packets_sha256'] == digest(path(group, 'packets.tsv')), 'unbound packets')
    require(config['plan_sha256'] == digest(path(group, 'plan.json')) and group == plan['cohort']
            and config['jobs'].keys() == {row['id'] for row in plan['rows']}
            and config['replicate'] == plan['replicate'], 'unbound panel')
    return config, digest(manifest)


def stage(group, folder):
    from perfwave9.stage import snapshot

    pin = output('git', 'rev-parse', 'HEAD')
    output('git', 'merge-base', '--is-ancestor', pin, OWN)
    config, signature = checked(group)
    output('git', 'merge-base', '--is-ancestor', registration(group, config), pin)
    snapshot(folder, pin, files(group))
    print('blind snapshot', pin, signature)


def half(jobs, part):
    require(part in (0, 1), 'unknown gate chunk')
    return {case: jobs[case] for case in sorted(jobs)[part::2]}


def run(group, folder, locked, part=None):
    require(not HOLD.exists(), 'pool reserved for an exclusive suite')
    config, signature = checked(group)
    require(part is None or group == 'L8' and folder.name == f'part{part}', 'wrong chunked gate')
    runtime = worker.runtime(config['build'], binary(group))
    if locked:
        tasks = config['jobs'] if part is None else half(config['jobs'], part)
        gate.run_shard(folder, group, GPUS, tasks, *runtime)
    else:
        extra = [] if part is None else ['--part', str(part)]
        gate.run_blind(folder, signature, GPUS, ['-m', 'eval11.blind', 'locked', group, folder, *extra])


def segmented(folder, jobs):
    from graph_origami.evidence import verified
    from perfwave9.trace import metadata

    tasks = gate.read(jobs)['jobs']
    require({entry.name for entry in folder.iterdir()} == {'part0', 'part1'}, 'missing or extra gate chunk')
    rows, batches, runs, devices = {}, {}, [], set()
    for part in (0, 1):
        chunk = folder / f'part{part}'
        run = gate.read(chunk / 'run.json')
        require(not (chunk / 'abort').exists() and all((chunk / f'ready{gpu}').is_file() for gpu in GPUS)
                and run['codes'] == [0, 0] and run['jobs_sha256'] == digest(jobs), 'failed chunk admission')
        verified(jobs, run['commit'])
        metadata([run['before'], run['after']])
        result, counts = gate.transcripts(chunk, half(tasks, part), gpus=GPUS)
        for gpu in GPUS:
            require(gate.read(chunk / f'exit{gpu}.json') == dict(gpu=gpu, batches=counts[gpu], kfd_idle=True),
                    'missing chunk exit')
        require(not result['replicates'] and rows.keys().isdisjoint(result['rows']), 'reused gate case')
        rows.update(result['rows'])
        batches.update({f'part{part}/{name}': item for name, item in result['batches'].items()})
        runs.append(run)
        devices.add(result['device'])
    require(len(devices) == 1 and runs[0]['commit'] == runs[1]['commit'] and rows.keys() == tasks.keys(),
            'incomplete or mixed gate chunks')
    return dict(run=dict(runs[0], after=runs[1]['after'], chunks=runs), device=devices.pop(), rows=rows,
                batches=batches, replicates={})


def stream_gate(result, jobs):
    require(result['run']['codes'] == [0, 0] and result['run']['jobs_sha256'] == STREAM_JOBS
            and result['device'].startswith('DEVICE gfx942 304 ') and not result['replicates']
            and result['rows'].keys() == jobs.keys() and len(jobs) == 256, 'incomplete L15 admission')
    for item in result['rows'].values():
        arms = item['gates']
        require(not item['failed'] and not item['pairs'] and arms.keys() == {'S', 'T'} and
                all(len(checks) == 4 and all(len(check) == 2 and check[0] == 8 for check in checks)
                    for checks in arms.values()) and arms['S'][0] == arms['T'][0], 'L15 output gate failure')


def audit(group, folder, write):
    from eval10.timed import blob
    from graph_origami.evidence import sha, verified
    from perfwave9.panel import compact, save

    jobs = path(group, 'jobs.json')
    result = (segmented(folder, jobs) if group == 'L8' and (folder / 'part0').exists()
              else gate.audit_blind(folder, digest(jobs), GPUS, jobs))
    if group == 'L15':
        stream_gate(result, gate.read(jobs)['jobs'])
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
    parser.add_argument('--part', type=int, choices=(0, 1))
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    os.environ['PATH'] = '/opt/rocm/bin:' + os.environ['PATH']
    if args.step == 'stage':
        stage(args.group, args.folder.resolve())
    elif args.step == 'audit':
        audit(args.group, args.folder, args.write)
    else:
        run(args.group, args.folder.resolve(), args.step == 'locked', args.part)
