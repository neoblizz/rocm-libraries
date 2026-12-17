#!/usr/bin/env python3
"""Usage: python3 -B tools/perfwave9/worker.py LANE trial|gate|A|B|R|R2 GPU_LIST RUN_DIR [locked]"""

import argparse
from collections import Counter, defaultdict
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time


ROOT = Path(__file__).resolve().parents[2]
POOL = ROOT / 'orchestration/ptpool.sh'
PTQ = ROOT / 'orchestration/bin/ptq'
LEDGER = ROOT / 'orchestration/ledger/ledger.jsonl'
RECORDS = ROOT / 'graph/perfwave9'
WORK = Path.home() / 'pt-data/codex-perfwave9'
HOST = WORK.parent / 'codex-detaxis/host/build-gfx942'
PEER = 'origin/pt/codex-busyrate9'
BOUND = 'c900f9302fccded4a7da3d8940bfa649c04571ce530eed44b79e50a002f05254'
MODES = {'dp': ('trial', 'gate', 'A', 'B'), 'sk': ('trial', 'gate', 'A', 'B'),
         'repeat': ('R',), 'repeat2': ('R2',)}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def utc():
    return datetime.now(timezone.utc).isoformat(timespec='milliseconds')


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def output(*args):
    return subprocess.check_output(args, cwd=ROOT, text=True, timeout=40).strip()


def write(path, value):
    with path.open('x') as stream:
        print(json.dumps(value, allow_nan=False, separators=(',', ':')), file=stream)


def committed(path):
    key = path.relative_to(ROOT.parent)
    require(subprocess.check_output(['git', 'show', f'HEAD:{key}'], cwd=ROOT) == path.read_bytes(),
            'staged bytes changed: ' + key.as_posix())


def filenames(lane):
    require(lane in MODES, 'unknown lane')
    if lane in ('repeat', 'repeat2'):
        return [RECORDS / name for name in (lane + '-jobs.json', 'prices.json', lane + '-freeze.json')]
    prefix = '' if lane == 'dp' else 'sk-'
    return [RECORDS / (prefix + stem + '.json') for stem in ('jobs', 'prices', 'freeze')]


def check_release():
    permission = RECORDS / 'release-b.json'
    committed(permission)
    release = json.loads(permission.read_bytes())
    tranches = RECORDS / 'tranches.json'
    committed(tranches)
    require(release['tranches_sha256'] == digest(tranches) == BOUND, 'wrong tranche registration')
    allowed = set(json.loads(tranches.read_bytes())['B'])
    observed = datetime.fromisoformat(release['first_observed'])
    snapshot = datetime.fromisoformat(output('git', 'log', '-1', '--no-walk', '--format=%cI', 'HEAD'))
    require(len(allowed) == 193 and observed <= snapshot, 'wrong B or late release')
    if release['decision'] == 'fallback':
        require(observed >= datetime.fromisoformat('2026-12-17T16:00:00-08:00'), 'early cutoff')
        return None
    revision = release['revision']
    require(release['decision'] == 'released' and re.fullmatch('[0-9a-f]{40}', revision)
            and not revision.startswith('d5ea93582f0'), 'not a held-out freeze')
    output('git', 'merge-base', '--is-ancestor', revision, PEER)
    output('git', 'merge-base', '--is-ancestor', revision, release['observed_tip'])
    committed_at = output('git', 'log', '-1', '--no-walk', '--format=%cI', revision)
    require(datetime.fromisoformat(committed_at) <= observed, 'forecast not yet published')
    raw = subprocess.check_output(['git', 'show', f"{revision}:{release['path']}"], cwd=ROOT)
    require(hashlib.sha256(raw).hexdigest() == release['forecast_sha256'] and set(json.loads(raw)['rows']) == allowed
            and set(re.findall(r'\bpw9-[0-9a-f]{16}\b', raw.decode())) == allowed, 'wrong B forecast')
    return release


def check(args):
    jobs_path, prices_path, freeze_path = filenames(args.lane)
    for path in (jobs_path, prices_path, POOL, PTQ, Path(__file__).resolve()):
        committed(path)
    data = json.loads(jobs_path.read_bytes())
    require(data['price_sha256'] == digest(prices_path), 'price mismatch')
    if args.timed:
        output(PTQ, 'check-frozen', freeze_path)
        freeze = json.loads(freeze_path.read_bytes())
        for name, expected in freeze['staged'].items():
            path = ROOT / name
            committed(path)
            require(digest(path) == expected, 'guard or work changed: ' + name)
        allowed = set(freeze['admit'][args.mode])
        data['jobs'] = {case: spec for case, spec in data['jobs'].items() if case in allowed}
        require(len(data['jobs']) == len(allowed) and all(spec['tranche'] == args.mode for spec in data['jobs'].values()),
                'tranche mismatch')
        if args.mode == 'B':
            check_release()
    build = data['build']
    binary = WORK / 'sk-probe' if args.lane == 'sk' else WORK
    env = dict(PATH='/opt/rocm/bin:/opt/rocm/llvm/bin:/usr/bin:/bin', HOME=str(Path.home()), LC_ALL='C',
               LD_LIBRARY_PATH=f'{HOST}/library:{HOST}/tensilelite:/opt/rocm/lib:/opt/rocm/llvm/lib',
               OMP_NUM_THREADS='1', OPENBLAS_NUM_THREADS='1')
    require(digest(binary / 'probe') == build['probe'] and digest(binary / 'probe.cpp') == build['probe_source'],
            'probe drift')
    links = subprocess.check_output(['ldd', '-r', binary / 'probe'], env=env, stderr=subprocess.STDOUT, text=True)
    require(not re.search(r'not found|undefined symbol', links), 'link failure')
    paths = [Path(item).resolve() for item in re.findall(r' => (\S+) \(0x', links)]
    for name, expected in {**build['libraries'], '/opt/rocm/lib/libamdhip64.so': build['hip']}.items():
        path = HOST / name
        require(paths.count(path.resolve()) == 1 and digest(path) == expected, 'host or runtime drift')
    for kind, images in build['releases'].items():
        folder = WORK / 'inputs' / kind
        require({path.name: digest(path) for path in folder.iterdir()} == images, 'device drift: ' + kind)
    return data, env, binary / 'probe'


