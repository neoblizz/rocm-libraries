#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools python3 -B -m add11.ea_run amend FILE | stage DIR | ea01..ea10 GPUS [locked]."""

import argparse
from datetime import datetime
import os
from pathlib import Path
import subprocess
import time
from types import SimpleNamespace

from add11 import capture
from graph_origami.evidence import ROOT, encode, git, parse, publish, require, sha, verified
from perfwave9 import worker
from perfwave9.worker import LEDGER, POOL, PTQ, digest, output, utc, write


PROGRAM = capture.DATA / 'ea-v1'
FROZEN = ROOT / 'graph/edits/codex-add11-ea-forecast.json'
JOBS = capture.OUT / 'ea-jobs.json'
MODES = [f'ea{index:02d}' for index in range(11)]
METRICS = capture.METRICS + capture.EA
SEAL = '71a64edee4639c528bde82e332cc225dfeefa6e6'
RUNNER = 'tools/add11/ea_run.py'
AMENDMENT = capture.OUT / 'ea-staging.json'


def sources(historical=True):
    paths = [PTQ, POOL, ROOT / 'tools/graph_origami/evidence.py', ROOT / 'tools/perfwave9/worker.py']
    paths.extend(capture.TOOLS / name for name in ('ea-build.sh', 'probe.patch', 'ea_run.py', 'ea_plan.py',
                                                  'ea-transfer.sh', 'capture.py', 'reader.py', 'attribution.py'))
    hashes = {str(path.relative_to(ROOT)): digest(path) for path in paths}
    if historical:
        hashes[RUNNER] = sha(subprocess.check_output(['git', 'show', f'{SEAL}:polymorphic-tensile/{RUNNER}'], cwd=ROOT))
    return hashes


def amendment(record):
    actual = sources(historical=False)
    require(actual == {**record['staged'], RUNNER: actual[RUNNER]}, 'non-runner change')
    return dict(seal=SEAL, forecast_sha256=digest(FROZEN), jobs_sha256=digest(JOBS), staged=actual,
                modes=MODES[1:], reason='A28: provide missing plan_sha256 to the final worker.pool summary')


def check(record):
    output(PTQ, 'check-frozen', AMENDMENT)
    require(parse(AMENDMENT.read_bytes()) == amendment(record), 'unsealed reporting change')


def batches(predictions):
    ordered = sorted(predictions, key=lambda case: sha(('add11:ea:' + case).encode()))
    pilot = {}
    for case in ordered:
        pilot.setdefault(predictions[case]['cell'], case)
    require(len(pilot) == 4 and len(ordered) == 2000, 'incomplete L3')
    rest = [case for case in ordered if case not in pilot.values()]
    return {MODES[0]: list(pilot.values()), **{mode: rest[index::10] for index, mode in enumerate(MODES[1:])}}


def stage(target):
    from perfwave9.stage import snapshot

    pin = git('rev-parse', 'HEAD')
    require(git('ls-remote', '--heads', 'origin', 'pt/codex-add11').split() == [pin, 'refs/heads/pt/codex-add11'],
            'not the published tip')
    output(PTQ, 'check-frozen', FROZEN)
    record = parse(verified(FROZEN, pin))
    check(record)
    require(record['staged'] == sources() and record['jobs_sha256'] == digest(JOBS), 'changed A24 inputs')
    snapshot(target, pin, [FROZEN, JOBS, AMENDMENT, LEDGER.with_name('frozen.json'),
                           *(ROOT / name for name in record['staged'])])
    print('snapshot', pin, digest(FROZEN), flush=True)


