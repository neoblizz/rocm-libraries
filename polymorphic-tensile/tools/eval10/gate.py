#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools python3 -B -m eval10.gate stage|run|audit NEW_DIR [--panel E|F|G|L|L2] [--write]"""

import argparse
from collections import Counter
import json
import os
from pathlib import Path
import subprocess
import sys
import time
from types import SimpleNamespace

from perfwave9 import worker
from perfwave9.worker import POOL, ROOT, committed, digest, distinct, output, partition, require, write


WORK = Path.home() / 'pt-data/codex-eval10'
OUT = ROOT / 'graph/eval10'
JOBS = OUT / 'e-jobs.json'
HASH = 'a54e0dedbfa9f60ebf6b8c978f6d027315e6c13bea77180b70909c42a6ece885'
GATE = OUT / 'e-gate.json'
GPUS = list(range(8))
PANELS = {'E': (HASH, GPUS, WORK),
          'F': ('9d553e4dfc5507de51961b3ac40fec889ee3f66c1a783d4747da2e6f6f96785f', [6, 7], WORK / 'f-src'),
          'G': ('93371e3ccaa2920a74ff1900240d78e4ac15f53845fabe4b98576d49904ab89a', GPUS, WORK),
          'L': ('d5e8747f960bcdba2658ea93ac66d71b11b1f4f2d43db02f994ff69a2badb813', GPUS, WORK / 'l-src'),
          'L2': ('2bf1165a7d14a96855792cc8d349840fec8b80bf1bbe25e3d5b0b670a19194ad', GPUS, WORK / 'l-src')}


def files(group):
    return [OUT / (group.lower() + '-jobs.json'), POOL, Path(worker.__file__).resolve(), Path(__file__).resolve()]


def stage(folder, group):
    from perfwave9.stage import snapshot

    pin = output('git', 'rev-parse', 'HEAD')
    output('git', 'merge-base', '--is-ancestor', pin, 'origin/pt/codex-eval10')
    snapshot(folder, pin, files(group))
    print('blind snapshot', pin)


def read(path):
    return json.loads(path.read_bytes(), object_pairs_hook=distinct)


def admitted(group):
    expected, _, root = PANELS[group]
    paths = files(group)
    for path in paths:
        committed(path)
    require(digest(paths[0]) == expected, 'unregistered jobs')
    data = read(paths[0])
    env, binary = worker.runtime(data['build'], root)
    return data['jobs'], env, binary


def metadata():
    info = worker.meta()
    return {key: info[key] for key in ('sku', 'skus', 'power_cap_w', 'clocks')}


def barrier(folder, gpu, gpus=GPUS):
    (folder / f'ready{gpu}').touch(exist_ok=False)
    for attempt in range(900):
        if all((folder / f'ready{device}').is_file() for device in gpus):
            return
        if (folder / 'abort').exists():
            break
        time.sleep(0.1)
    raise ValueError('not all GPUs ready')


def locked(folder, group):
    _, gpus, _ = PANELS[group]
    run_shard(folder, group, gpus, *admitted(group))


def run_shard(folder, group, gpus, jobs, env, binary):
    gpu = int(os.environ['PT_GPU'])
    require(gpu in gpus and os.environ['HIP_VISIBLE_DEVICES'] == str(gpu), 'GPU pin')
    env.update(PT_GPU=str(gpu), HIP_VISIBLE_DEVICES=str(gpu), PT_PERFWAVE_BUS=worker.buses()[gpu])
    try:
        worker.empty(gpu)
    except Exception:
        (folder / 'abort').touch()
        raise
    barrier(folder, gpu, gpus)
    shard = partition(jobs, gpus)[gpu]
    args = SimpleNamespace(timed=False, lane=group.lower(), folder=folder)
    index = 0
    for release, cases in sorted(shard.items()):
        for offset in range(0, len(cases), 16):
            subset = cases[offset:offset + 16]
            rest = worker.batch(args, env, binary, jobs, gpu, release, subset, index, blind=True)
            require(not rest and not read(folder / f'gpu{gpu}-{index:04}.json')['returncode'], 'probe refusal')
            index += 1
    write(folder / f'exit{gpu}.json', dict(gpu=gpu, batches=index, kfd_idle=True))


def run(folder, group):
    expected, gpus, _ = PANELS[group]
    admitted(group)
    run_blind(folder, expected, gpus, ['-m', 'eval10.gate', 'locked', folder, '--panel', group])


def run_blind(folder, expected, gpus, command):
    require(set(gpus) <= set(map(int, output(POOL, 'gpus').split())), 'requested devices not free')
    folder.mkdir()
    start = dict(commit=output('git', 'rev-parse', 'HEAD'), jobs_sha256=expected, before=metadata())
    tasks = [subprocess.Popen([POOL, 'run', str(gpu), sys.executable, '-B', *command], cwd=ROOT,
                              env=dict(os.environ, PYTHONPATH='tools')) for gpu in gpus]
    codes = [task.wait() for task in tasks]
    write(folder / 'run.json', dict(**start, codes=codes, after=metadata()))
    require(not any(codes), 'gate worker failed')
    print('blind workers passed', codes)