def partition(jobs, gpus, trial=False):
    shards = {gpu: defaultdict(list) for gpu in gpus}
    work = Counter()
    seen = set()
    for case, spec in sorted(jobs.items(), key=lambda item: (-item[1]['weight'], item[0])):
        if trial:
            fields = spec['command'].split()
            stratum = tuple(fields[4:7])
            if stratum in seen:
                continue
            seen.add(stratum)
        gpu = spec.get('forced_gpu', min(gpus, key=lambda index: (work[index], index)))
        require(gpu in gpus, 'fixed worker missing')
        shards[gpu][spec['release']].append(case)
        work[gpu] += 20_000_000_000 + spec['weight']
    return shards


def meta():
    record = json.loads(output(POOL, 'meta'))
    require(record['sku'] == 'M3000100' and record['skus'] == ['M3000100'] * 8
            and record['power_cap_w'] == [750] * 8 and record['clocks'], 'wrong pool metadata')
    return record


def buses():
    mapping = re.findall(r'GPU\[(\d+)\]\s*:\s*PCI Bus:\s*([0-9a-fA-F:.]+)', output('rocm-smi', '--showbus'))
    result = {int(gpu): bus.lower() for gpu, bus in mapping}
    require(len(mapping) == len(result) == len(set(result.values())) == 8, 'incomplete GPU map')
    return result


def empty(gpu):
    pids = output('rocm-smi', '--showpidgpus')
    if 'No KFD PIDs currently running' not in pids:
        records = re.findall(r'PID \d+ is using (\d+) DRM device\(s\):\s*([0-9 \t]+)', pids)
        require(records and len(records) == pids.count('DRM device(s)') and 'Unable' not in pids, 'KFD owner')
        for count, devices in records:
            require(len(devices.split()) == int(count) and str(gpu) not in devices.split(), 'occupied GPU')
    use = re.findall(rf'GPU\[{gpu}\]\s*:\s*GPU use \(%\):\s*(\d+)', output('rocm-smi', '--showuse'))
    require(use == ['0'], 'GPU not idle')


def batch(args, env, binary, jobs, gpu, release, cases, index):
    name = f'gpu{gpu}-{index:04}'
    text = ''.join(jobs[case]['command'] + '\n' for case in cases)
    env['HIPBLASLT_TENSILE_LIBPATH'] = str(WORK / 'inputs' / release)
    before = utc()
    process = subprocess.run([binary, 'measure' if args.timed else 'gate'], input=text.encode(),
                             capture_output=True, env=env, timeout=450)
    after = utc()
    (args.folder / (name + '.out')).write_bytes(process.stdout)
    (args.folder / (name + '.err')).write_bytes(process.stderr)
    found = re.findall(r'^CASE (\S+)$', process.stdout.decode(), re.M)
    complete = re.findall(r'^END (\S+)$', process.stdout.decode(), re.M)
    require(found == cases[:len(found)] and complete == found[:len(complete)], 'unexpected case stream')
    write(args.folder / (name + '.json'), dict(gpu=gpu, release=release, cases=cases, started=before, finished=after,
          returncode=process.returncode, stdout_sha256=hashlib.sha256(process.stdout).hexdigest(),
          stderr_sha256=hashlib.sha256(process.stderr).hexdigest(), attempted=found, completed=complete))
    if process.returncode:
        require(len(found) == len(complete) + 1 and b'REJECT ' in process.stdout, 'unexpected probe exit')
        print(name, 'REJECT', found[-1], process.stdout.splitlines()[-1][:120], flush=True)
        return cases[len(found):]
    require(cases == complete and not process.stderr, 'partial batch or stderr')
    return []


