#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools python3 -B -m ga3_10.clock_run stage DIR | pilot|clock GPU_LIST [locked]."""

import argparse
from datetime import datetime
import gzip
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time

from graph_origami.evidence import ROOT, git, parse, require, sha, verified
from perfwave9 import worker
from perfwave9.worker import LEDGER, POOL, PTQ, digest, output, utc, write


FROZEN = ROOT / 'graph/edits/codex-ga3-10-clock-forecast.json'
JOBS = ROOT / 'graph/ga3-10/clock-jobs.json'
DATA = Path.home() / 'pt-data/codex-ga3-10'
BUILD = 'clock-v1'
PROGRAM = DATA / BUILD
RESULT = ROOT.parent / 'result'
EVENTS = {'G': 'GRBM_COUNT', 'B': 'GRBM_GUI_ACTIVE', 'W': 'SQ_WAVES'}
METRICS = {f'PT_{key}_{die}': f'reduce(select({name},[DIMENSION_XCC=[{die}]]),sum)'
           for key, name in EVENTS.items() for die in range(8)}
METRICS['PT_DUTY'] = 'reduce(SQ_BUSY_CU_CYCLES,sum)'
SCHEMA = 'rocprofiler-sdk:\n  counters-schema-version: 1\n  counters:\n' + ''.join(
    f'  - name: {name}\n    description: {name}\n    properties: []\n    definitions:\n'
    f'    - architectures: [gfx942]\n      expression: {expression}\n' for name, expression in METRICS.items())


def stage(target):
    revision = git('rev-parse', 'HEAD')
    git('merge-base', '--is-ancestor', revision, 'origin/pt/codex-ga3-10')
    output(PTQ, 'check-frozen', FROZEN)
    record = parse(verified(FROZEN, revision))
    target.mkdir()
    subprocess.run(['git', 'init', '-q'], cwd=target, check=True)
    objects = {revision, git('rev-parse', revision + '^{tree}')}
    for path in [FROZEN, LEDGER.with_name('frozen.json'), *(ROOT / name for name in record['staged'])]:
        relative = path.relative_to(ROOT.parent)
        raw = verified(path, revision)
        require(record['staged'].get(str(path.relative_to(ROOT)), sha(raw)) == sha(raw), 'changed runner')
        copy = target / relative
        copy.parent.mkdir(parents=True, exist_ok=True)
        copy.write_bytes(raw)
        copy.chmod(path.stat().st_mode & 0o777)
        while relative.parts:
            objects.add(git('rev-parse', f'{revision}:{relative}'))
            relative = relative.parent
    pack = subprocess.check_output(['git', 'pack-objects', '--stdout'], cwd=ROOT,
                                   input=('\n'.join(sorted(objects)) + '\n').encode())
    subprocess.run(['git', 'unpack-objects', '-q'], cwd=target, input=pack, check=True)
    subprocess.run(['git', 'update-ref', '--no-deref', 'HEAD', revision], cwd=target, check=True)
    (target / '.git/shallow').write_text(revision + '\n')
    output(target / PTQ.relative_to(ROOT.parent), 'check-frozen', target / FROZEN.relative_to(ROOT.parent))


def inputs():
    output(PTQ, 'check-frozen', FROZEN)
    record = parse(FROZEN.read_bytes())
    for name, expected in record['staged'].items():
        worker.committed(ROOT / name)
        require(digest(ROOT / name) == expected, 'runner drift')
    for name, expected in record['binaries'].items():
        require(digest(PROGRAM / name) == expected, 'different counter stack')
    jobs = parse(JOBS.read_bytes())
    require(record['definitions'] == sha(SCHEMA.encode()) and record['metrics'] == METRICS
            and jobs['jobs'].keys() == record['predicted_delta'].keys(), 'counter plan drift')
    env = dict(PATH='/opt/rocm/bin:/opt/rocm/llvm/bin:/usr/bin:/bin', HOME=str(Path.home()), LC_ALL='C',
               LD_LIBRARY_PATH=f'{worker.HOST}/library:{worker.HOST}/tensilelite:/opt/rocm/lib:/opt/rocm/llvm/lib',
               OMP_NUM_THREADS='1', OPENBLAS_NUM_THREADS='1', PT_PERFWAVE_FROZEN=digest(FROZEN))
    build = jobs['build']
    links = subprocess.check_output(['ldd', '-r', PROGRAM / 'probe'], env=env, text=True, stderr=subprocess.STDOUT)
    require(not re.search(r'not found|undefined symbol', links), 'link failure')
    paths = [Path(name).resolve() for name in re.findall(r' => (\S+) \(0x', links)]
    for name, expected in {**build['libraries'], '/opt/rocm/lib/libamdhip64.so': build['hip']}.items():
        path = worker.HOST / name
        require(paths.count(path.resolve()) == 1 and digest(path) == expected, 'host or runtime drift')
    for release, expected in build['releases'].items():
        folder = worker.WORK / 'inputs' / release
        require({path.name: digest(path) for path in folder.iterdir()} == expected, 'device library drift')
    return jobs, env, datetime.fromisoformat(record['cutoff']).timestamp()