def transcripts(folder, jobs, selected=(), *, timed=False, gpus=GPUS):
    from graph_origami.evidence import sha
    from perfwave9.trace import validate

    shards = partition(jobs, gpus)
    repeats = {gpu: worker.repeat_shard(shard, set(selected)) for gpu, shard in shards.items()}
    rows, replicas, batches, counts, devices = {}, {}, {}, Counter(), set()
    paths = sorted(folder.glob('gpu*-*.json'))
    for suffix in ('out', 'err'):
        require({path.with_suffix('.' + suffix) for path in paths} == set(folder.glob('gpu*-*.' + suffix)),
                'incomplete transcript set')
    for path in paths:
        batch = read(path)
        gpu, cases, repeat = (batch[key] for key in ('gpu', 'cases', 'replicate'))
        require(isinstance(repeat, bool) and (not repeat or timed) and gpu in gpus and cases
                and path.stem == f'gpu{gpu}-{counts[gpu]:04}', 'wrong GPU or batch order')
        pending = (repeats if repeat else shards)[gpu][batch['release']]
        require(cases == pending[:len(cases)] == batch['attempted'] == batch['completed']
                and batch['returncode'] == 0, 'missing case or rejected batch')
        del pending[:len(cases)]
        counts[gpu] += 1
        raw = path.with_suffix('.out').read_bytes()
        require(not path.with_suffix('.err').read_bytes() and batch['stderr_sha256'] == sha(b'')
                and sha(raw) == batch['stdout_sha256'], 'transcript mismatch')
        lines = iter(raw.decode().splitlines())
        device = next(lines)
        require(device.startswith('DEVICE gfx942 304 ') and len(device.split()) == 6, 'wrong device')
        devices.add(device)
        detail = batches[path.stem] = dict(stdout=sha(raw), sha256=digest(path))
        if timed:
            detail.update(started=batch['started'], finished=batch['finished'], replicate=repeat)
        else:
            require('started' not in batch and 'finished' not in batch, 'timestamps in blind batch')
        for case in cases:
            value = validate(lines, jobs[case], timed)
            target = replicas if repeat else rows
            require(case not in target and not value['failed'] and set(value['gates']) == {'S', 'T'}
                    and set(value['pairs']) == ({'ST'} if timed else set()), 'gate or contrast mismatch')
            if timed:
                value['batch'] = path.stem
            target[case] = dict(gpu=gpu, **value)
        require(next(lines, None) is None, 'unplanned output')
    require(len(devices) == 1 and rows.keys() == jobs.keys() and replicas.keys() == set(selected)
            and all(read(folder / f'exit{gpu}.json')['batches'] == counts[gpu] > 0 for gpu in gpus),
            'incomplete device coverage')
    return dict(device=devices.pop(), rows=rows, replicates=replicas, batches=batches), counts


def audit(folder, group='E'):
    expected, gpus, _ = PANELS[group]
    return audit_blind(folder, expected, gpus, files(group)[0])


def audit_blind(folder, expected, gpus, jobs):
    from graph_origami.evidence import verified
    from perfwave9.trace import metadata as validate_metadata

    run = read(folder / 'run.json')
    require(not (folder / 'abort').exists() and all((folder / f'ready{gpu}').is_file() for gpu in gpus),
            'missing all-device admission')
    validate_metadata([run['before'], run['after']])
    require(run['codes'] == [0] * len(gpus) and run['jobs_sha256'] == digest(jobs) == expected, 'wrong gate')
    verified(jobs, run['commit'])
    result, counts = transcripts(folder, read(jobs)['jobs'], gpus=gpus)
    for gpu in gpus:
        require(read(folder / f'exit{gpu}.json') == dict(gpu=gpu, batches=counts[gpu], kfd_idle=True),
                'worker did not attest idle preflight')
    return dict(schema='eval10/blind/1', run=run, **result)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('step', choices=['stage', 'run', 'locked', 'audit'])
    parser.add_argument('folder', type=Path)
    parser.add_argument('--panel', choices=PANELS, default='E')
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    os.environ['PATH'] = '/opt/rocm/bin:' + os.environ['PATH']
    if args.step == 'audit':
        from perfwave9.panel import compact, save

        result = audit(args.folder, args.panel)
        dest = OUT / (args.panel.lower() + '-gate.json')
        save(dest, compact(result), args.write)
        print(digest(dest), len(result['rows']), result['device'])
    else:
        {'stage': stage, 'run': run, 'locked': locked}[args.step](args.folder.resolve(), args.panel)