def locked(args):
    gpu = int(os.environ['PT_GPU'])
    require(gpu in args.gpus and os.environ['HIP_VISIBLE_DEVICES'] == str(gpu), 'pin')
    data, env, binary = check(args)
    shard = partition(data['jobs'], args.gpus, args.mode == 'trial')[gpu]
    require(shard, 'empty GPU shard')
    if args.timed:
        starts = [record for record in map(json.loads, LEDGER.read_bytes().splitlines())
                  if record['kind'] == 'timed-start' and record['gpu'] == str(gpu)]
        require(len(starts) == 1 and starts[0]['sha256'] == digest(filenames(args.lane)[2])
                and starts[0]['commit'] == output('git', 'rev-parse', 'HEAD'), 'need unique ptq start')
        env['PT_PERFWAVE_FROZEN'] = starts[0]['sha256']
    env.update(PT_GPU=str(gpu), HIP_VISIBLE_DEVICES=str(gpu), PT_PERFWAVE_BUS=buses()[gpu])
    empty(gpu)
    write(args.folder / f'ready{gpu}.json', dict(gpu=gpu, ready=utc(), kfd_idle=True))
    limit = time.monotonic() + 90
    while not (args.folder / 'release.json').exists():
        require(time.monotonic() < limit, 'incomplete lock barrier')
        time.sleep(0.05)
    index = 0
    started = utc()
    for release, pending in sorted(shard.items()):
        while pending:
            size = 24 if args.timed else 16
            subset, pending = pending[:size], pending[size:]
            time.sleep(0.1)
            rest = batch(args, env, binary, data['jobs'], gpu, release, subset, index)
            pending = rest + pending
            index += 1
    write(args.folder / f'exit{gpu}.json', dict(gpu=gpu, started=started, finished=utc(), batches=index))


def controller(args):
    data, _, _ = check(args)
    require(set(map(str, args.gpus)) <= set(output(POOL, 'gpus').split()), 'requested GPUs unavailable')
    args.folder.mkdir(parents=True)
    mapping = buses()
    sensors = [Path('/sys/bus/pci/devices') / mapping[gpu] / 'gpu_busy_percent' for gpu in args.gpus]
    before = meta()
    initial = [int(path.read_text()) for path in sensors]
    require(not any(initial), 'nonzero preflight load')
    write(args.folder / 'start.json', dict(started=utc(), mode=args.mode, lane=args.lane, gpus=args.gpus,
          initial=initial, before=before, commit=output('git', 'rev-parse', 'HEAD'),
          committed=output('git', 'log', '-1', '--no-walk', '--format=%cI', 'HEAD'), jobs=len(data['jobs']),
          prices=data['price_sha256'], freeze=digest(filenames(args.lane)[2]) if args.timed else None))
    tasks = []
    if args.timed:
        label = os.environ['PT_TRANCHE'] = 'perfwave9-' + args.lane + '-' + args.mode
        output(PTQ, 'pool-sample', label)
    for gpu in args.gpus:
        guard = [PTQ, 'timed', filenames(args.lane)[2], 'pool', str(gpu), '--'] if args.timed else [POOL, 'run', str(gpu)]
        tasks.append(subprocess.Popen([*guard, sys.executable, '-B', __file__, *sys.argv[1:], 'locked']))
    released = False
    sampler = None
    next_sample = time.monotonic() + 1
    missing_samples = 0
    with (args.folder / 'use.jsonl').open('x') as samples:
        while any(job.poll() is None for job in tasks):
            if not released and all((args.folder / f'ready{gpu}.json').exists() for gpu in args.gpus):
                write(args.folder / 'release.json', dict(started=utc()))
                released = True
            if sampler is not None and sampler.poll() is not None:
                missing_samples += int(sampler.wait() != 0)
                sampler = None
            if args.timed and sampler is None and time.monotonic() >= next_sample:
                sampler = subprocess.Popen([PTQ, 'pool-sample', label])
                next_sample = time.monotonic() + 1
            print(json.dumps([utc(), *[int(path.read_text()) for path in sensors]]), file=samples, flush=True)
            time.sleep(0.1)
    ended = utc()
    codes = [job.wait() for job in tasks]
    if sampler is not None:
        missing_samples += int(sampler.wait(timeout=40) != 0)
    time.sleep(1)
    if args.timed:
        output(PTQ, 'pool-sample', label)
    write(args.folder / 'end.json', dict(ended=ended, codes=codes, after=meta(), missed_pool_samples=missing_samples,
          final=[int(path.read_text()) for path in sensors]))
    print('finished', args.mode, data['plan_sha256'][:12], len(data['jobs']), codes, flush=True)
    require(not any(codes), 'failed worker')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('lane', choices=MODES)
    parser.add_argument('mode')
    parser.add_argument('gpus')
    parser.add_argument('folder', type=Path)
    parser.add_argument('child', nargs='?', choices=['locked'])
    args = parser.parse_args()
    os.environ['PATH'] = '/opt/rocm/bin:' + os.environ['PATH']
    args.gpus = list(map(int, args.gpus.split(',')))
    require(len(set(args.gpus)) == len(args.gpus) and set(args.gpus) <= set(range(8)), 'GPU ids')
    require(args.mode in MODES[args.lane], 'wrong lane or mode')
    args.timed = args.mode not in ('trial', 'gate')
    args.folder = args.folder.resolve()
    (locked if args.child else controller)(args)


if __name__ == '__main__':
    main()