def collect(gpu, case, env, job=None):
    directory = RESULT / f'{gpu}-{case}'
    directory.mkdir()
    command = ['/opt/rocm/bin/rocprofv3', '-E', RESULT / 'pmc.yaml', '--pmc', *METRICS,
               '--mangled-kernels', '-f', 'csv', '-d', directory, '-o', 'run', '--']
    payload = b''
    if job:
        command.extend([PROGRAM / 'probe', 'measure'])
        env['HIPBLASLT_TENSILE_LIBPATH'] = str(worker.WORK / 'inputs' / job['release'])
        payload = (job['command'] + '\n').encode('ascii')
    else:
        command.extend([PROGRAM / 'instrument', 'clock'])
    start = utc()
    result = subprocess.run(command, input=payload, cwd=directory, env=env, capture_output=True, timeout=100)
    end = utc()
    (directory / 'stdout').write_bytes(result.stdout)
    (directory / 'stderr').write_bytes(result.stderr)
    table = directory / 'run_counter_collection.csv'
    if table.exists():
        with table.open('rb') as original, gzip.open(directory / 'pmc.gz', 'wb', compresslevel=1) as saved:
            shutil.copyfileobj(original, saved)
        table.unlink()
    hashes = {path.name: digest(path) for path in directory.iterdir() if path.is_file()}
    write(directory / 'receipt.json', dict(gpu=gpu, case=case, started=start, ended=end, status=result.returncode,
                                           input_sha256=sha(payload), hashes=hashes))
    require(result.returncode == 0 and 'pmc.gz' in hashes and result.stdout.splitlines()[-1] ==
            (('END ' + case).encode() if job else b'END'), 'counter failure: ' + directory.name)


def locked(mode, gpus):
    gpu = int(os.environ['PT_GPU'])
    data, env, cutoff = inputs()
    starts = [item for item in map(parse, LEDGER.read_bytes().splitlines()) if item['kind'] == 'timed-start'
              and item['gpu'] == str(gpu)]
    require(gpu in gpus and os.environ['HIP_VISIBLE_DEVICES'] == str(gpu) and len(starts) == 1
            and starts[0]['commit'] == git('rev-parse', 'HEAD') and starts[0]['sha256'] == digest(FROZEN)
            and time.time() + 150 < cutoff and digest(RESULT / 'pmc.yaml') == sha(SCHEMA.encode()), 'no timed guard')
    bus = worker.buses()[gpu]
    env.update(PT_GPU=str(gpu), HIP_VISIBLE_DEVICES=str(gpu), PT_PERFWAVE_BUS=bus, PT_SPLIT8_BUS=bus)
    worker.empty(gpu)
    (RESULT / f'ready-{gpu}').touch(exist_ok=False)
    limit = time.time() + 75
    while not all((RESULT / f'ready-{device}').exists() for device in gpus):
        require(time.time() < limit and not (RESULT / 'failed').exists(), 'worker barrier failed')
        time.sleep(.1)
    collect(gpu, 'control', env)
    jobs = data['jobs']
    shard = worker.partition(jobs, gpus)[gpu]
    cases = [case for release in sorted(shard) for case in shard[release]]
    for case in (cases[:1] if mode == 'pilot' else cases):
        require(time.time() + 110 < cutoff and not (RESULT / 'failed').exists(), 'cutoff or peer failure')
        collect(gpu, case, env, jobs[case])
    write(RESULT / f'done-{gpu}.json', dict(time=utc(), meta=worker.meta()))


def run(mode, gpus):
    require(not LEDGER.exists() and gpus and len(set(gpus)) == len(gpus), 'invalid fresh stage or GPUs')
    data, _, _ = inputs()
    require(set(map(str, gpus)) <= set(output(POOL, 'gpus').split()), 'not idle')
    sensors = [Path('/sys/bus/pci/devices') / bus / 'gpu_busy_percent' for _, bus in sorted(worker.buses().items())]
    initial = [int(path.read_text()) for path in sensors]
    require(not any(initial[gpu] for gpu in gpus), 'nonzero use')
    RESULT.mkdir()
    (RESULT / 'pmc.yaml').write_text(SCHEMA)
    label = os.environ['PT_TRANCHE'] = 'ga3-10-ghz-' + mode
    write(RESULT / 'start.json', dict(commit=git('rev-parse', 'HEAD'), freeze=digest(FROZEN), mode=mode,
          jobs=len(data['jobs']), gpus=gpus, meta=worker.meta(), use=initial, time=utc(),
          rocm=Path('/opt/rocm/.info/version').read_text().strip()))
    output(PTQ, 'pool-sample', label)
    tasks = [subprocess.Popen([PTQ, 'timed', FROZEN, 'pool', str(gpu), '--', sys.executable, '-B', '-m',
                              'ga3_10.clock_run', mode, ','.join(map(str, gpus)), 'locked']) for gpu in gpus]
    next_sample = time.monotonic() + 1
    missed = 0
    with (RESULT / 'use.jsonl').open('x') as samples:
        while any(task.poll() is None for task in tasks):
            if any(task.poll() not in (None, 0) for task in tasks):
                (RESULT / 'failed').touch(exist_ok=True)
            print(utc(), *(int(path.read_text()) for path in sensors), file=samples, flush=True)
            if time.monotonic() >= next_sample:
                missed += int(subprocess.call([PTQ, 'pool-sample', label]) != 0)
                next_sample = time.monotonic() + 1
            time.sleep(.15)
    codes = [task.wait() for task in tasks]
    end = utc()
    time.sleep(1)
    output(PTQ, 'pool-sample', label)
    write(RESULT / 'end.json', dict(ended=end, status=codes, meta=worker.meta(), missed=missed,
          use=[int(path.read_text()) for path in sensors]))
    print(mode, len(data['jobs']), 'registered, exit', codes)
    require(not any(codes), 'incomplete capture')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=('stage', 'pilot', 'clock'))
    parser.add_argument('target')
    parser.add_argument('inside', choices=('locked',), nargs='?')
    args = parser.parse_args()
    if args.mode == 'stage':
        stage(Path(args.target))
    else:
        (locked if args.inside else run)(args.mode, list(map(int, args.target.split(','))))
