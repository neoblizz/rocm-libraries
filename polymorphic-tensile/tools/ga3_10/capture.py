#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools python3 -B -m ga3_10.capture stage EMPTY_DIR | pilot|validate|events|profile GPU_LIST."""

import argparse
from datetime import datetime
import os
from pathlib import Path
import re
import subprocess
import sys
import time

from graph_origami.evidence import ROOT, git, parse, require, sha, verified
from perfwave9 import worker
from perfwave9.worker import LEDGER, POOL, PTQ, digest, output, utc, write


FROZEN = ROOT / 'graph/edits/codex-ga3-10-attribution.json'
DATA = Path.home() / 'pt-data/codex-ga3-10'
RECORDS = ROOT / 'graph/ga3-10'
RESULT = ROOT.parent / 'result'
PROGRAM = DATA / 'v2/probe'
COPIES = DATA / 'copies-v2'


def stage(target):
    revision = git('rev-parse', 'HEAD')
    git('merge-base', '--is-ancestor', revision, 'origin/pt/codex-ga3-10')
    record = parse(verified(FROZEN, revision))
    output(PTQ, 'check-frozen', FROZEN)
    target.mkdir()
    subprocess.run(['git', 'init', '-q'], cwd=target, check=True)
    objects = {revision, git('rev-parse', revision + '^{tree}')}
    for path in [FROZEN, LEDGER.with_name('frozen.json'), *(ROOT / name for name in record['staged'])]:
        relative = path.relative_to(ROOT.parent)
        copy = target / relative
        copy.parent.mkdir(parents=True, exist_ok=True)
        raw = verified(path, revision)
        require(record['staged'].get(str(path.relative_to(ROOT)), sha(raw)) == sha(raw), 'source drift')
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
    subprocess.run([target / PTQ.relative_to(ROOT.parent), 'check-frozen', target / FROZEN.relative_to(ROOT.parent)],
                   check=True)


def check(mode, gpus):
    output(PTQ, 'check-frozen', FROZEN)
    record = parse(FROZEN.read_bytes())
    require(set(gpus) <= set(record['assignment']) and len(gpus) == len(set(gpus)) and gpus, 'unassigned GPUs')
    for name, expected in record['staged'].items():
        worker.committed(ROOT / name)
        require(digest(ROOT / name) == expected, 'changed staged file')
    data = parse((RECORDS / 'attribution-jobs.json').read_bytes())
    copies = parse((RECORDS / 'observers.json').read_bytes())
    require(copies.keys() == data['jobs'].keys() and len(copies) == 528, 'not P20')
    if mode == 'pilot':
        data['jobs'] = {case: data['jobs'][case] for case in record['pilots']}
    for case in data['jobs']:
        require(digest(COPIES / (case + '.hsaco')) == copies[case]['copy'], 'different observer')
    build = data['build']
    for name, expected in data['observer'].items():
        path = PROGRAM.parent / name if name != 'runtime' else Path('/opt/rocm/lib/libamdhip64.so')
        require(digest(path) == expected, 'probe drift')
    env = dict(PATH='/opt/rocm/bin:/opt/rocm/llvm/bin:/usr/bin:/bin', HOME=str(Path.home()), LC_ALL='C',
               LD_LIBRARY_PATH=f'{worker.HOST}/library:{worker.HOST}/tensilelite:/opt/rocm/lib:/opt/rocm/llvm/lib',
               OMP_NUM_THREADS='1', OPENBLAS_NUM_THREADS='1', PT_GA3_COPIES=str(COPIES), PT_PERFWAVE_FROZEN=digest(FROZEN))
    links = subprocess.check_output(['ldd', '-r', PROGRAM], env=env, text=True, stderr=subprocess.STDOUT)
    require(not re.search(r'not found|undefined symbol', links), 'link failure')
    paths = [Path(name).resolve() for name in re.findall(r' => (\S+) \(0x', links)]
    for name, expected in {**build['libraries'], '/opt/rocm/lib/libamdhip64.so': build['hip']}.items():
        path = worker.HOST / name
        require(paths.count(path.resolve()) == 1 and digest(path) == expected, 'host or runtime drift')
    for kind in {job['release'] for job in data['jobs'].values()}:
        folder = worker.WORK / 'inputs' / kind
        require({path.name: digest(path) for path in folder.iterdir()} == build['releases'][kind], 'device drift')
    return record, data['jobs'], env


