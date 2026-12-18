#!/usr/bin/env python3
"""Usage: python3 -B -m add11.p4_run read|write|ramp stage DIR | pool GPUS [locked]."""

import argparse
from datetime import datetime
import gzip
import os
from pathlib import Path
import shutil
import subprocess
import time
from types import SimpleNamespace

from add11.capture import DATA, HOLD, OUT, PROGRAM, RESULT, TOOLS
from ga3_10 import clock_run
from graph_origami.evidence import ROOT, git, parse, require, sha, verified
from perfwave9 import worker
from perfwave9.worker import LEDGER, POOL, PTQ, digest, output, utc, write


RAMP = DATA / 'ramp-v1'
MODES = {'read': 'dram', 'write': 'dram', 'ramp': 'ramp'}
METRICS = {'read': ['SQ_WAVES_sum', 'TCC_EA0_RDREQ_sum', 'TCC_BUBBLE_sum', 'TCC_EA0_RDREQ_32B_sum',
                    'TCC_EA0_RDREQ_DRAM_sum'],
           'write': ['SQ_WAVES_sum', 'TCC_EA0_WRREQ_sum', 'TCC_EA0_WRREQ_64B_sum', 'TCC_EA0_WRREQ_DRAM_sum'],
           'ramp': list(clock_run.METRICS)}


def paths(label):
    return ROOT / f'graph/edits/codex-add11-{label}-forecast.json', OUT / f'{label}-jobs.json'


def sources():
    runtime = [POOL, PTQ, ROOT / 'tools/graph_origami/evidence.py', ROOT / 'tools/perfwave9/worker.py',
               ROOT / 'tools/ga3_10/clock_run.py']
    programs = ['capture.py', 'p4_run.py', 'p4_plan.py', 'p4-transfer.sh', 'ramp.sh', 'ramp.patch']
    return {str(path.relative_to(ROOT)): digest(path) for path in [*runtime, *(TOOLS / name for name in programs)]}


def stage(mode, target):
    from perfwave9.stage import snapshot

    frozen, jobs = paths(MODES[mode])
    pin = git('rev-parse', 'HEAD')
    require(git('ls-remote', '--heads', 'origin', 'pt/codex-add11').split() == [pin, 'refs/heads/pt/codex-add11'],
            'not the published tip')
    output(PTQ, 'check-frozen', frozen)
    record = parse(verified(frozen, pin))
    require(record['staged'] == sources() and record['jobs_sha256'] == digest(jobs), 'changed P4 plan')
    snapshot(target, pin, [frozen, LEDGER.with_name('frozen.json'), jobs, *(ROOT / name for name in record['staged'])])
    print('snapshot', pin, digest(frozen))


def inputs(mode):
    frozen, jobs = paths(MODES[mode])
    output(PTQ, 'check-frozen', frozen)
    record = parse(frozen.read_bytes())
    require(record['staged'] == sources() and record['metrics'][mode] == METRICS[mode], 'instrument drift')
    for name in record['staged']:
        worker.committed(ROOT / name)
    program = RAMP if mode == 'ramp' else PROGRAM
    for name, value in record['binaries'].items():
        require(digest(program / name) == value, 'control, toolchain or probe changed')
    worker.committed(jobs)
    data = parse(jobs.read_bytes())
    require(record['jobs_sha256'] == digest(jobs) and record['predicted_delta'].keys() == data['jobs'].keys(),
            'roster changed')
    if mode == 'ramp':
        require(record['definitions'] == sha(clock_run.SCHEMA.encode()), 'changed clock schema')
    data['plan_sha256'] = digest(jobs)
    return frozen, data, program, datetime.fromisoformat(record['cutoff']).timestamp()


