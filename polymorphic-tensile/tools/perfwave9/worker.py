#!/usr/bin/env python3
"""Usage: python3 -B tools/perfwave9/worker.py LANE trial|gate|A|B|C|D|I|R|R2 GPU_LIST RUN_DIR [locked]"""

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
INLINE_BOUND = 'd94828b5cb23f90a305c112c1d5da9d936a489ef9f65d676c133872a29161802'
INLINE_JOBS = 'caa63115967169d6b9e56415c69871fd788584a1d1ee6de5e51131eb1e122155'
INLINE_RUN = '225a73130c972a87d4e8cb23324d09da5d0095e962ca9b9d6d504776f7f82849'
INLINE_DEADLINE = datetime.fromisoformat('2026-12-17T17:30:00-08:00')
C_PIN = 'c278defccdddda082080da289430cd49895e1aaf'
C_BOUND = '5119dbe89424cbffa8deda20cef269835009e123b81b55f58ab5ca63bd70b0f6'
C_DEADLINE = datetime.fromisoformat('2026-12-17T17:00:00-08:00')
D_PIN = 'a7115e3d81813f36d588fc97e8221e7b51290cf9'
D_BOUND = '2b0b16f56577dfeacc035d75bde8c049da6f62a7d488a4849e7757a2211207c4'
D_DEADLINE = datetime.fromisoformat('2026-12-17T16:30:00-08:00')
COHORTS = {'C': (C_PIN, C_BOUND, C_DEADLINE, 512), 'D': (D_PIN, D_BOUND, D_DEADLINE, 186)}
BLIND_LANES = {group.lower() for group in COHORTS}
MODES = {'dp': ('trial', 'gate', 'A', 'B'), 'sk': ('trial', 'gate', 'A', 'B'), 'inline': ('gate', 'I'),
         'repeat': ('R',), 'repeat2': ('R2',), **{group.lower(): ('gate', group) for group in COHORTS}}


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
    if lane == 'c':
        return [RECORDS / name for name in ('c-jobs.json', 'c-prices.json', 'c-launch.json')]
    if lane == 'inline':
        return [RECORDS / name for name in ('inline-run.json', 'inline-prices.json', 'inline-freeze.json')]
    prefix = '' if lane == 'dp' else lane + '-'
    return [RECORDS / (prefix + stem + '.json') for stem in ('jobs', 'prices', 'freeze')]


def distinct(items):
    result = dict(items)
    require(len(items) == len(result), 'duplicate forecast key')
    return result


def validate_peer(mode, release, raw, registered):
    peer = json.loads(raw, object_pairs_hook=distinct)
    allowed = {row['id'] for row in registered['rows']} if mode in COHORTS else set(registered['B'])
    count = COHORTS[mode][3] if mode in COHORTS else 193
    require(len(allowed) == count and isinstance(peer['rows'], dict)
            and hashlib.sha256(raw).hexdigest() == release['forecast_sha256'] and peer['rows'].keys() == allowed
            and set(re.findall(r'\bpw9-[0-9a-f]{16}\b', raw.decode())) == allowed, 'wrong held-out forecast')
    if mode in COHORTS:
        require(peer['plan'] == COHORTS[mode][0] and peer['tranche'] == mode
                and peer['methods'] == ['stock', 'ext', 'F0', 'F1', 'F2', 'zero'], 'wrong nested forecast')
        for row in registered['rows']:
            item = peer['rows'][row['id']]
            require(isinstance(item, dict) and item.get('body') == row['body'] and item.get('uid') == row['uid']
                    and item.get('delta_pct'), 'forecast identity')
    return allowed