def batch(gpu, index, mode, cases, release, jobs, env, repeated):
    directory = RESULT / f'{mode}-{gpu}-{index:03}'
    directory.mkdir()
    command = [PROGRAM, mode]
    if mode == 'profile':
        command = ['rocprofv3', '--kernel-trace', '--pc-sampling-beta-enabled', '--pc-sampling-method', 'stochastic',
                   '--pc-sampling-unit', 'cycles', '--pc-sampling-interval', '8192', '-d', directory, '-o', 'pc',
                   '-f', 'json', '--', *command]
    text = ''.join(jobs[case]['command'] + '\n' for case in cases).encode('ascii')
    env['HIPBLASLT_TENSILE_LIBPATH'] = str(worker.WORK / 'inputs' / release)
    time.sleep(.15)
    start = utc()
    result = subprocess.run(command, input=text, capture_output=True, env=env, cwd=directory, timeout=180)
    end = utc()
    (directory / 'stdout').write_bytes(result.stdout)
    (directory / 'stderr').write_bytes(result.stderr)
    hashes = {path.name: digest(path) for path in directory.iterdir() if path.is_file()}
    write(directory / 'receipt.json', dict(mode=mode, gpu=gpu, release=release, cases=cases, repeated=repeated,
          started=start, ended=end, status=result.returncode, hashes=hashes, input_sha256=sha(text)))
    require(result.returncode == 0 and re.findall(r'^END (\S+)$', result.stdout.decode(), re.M) == cases
            and (not result.stderr or mode == 'profile'), 'failed capture: ' + directory.name)
    require(('ticks.bin' in hashes) == (mode == 'events') and ('pc_results.json' in hashes) == (mode == 'profile'),
            'missing or unexpected result: ' + directory.name)


def barrier(name, gpu, gpus, seconds):
    write(RESULT / f'{name}-{gpu}.json', dict(gpu=gpu, time=utc()))
    deadline = time.monotonic() + seconds
    while not all((RESULT / f'{name}-{device}.json').is_file() for device in gpus):
        require(time.monotonic() < deadline and not (RESULT / 'failed').exists(), 'pool barrier refused')
        time.sleep(.05)


def locked(mode, gpus):
    gpu = int(os.environ['PT_GPU'])
    record, jobs, env = check(mode, gpus)
    starts = [row for row in map(parse, LEDGER.read_bytes().splitlines())
              if row['kind'] == 'timed-start' and row['gpu'] == str(gpu)]
    require(gpu in gpus and os.environ['HIP_VISIBLE_DEVICES'] == str(gpu) and len(starts) == 1
            and starts[0]['commit'] == git('rev-parse', 'HEAD') and starts[0]['sha256'] == digest(FROZEN), 'ptq lock')
    env.update(PT_GPU=str(gpu), HIP_VISIBLE_DEVICES=str(gpu), PT_PERFWAVE_BUS=worker.buses()[gpu])
    worker.empty(gpu)
    barrier('ready', gpu, gpus, 90)
    shard = worker.partition(jobs, gpus)[gpu]
    index = 0
    for repeat in ([False, True] if mode == 'events' else [False]):
        if repeat:
            barrier('primary', gpu, gpus, 150)
            shard = worker.repeat_shard(shard, set(record['replicas']))
        for release, cases in sorted(shard.items()):
            for offset in range(0, len(cases), 16):
                for capture in (['events', 'profile'] if mode == 'pilot' else [mode]):
                    require(time.time() + 100 < datetime.fromisoformat(record['cutoff']).timestamp()
                            and not (RESULT / 'failed').exists(), 'stop before deadline or peer failure')
                    batch(gpu, index, capture, cases[offset:offset + 16], release, jobs, env, repeat)
                index += 1
    write(RESULT / f'closed-{gpu}.json', dict(time=utc(), batches=index))


def run(mode, gpus):
    require(not LEDGER.exists(), 'need a clean stage')
    record, jobs, _ = check(mode, gpus)
    require(set(map(str, gpus)) <= set(output(POOL, 'gpus').split()), 'not idle')
    sensors = [Path('/sys/bus/pci/devices') / bus / 'gpu_busy_percent' for _, bus in sorted(worker.buses().items())]
    initial = [int(path.read_text()) for path in sensors]
    require(not any(initial[gpu] for gpu in gpus), 'nonzero use')
    RESULT.mkdir()
    label = os.environ['PT_TRANCHE'] = 'ga3-10-' + mode
    write(RESULT / 'start.json', dict(commit=git('rev-parse', 'HEAD'), freeze=digest(FROZEN), mode=mode,
          jobs=len(jobs), gpus=gpus, meta=worker.meta(), use=initial, time=utc(),
          rocm=Path('/opt/rocm/.info/version').read_text().strip()))
    output(PTQ, 'pool-sample', label)
    tasks = [subprocess.Popen([PTQ, 'timed', FROZEN, 'pool', str(gpu), '--', sys.executable, '-B', '-m',
                              'ga3_10.capture', mode, ','.join(map(str, gpus)), 'locked']) for gpu in gpus]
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
    print(mode, len(jobs), 'exposed, exit', codes)
    require(not any(codes), 'incomplete capture')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('stage', 'pilot', 'validate', 'events', 'profile'))
    parser.add_argument('argument')
    parser.add_argument('child', choices=('locked',), nargs='?')
    args = parser.parse_args()
    os.environ['PATH'] = '/opt/rocm/bin:' + os.environ['PATH']
    if args.action == 'stage':
        stage(Path(args.argument).resolve())
    else:
        (locked if args.child else run)(args.action, list(map(int, args.argument.split(','))))
