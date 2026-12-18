#!/usr/bin/env python3
"""Usage: via tools/attr11/queue.sh; stage DIR or PANEL-PASS-LOW-HIGH GPUS [locked]."""

import argparse
from datetime import datetime
import fcntl
import os
from pathlib import Path
import time
from types import SimpleNamespace

from add11 import capture, p4_run
from attr11.common import DATA, FROZEN, LIMIT, METRICS, PANELS, PROGRAM, staged, subset
from ga3_10 import clock_run
from graph_origami.evidence import ROOT, git, parse, require, sha, verified
from perfwave9 import worker
from perfwave9.worker import LEDGER, PTQ, digest, output, utc, write


RESULT = capture.RESULT
SEAL = ROOT / 'graph/attr11/ledger-read.json'
RUNNER = 'tools/attr11/run.py'


def validate(plan):
    output(PTQ, 'check-frozen', SEAL)
    record = parse(SEAL.read_bytes())
    require(staged() == {**plan['staged'], RUNNER: record['runner']} and digest(FROZEN) == record['forecast']
            and record['prior'] == plan['staged'][RUNNER], 'different runner amendment')


def stage(target):
    from perfwave9.stage import snapshot

    pin = git('rev-parse', 'HEAD')
    require(git('ls-remote', '--heads', 'origin', 'pt/codex-attr11').split() ==
            [pin, 'refs/heads/pt/codex-attr11'], 'unpublished acquisition pin')
    output(PTQ, 'check-frozen', FROZEN)
    plan = parse(verified(FROZEN, pin))
    validate(plan)
    for panel in PANELS:
        record = plan['predicted_delta'][panel]
        require(sha(verified(record['path'], pin)) == record['sha256']
                and digest(DATA / f'{panel}-jobs.json') == record['jobs_sha256'], 'changed inputs')
    snapshot(target, pin, [FROZEN, SEAL, LEDGER.with_name('frozen.json'), *(ROOT / name for name in staged())])
    print('pushed snapshot', pin, digest(FROZEN))


def inputs(mode):
    output(PTQ, 'check-frozen', FROZEN)
    plan = parse(FROZEN.read_bytes())
    panel, kind, *_ = mode.split('-')
    validate(plan)
    require(METRICS == plan['metrics']
            and sha(clock_run.SCHEMA.encode()) == plan['definitions'], 'counter or runner drift')
    for name in plan['staged']:
        worker.committed(ROOT / name)
    for name, expected in plan['peers'].items():
        require(digest(PROGRAM / 'peer' / name) == expected, 'peer drift')
    for name, expected in plan['binaries'].items():
        require(digest(PROGRAM / name) == expected, 'profiling stack drift')
    raw = (DATA / f'{panel}-jobs.json').read_bytes()
    require(sha(raw) == plan['predicted_delta'][panel]['jobs_sha256'], 'jobs drift')
    data = parse(raw)
    data.update(jobs=subset(data, mode), plan_sha256=sha(raw))
    program = PROGRAM / data['abi']
    for name in ('instrument', 'control'):
        require(digest(program / name) == plan['binaries'][name], 'different control')
    return data, kind, program


def available(deadline, margin):
    require(not capture.HOLD.exists() and not (RESULT / 'failed').exists()
            and time.time() + margin < deadline, 'HOLD, failure or cutoff')


def locked(mode, gpus):
    gpu = int(os.environ['PT_GPU'])
    data, kind, program = inputs(mode)
    with LEDGER.open('rb') as stream:
        fcntl.flock(stream, fcntl.LOCK_SH)
        starts = [event for event in map(parse, stream) if event['kind'] == 'timed-start' and event['gpu'] == str(gpu)]
    require(gpu in gpus and os.environ['HIP_VISIBLE_DEVICES'] == str(gpu) and len(starts) == 1
            and starts[0]['commit'] == git('rev-parse', 'HEAD') and starts[0]['sha256'] == digest(FROZEN), 'ptq guard')
    begin = parse((RESULT / 'start.json').read_bytes())['started']
    deadline = datetime.fromisoformat(begin).timestamp() + 282
    env, _ = worker.runtime(data['build'], program)
    bus = worker.buses()[gpu]
    env.update(PT_GPU=str(gpu), HIP_VISIBLE_DEVICES=str(gpu), PT_PERFWAVE_BUS=bus, PT_SPLIT8_BUS=bus,
               PT_PERFWAVE_FROZEN=digest(FROZEN))
    worker.empty(gpu)
    available(deadline, 100)
    if kind == 'C' and gpu == gpus[0]:
        with (RESULT / 'pmc.yaml').open('x') as stream:
            stream.write(clock_run.SCHEMA)
    write(RESULT / f'ready{gpu}.json', dict(time=utc()))
    until = time.monotonic() + 60
    while not (RESULT / 'release.json').exists():
        require(time.monotonic() < until and not (RESULT / 'failed').exists(), 'release barrier')
        time.sleep(.1)
    available(deadline, 100)
    if kind == 'C':
        require((RESULT / 'pmc.yaml').read_text() == clock_run.SCHEMA, 'changed clock definitions')
        p4_run.collect('ramp', gpu, program, 'control', env)
    else:
        capture.PROGRAM = program
        capture.METRICS, capture.EA = METRICS[kind], []
        capture.collect(gpu, 'launch', env)
        capture.collect(gpu, 'copy', env)
    shard = worker.partition(data['jobs'], gpus)[gpu]
    for release in sorted(shard):
        for case in shard[release]:
            require(time.time() + (80 if kind == 'C' else 50) < deadline and not (RESULT / 'failed').exists(),
                    'worker cutoff or peer failure')
            if kind == 'C':
                p4_run.collect('ramp', gpu, program, case, env, data['jobs'][case])
            else:
                capture.collect(gpu, case, env, data['jobs'][case])
    write(RESULT / f'done{gpu}.json', dict(time=utc(), meta=worker.meta()))


def run(mode, gpus):
    require(not LEDGER.exists() and not RESULT.exists() and gpus and len(set(gpus)) == len(gpus)
            and set(gpus) <= set(range(8)), 'stale run or invalid GPUs')
    data, _, _ = inputs(mode)
    require(len(data['jobs']) <= LIMIT * len(gpus) and not capture.HOLD.exists(), 'HOLD or oversized chunk')
    args = SimpleNamespace(gpus=gpus, folder=RESULT, timed=True, lane='add11', mode=mode)
    identity = dict(rocm=Path('/opt/rocm/.info/version').read_text().strip(), hold=False, experiment='attr11',
                    jobs_sha256=data['plan_sha256'])
    worker.pool(args, data, FROZEN, ['-m', 'attr11.run', mode, ','.join(map(str, gpus)), 'locked'], identity,
                'attr11-' + mode)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode')
    parser.add_argument('target')
    parser.add_argument('locked', nargs='?', choices=['locked'])
    args = parser.parse_args()
    if args.mode == 'stage':
        stage(Path(args.target))
    elif args.locked:
        try:
            locked(args.mode, list(map(int, args.target.split(','))))
        except Exception:
            (RESULT / 'failed').touch()
            raise
    else:
        run(args.mode, list(map(int, args.target.split(','))))