def check_release(mode='B'):
    require(mode == 'B' or mode in COHORTS, 'invalid embargo')
    permission = RECORDS / f'release-{mode.lower()}.json'
    committed(permission)
    release = json.loads(permission.read_bytes(), object_pairs_hook=distinct)
    registration = RECORDS / (f'{mode.lower()}-plan.json' if mode in COHORTS else 'tranches.json')
    committed(registration)
    observed = datetime.fromisoformat(release['first_observed'])
    snapshot = datetime.fromisoformat(output('git', 'log', '-1', '--no-walk', '--format=%cI', 'HEAD'))
    require(observed <= snapshot, 'snapshot predates publication')
    if mode in COHORTS:
        pin, bound, deadline, _ = COHORTS[mode]
        require(release['registration'] == pin and release['plan_sha256'] == digest(registration) == bound
                and observed <= deadline and release['decision'] == 'released', mode + ' embargo')
    else:
        require(release['tranches_sha256'] == digest(registration) == BOUND, 'wrong tranche registration')
    if mode == 'B' and release['decision'] == 'fallback':
        require(observed >= datetime.fromisoformat('2026-12-17T16:00:00-08:00'), 'early cutoff')
        return None
    revision = release['revision']
    require(release['decision'] == 'released' and re.fullmatch('[0-9a-f]{40}', revision)
            and not revision.startswith('d5ea93582f0') and release['branch'] == PEER
            and re.fullmatch('[0-9a-f]{40}', release['observed_tip'])
            and re.fullmatch(r'polymorphic-tensile/graph/busyrate9/[\w-]+\.json', release['path']),
            'not a held-out freeze')
    output('git', 'merge-base', '--is-ancestor', revision, PEER)
    output('git', 'merge-base', '--is-ancestor', revision, release['observed_tip'])
    output('git', 'merge-base', '--is-ancestor', release['observed_tip'], PEER)
    committed_at = output('git', 'log', '-1', '--no-walk', '--format=%cI', revision)
    require(committed_at == release['peer_committed'] and datetime.fromisoformat(committed_at) <= observed,
            'forecast not yet published')
    raw = subprocess.check_output(['git', 'show', f"{revision}:{release['path']}"], cwd=ROOT)
    validate_peer(mode, release, raw, json.loads(registration.read_bytes()))
    return release


def admission(args):
    require(args.mode in MODES[args.lane] and args.timed == (args.mode not in ('trial', 'gate')), 'lane mismatch')
    jobs_path, prices_path, freeze_path = filenames(args.lane)
    for path in (jobs_path, prices_path, POOL, PTQ, Path(__file__).resolve()):
        committed(path)
    data = json.loads(jobs_path.read_bytes(), object_pairs_hook=distinct)
    require(data['price_sha256'] == digest(prices_path), 'price mismatch')
    if args.lane == 'inline':
        path = RECORDS / 'inline-plan.json'
        committed(path)
        require(digest(path) == data['plan_sha256'] == INLINE_BOUND and digest(jobs_path) == INLINE_RUN
                and data['original_sha256'] == INLINE_JOBS
                and json.loads(path.read_bytes())['cases'].keys() == data['jobs'].keys(), 'exposed panel mismatch')
    if args.lane in BLIND_LANES:
        group = args.lane.upper()
        commitment = RECORDS / f'{args.lane}-commitment.json'
        output(PTQ, 'check-frozen', commitment)
        registration = json.loads(commitment.read_bytes())
        plan_path = RECORDS / f'{args.lane}-plan.json'
        plan = json.loads(plan_path.read_bytes())
        require(registration['jobs_sha256'] == digest(jobs_path) and registration['price_sha256'] == digest(prices_path)
                and registration['plan_sha256'] == data['plan_sha256'] == digest(plan_path) == COHORTS[group][1]
                and data['jobs'].keys() == {row['id'] for row in plan['rows']}
                and all(task['tranche'] == group for task in data['jobs'].values()), 'population drift')
        if args.timed:
            check_release(group)
    if args.timed:
        output(PTQ, 'check-frozen', freeze_path)
        freeze = json.loads(freeze_path.read_bytes())
        for name, expected_digest in freeze['staged'].items():
            path = ROOT / name
            committed(path)
            require(digest(path) == expected_digest, 'guard or work changed: ' + name)
        allowed = set(freeze['admit'][args.mode])
        data['jobs'] = {case: spec for case, spec in data['jobs'].items() if case in allowed}
        require(len(data['jobs']) == len(allowed) and all(spec['tranche'] == args.mode for spec in data['jobs'].values()),
                'tranche mismatch')
        if args.mode in COHORTS:
            data['replicate'] = sorted(allowed.intersection(registration['replicate']))
            require(data['replicate'] == freeze['replicate'], 'replica set drift')
        if args.mode == 'B':
            check_release()
    return data