def collect(mode, gpu, program, case, env, job=None):
    folder = RESULT / f'{gpu}-{case}'
    folder.mkdir()
    definitions = ['-E', RESULT / 'pmc.yaml'] if mode == 'ramp' else []
    command = ['/opt/rocm/bin/rocprofv3', *definitions, '--pmc', *METRICS[mode], '--mangled-kernels', '-f', 'csv',
               '-d', folder, '-o', 'run', '--']
    payload = b''
    if job:
        command.extend([program / 'probe', 'measure'])
        env['HIPBLASLT_TENSILE_LIBPATH'] = str(program / 'inputs' / job['release'])
        payload = (job['command'] + '\n').encode('ascii')
    elif mode == 'ramp':
        command.extend([program / 'instrument', 'clock'])
    else:
        command.extend([program / 'control', 'copy'])
    start = utc()
    result = subprocess.run(command, input=payload, cwd=folder, env=env, capture_output=True, timeout=75)
    end = utc()
    (folder / 'stdout').write_bytes(result.stdout)
    (folder / 'stderr').write_bytes(result.stderr)
    table = folder / 'run_counter_collection.csv'
    if table.exists():
        with table.open('rb') as original, gzip.open(folder / 'pmc.gz', 'wb', compresslevel=1) as saved:
            shutil.copyfileobj(original, saved)
        table.unlink()
    hashes = {path.name: digest(path) for path in folder.iterdir() if path.is_file()}
    write(folder / 'receipt.json', dict(gpu=gpu, case=case, started=start, ended=end, status=result.returncode,
                                        input_sha256=sha(payload), hashes=hashes))
    require(not result.returncode and 'pmc.gz' in hashes and result.stdout.splitlines()[-1] ==
            (('END ' + case).encode() if job else b'END'), 'P4 acquisition: ' + folder.name)


def locked(mode, gpus):
    gpu = int(os.environ['PT_GPU'])
    frozen, data, program, cutoff = inputs(mode)
    starts = [row for row in map(parse, LEDGER.read_bytes().splitlines())
              if row['kind'] == 'timed-start' and row['gpu'] == str(gpu)]
    require(gpu in gpus and os.environ['HIP_VISIBLE_DEVICES'] == str(gpu) and len(starts) == 1
            and starts[0]['commit'] == git('rev-parse', 'HEAD') and starts[0]['sha256'] == digest(frozen), 'ptq guard')
    cutoff = min(cutoff, datetime.fromisoformat(starts[0]['started']).timestamp() + 550)
    env, _ = worker.runtime(data['build'], program)
    bus = worker.buses()[gpu]
    env.update(PT_GPU=str(gpu), HIP_VISIBLE_DEVICES=str(gpu), PT_PERFWAVE_BUS=bus, PT_SPLIT8_BUS=bus,
               PT_PERFWAVE_FROZEN=digest(frozen))
    worker.empty(gpu)
    require(not HOLD.exists() and time.time() + 180 < cutoff, 'HOLD or cutoff')
    write(RESULT / f'ready{gpu}.json', dict(time=utc()))
    until = time.time() + 60
    while not (RESULT / 'release.json').exists():
        require(time.time() < until, 'release barrier')
        time.sleep(.1)
    if mode == 'ramp':
        require((RESULT / 'pmc.yaml').read_text() == clock_run.SCHEMA, 'changed clock definitions')
    collect(mode, gpu, program, 'control', env)
    shard = worker.partition(data['jobs'], gpus)[gpu]
    for release in sorted(shard):
        for case in shard[release]:
            require(time.time() + 80 < cutoff and not (RESULT / 'failed').exists(), 'cutoff or worker failure')
            collect(mode, gpu, program, case, env, data['jobs'][case])
    write(RESULT / f'done{gpu}.json', dict(time=utc(), meta=worker.meta()))


def pool(mode, gpus):
    require(not HOLD.exists() and not LEDGER.exists() and gpus and len(gpus) == len(set(gpus))
            and set(gpus) <= set(range(8)), 'hold, stale stage or invalid GPU')
    frozen, data, _, cutoff = inputs(mode)
    require(time.time() + 180 < cutoff, 'cutoff')
    if mode == 'ramp':
        RESULT.mkdir()
        (RESULT / 'pmc.yaml').write_text(clock_run.SCHEMA)
    args = SimpleNamespace(gpus=gpus, folder=RESULT, timed=True, lane='add11', mode=mode)
    identity = dict(rocm=Path('/opt/rocm/.info/version').read_text().strip(), hold=False)
    command = ['-m', 'add11.p4_run', mode, 'pool', ','.join(map(str, gpus)), 'locked']
    worker.pool(args, data, frozen, command, identity, 'add11-' + mode)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=MODES)
    parser.add_argument('action', choices=['stage', 'pool'])
    parser.add_argument('target')
    parser.add_argument('locked', nargs='?', choices=['locked'])
    args = parser.parse_args()
    if args.action == 'stage':
        stage(args.mode, Path(args.target))
    elif args.locked:
        try:
            locked(args.mode, list(map(int, args.target.split(','))))
        except Exception:
            (RESULT / 'failed').touch()
            raise
    else:
        pool(args.mode, list(map(int, args.target.split(','))))