def inputs(mode):
    output(PTQ, 'check-frozen', FROZEN)
    record = parse(FROZEN.read_bytes())
    check(record)
    require(mode in MODES[1:] and record['metrics'] == METRICS and record['jobs_sha256'] == digest(JOBS),
            'different A24 runner, jobs or counters')
    for path in [JOBS, *(ROOT / name for name in record['staged'])]:
        worker.committed(path)
    for name, expected in record['binaries'].items():
        require(digest(PROGRAM / name) == expected, 'different instrumentation')
    data = parse(JOBS.read_bytes())
    forecasts = record['predicted_delta']
    selected = batches(forecasts)[mode]
    require(data['jobs'].keys() == forecasts.keys() and all(forecasts[case]['chunk'] == mode for case in selected),
            'different census')
    data['jobs'] = {case: data['jobs'][case] for case in selected}
    return data, datetime.fromisoformat(record['cutoff']).timestamp()


def unlocked(gpus, cutoff):
    require(gpus == [0, 1, 2, 3] and not capture.HOLD.exists() and time.time() + 150 < cutoff,
            'assigned lanes, HOLD or cutoff')


def locked(mode, gpus):
    gpu = int(os.environ['PT_GPU'])
    data, cutoff = inputs(mode)
    starts = [event for event in map(parse, LEDGER.read_bytes().splitlines()) if
              event['kind'] == 'timed-start' and event['gpu'] == str(gpu)]
    require(gpu in gpus and os.environ['HIP_VISIBLE_DEVICES'] == str(gpu) and len(starts) == 1 and
            starts[0]['commit'] == git('rev-parse', 'HEAD') and starts[0]['sha256'] == digest(FROZEN), 'ptq guard')
    folder = capture.RESULT
    cutoff = min(cutoff, datetime.fromisoformat(parse((folder / 'start.json').read_bytes())['started']).timestamp() + 550)
    env, _ = worker.runtime(data['build'], PROGRAM)
    env.update(PT_GPU=str(gpu), HIP_VISIBLE_DEVICES=str(gpu), PT_PERFWAVE_BUS=worker.buses()[gpu],
               PT_PERFWAVE_FROZEN=digest(FROZEN))
    worker.empty(gpu)
    unlocked(gpus, cutoff)
    write(folder / f'ready{gpu}.json', dict(time=utc()))
    limit = time.monotonic() + 60
    while not (folder / 'release.json').exists():
        require(time.monotonic() < limit and not (folder / 'failed').exists(), 'release barrier')
        time.sleep(.1)
    unlocked(gpus, cutoff)
    capture.PROGRAM = PROGRAM
    capture.collect(gpu, 'launch', env)
    capture.collect(gpu, 'copy', env)
    shard = worker.partition(data['jobs'], gpus)[gpu]
    for release in sorted(shard):
        for case in shard[release]:
            require(time.time() + 55 < cutoff and not (folder / 'failed').exists(), 'cutoff or peer failure')
            capture.collect(gpu, case, env, data['jobs'][case])
    write(folder / f'done{gpu}.json', dict(time=utc(), meta=worker.meta()))


def run(mode, gpus):
    require(not LEDGER.exists() and not capture.RESULT.exists(), 'stale stage')
    data, cutoff = inputs(mode)
    data['plan_sha256'] = digest(JOBS)
    unlocked(gpus, cutoff)
    args = SimpleNamespace(gpus=gpus, folder=capture.RESULT, timed=True, lane='add11', mode=mode)
    identity = dict(rocm=Path('/opt/rocm/.info/version').read_text().strip(), hold=False)
    worker.pool(args, data, FROZEN, ['-m', 'add11.ea_run', mode, ','.join(map(str, gpus)), 'locked'], identity,
                'add11-' + mode)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=['stage', 'amend', *MODES[1:]])
    parser.add_argument('target')
    parser.add_argument('locked', nargs='?', choices=['locked'])
    args = parser.parse_args()
    if args.mode == 'amend':
        require(Path(args.target).resolve() == AMENDMENT, 'not the staging receipt')
        publish(AMENDMENT, encode(amendment(parse(verified(FROZEN, SEAL)))), True)
    elif args.mode == 'stage':
        stage(Path(args.target))
    elif args.locked:
        try:
            locked(args.mode, list(map(int, args.target.split(','))))
        except Exception:
            (capture.RESULT / 'failed').touch()
            raise
    else:
        run(args.mode, list(map(int, args.target.split(','))))