def check(args):
    data = admission(args)
    binary = WORK / f'{args.lane}-probe' if args.lane in ('sk', 'inline') else WORK
    return data, *runtime(data['build'], binary)


def runtime(build, binary):
    """Verify the probe, linked host/runtime and every scoped device image."""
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
    inputs = (binary if build.get('probe_inputs') else WORK) / 'inputs'
    for kind, images in build['releases'].items():
        folder = inputs / kind
        require({path.name: digest(path) for path in folder.iterdir()} == images, 'device drift: ' + kind)
    env['PT_PERFWAVE_INPUTS'] = str(inputs)
    return env, binary / 'probe'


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


def batch(args, env, binary, jobs, gpu, release, cases, index, replicate=False, *, blind=False):
    require(not (blind and args.timed), 'blind batch cannot time')
    blind = blind or (args.lane in BLIND_LANES and not args.timed)
    name = f'gpu{gpu}-{index:04}'
    text = ''.join(jobs[case]['command'] + '\n' for case in cases)
    env['HIPBLASLT_TENSILE_LIBPATH'] = str(Path(env.get('PT_PERFWAVE_INPUTS', WORK / 'inputs')) / release)
    before = None if blind else utc()
    timeout = 450
    if args.timed and hasattr(args, 'batch_deadline'):
        timeout = min(timeout, args.batch_deadline - time.time())
        require(timeout > 0, 'timed batch cutoff')
    if args.lane == 'inline':
        timeout = min(timeout, INLINE_DEADLINE.timestamp() - time.time() - 120)
        require(timeout > 0, 'inline cutoff')
    process = subprocess.run([binary, 'measure' if args.timed else 'gate'], input=text.encode(),
                             capture_output=True, env=env, timeout=timeout)
    after = None if blind else utc()
    (args.folder / (name + '.out')).write_bytes(process.stdout)
    (args.folder / (name + '.err')).write_bytes(process.stderr)
    found = re.findall(r'^CASE (\S+)$', process.stdout.decode(), re.M)
    complete = re.findall(r'^END (\S+)$', process.stdout.decode(), re.M)
    require(found == cases[:len(found)] and complete == found[:len(complete)], 'unexpected case stream')
    stamps = {} if blind else dict(started=before, finished=after)
    write(args.folder / (name + '.json'), dict(gpu=gpu, release=release, cases=cases, replicate=replicate, **stamps,
          returncode=process.returncode, stdout_sha256=hashlib.sha256(process.stdout).hexdigest(),
          stderr_sha256=hashlib.sha256(process.stderr).hexdigest(), attempted=found, completed=complete))
    if process.returncode:
        require(len(found) == len(complete) + 1 and b'REJECT ' in process.stdout, 'unexpected probe exit')
        print(name, 'REJECT', found[-1], process.stdout.splitlines()[-1][:120], flush=True)
        return cases[len(found):]
    require(cases == complete and not process.stderr, 'partial batch or stderr')
    return []


def repeat_shard(shard, selected):
    return {release: [case for case in cases if case in selected] for release, cases in shard.items()}


def locked(args):
    work(args, *check(args), freeze=filenames(args.lane)[2], repeat=args.mode in COHORTS)


def work(args, data, env, binary, *, freeze, repeat):
    gpu = int(os.environ['PT_GPU'])
    require(gpu in args.gpus and os.environ['HIP_VISIBLE_DEVICES'] == str(gpu), 'pin')
    if args.timed:
        starts = [record for record in map(json.loads, LEDGER.read_bytes().splitlines())
                  if record['kind'] == 'timed-start' and record['gpu'] == str(gpu)]
        require(len(starts) == 1 and starts[0]['sha256'] == digest(freeze)
                and starts[0]['commit'] == output('git', 'rev-parse', 'HEAD'), 'need unique ptq start')
        env['PT_PERFWAVE_FROZEN'] = starts[0]['sha256']
    env.update(PT_GPU=str(gpu), HIP_VISIBLE_DEVICES=str(gpu), PT_PERFWAVE_BUS=buses()[gpu])
    empty(gpu)
    write(args.folder / f'ready{gpu}.json', dict(gpu=gpu, ready=utc(), kfd_idle=True))
    dispatch(args, data, env, binary, gpu, repeat)


def dispatch(args, data, env, binary, gpu, repeat):
    shard = partition(data['jobs'], args.gpus, args.mode == 'trial')[gpu]
    require(shard, 'empty GPU shard')
    limit = time.monotonic() + 90
    while not (args.folder / 'release.json').exists():
        require(time.monotonic() < limit, 'incomplete lock barrier')
        time.sleep(0.05)
    index = 0
    started = utc()
    for replicate in ([False, True] if repeat else [False]):
        if replicate:
            write(args.folder / f'primary{gpu}.json', dict(gpu=gpu, finished=utc()))
            deadline = time.monotonic() + 450
            while not all((args.folder / f'primary{device}.json').exists() for device in args.gpus):
                require(time.monotonic() < deadline, 'incomplete primary')
                time.sleep(0.05)
            shard = repeat_shard(shard, set(data['replicate']))
        for release, pending in sorted(shard.items()):
            while pending:
                size = 24 if args.timed else 16
                subset, pending = pending[:size], pending[size:]
                time.sleep(0.1)
                rest = batch(args, env, binary, data['jobs'], gpu, release, subset, index, replicate)
                pending = rest + pending
                index += 1
    write(args.folder / f'exit{gpu}.json', dict(gpu=gpu, started=started, finished=utc(), batches=index))


def controller(args):
    data, _, _ = check(args)
    identity = dict(prices=data['price_sha256'],
                    commitment_sha256=digest(RECORDS / f'{args.lane}-commitment.json') if args.lane in BLIND_LANES else None,
                    release_sha256=digest(RECORDS / f'release-{args.lane}.json') if args.mode in COHORTS else None)
    pool(args, data, filenames(args.lane)[2], [__file__, *sys.argv[1:], 'locked'], identity,
         'perfwave9-' + args.lane + '-' + args.mode)


def pool(args, data, freeze, command, identity, label):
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
          freeze=digest(freeze) if args.timed else None, **identity))
    tasks = []
    if args.timed:
        os.environ['PT_TRANCHE'] = label
        output(PTQ, 'pool-sample', label)
    for gpu in args.gpus:
        guard = [PTQ, 'timed', freeze, 'pool', str(gpu), '--'] if args.timed else [POOL, 'run', str(gpu)]
        tasks.append(subprocess.Popen([*guard, sys.executable, '-B', *command]))
    released = False
    sampler = None
    next_sample = time.monotonic() + 1
    missing_samples = 0
    with (args.folder / 'use.jsonl').open('x') as samples:
        while any(job.poll() is None for job in tasks):
            if not released and all((args.folder / f'ready{gpu}.json').exists() for gpu in args.gpus):
                if args.mode == 'D':
                    require(time.time() + 120 < D_DEADLINE.timestamp(), 'D timing cutoff or insufficient clock margin')
                write(args.folder / 'release.json', dict(started=utc()))
                released = True
            if sampler is not None and sampler.poll() is not None:
                missing_samples += int(sampler.wait() != 0)
                sampler = None
            if args.timed and sampler is None and time.monotonic() >= next_sample:
                sampler = subprocess.Popen([PTQ, 'pool-sample', label])
                next_sample = time.monotonic() + 1
            if args.timed or args.lane not in BLIND_LANES:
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
