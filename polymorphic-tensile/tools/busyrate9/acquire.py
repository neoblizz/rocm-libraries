#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools python3 -B -m busyrate9.acquire MODE {freeze|stage|run|locked} PATH."""

import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time

from graph_origami.evidence import ROOT, encode, git, parse, publish, require, sha, unique, verified
from split8.worker import LEDGER, POOL, PTQ, digest, idle, output, use
from splitx.protocol import utc


OUT = ROOT / 'graph/busyrate9'
REGISTRY = LEDGER.with_name('frozen.json')
STAGED = ('tools/graph_origami/evidence.py', 'tools/split8/worker.py', 'tools/split8/protocol.py',
          'tools/split8/trace.py', 'tools/splitx/trace.py', 'tools/splitx/protocol.py',
          'tools/splitcost/trace.py', 'tools/detaxis/packet.py', 'tools/busyrate9/acquire.py',
          'orchestration/bin/ptq', 'orchestration/ptpool.sh')
SDK = '/opt/rocm/lib/librocprofiler-sdk.so'
HIP = '/opt/rocm/lib/libamdhip64.so'
DEFINITIONS = '/opt/rocm/share/rocprofiler-sdk/counter_defs.yaml'


def ledger(kind, **fields):
    row = dict(kind='busyrate9-' + kind, **fields)
    subprocess.run([PTQ, 'ledger-add', json.dumps(row, allow_nan=False)], check=True, stdout=subprocess.DEVNULL)


def freeze(mode, manifest, target):
    files = unique((name, value) for value, name in (line.split() for line in manifest.read_text().splitlines()))
    require(all(re.fullmatch('[a-f0-9]{64}', value) for value in files.values()), 'bad manifest')
    require(files[HIP] == '36fb0b132fafa496996d2c5a433ed80f8fb3b10e8ea7966e67241d2ef89dc39d', 'wrong HIP runtime')
    if mode in ('smoke', 'clock', 'gemm', 'replicate'):
        require(files[DEFINITIONS] == 'a4f129653c1f1ea35458a09c81eb8f6e2be3be62661ec5bbd4b5aadceb11a2e5'
                and files[SDK] == 'e9d1a11bd42a9658fd14deadfba5f961b1c4462b6112d1d9967e47c2dc5ab25d'
                and files['counters.hpp'] == digest(ROOT / 'tools/busyrate9/counters.hpp'), 'wrong SDK or counters')
    staged = list(STAGED)
    if mode in ('smoke', 'clock'):
        require(set(files) == {SDK, HIP, DEFINITIONS, 'clock.cpp', 'counters.hpp', 'meter'}
                and files['clock.cpp'] == digest(ROOT / 'tools/busyrate9/clock.cpp'), 'meter drift')
        smoke = mode == 'smoke'
        groups = [76, 304] if smoke else [76, 152, 228, 304]
        design = dict(program='meter', loops=[16, 64, 256, 1024], warm=32, repeats=1 if smoke else 7,
                      gate='bit-exact 16 MFMA/iteration product before and after; 4 waves/group',
                      path='physical groups -> active CUs at one resident WG/CU -> effective clock',
                      prediction=[dict(groups=count, duty=count / 304, delta_pct=0.,
                                       clock_ghz_null=2.1) for count in groups],
                      reference='76 groups at fixed loop count; smoke sets no prices')
        shards = {str(gpu): [dict(id=mode, argv=[mode])] for gpu in range(1 if smoke else 8)}
    elif mode in ('traffic', 'cohort'):
        from busyrate9 import neighbors, traffic
        require(set(files) == {HIP, 'traffic.cpp', 'probe'}
                and files['traffic.cpp'] == digest(ROOT / 'tools/busyrate9/traffic.cpp'), 'mixed probe drift')
        if mode == 'cohort':
            design = neighbors.registration()
            shards = {str(device): [dict(id=mode, argv=['array'])] for device in range(8)}
        else:
            design = traffic.registration()
            shards = {'7': [dict(id=mode, argv=[mode])]}
    elif mode == 'service':
        from busyrate9.service import registration
        design, shards = registration(files)
    elif mode == 'precision':
        from busyrate9.precision import registration
        design, shards = registration(files)
    elif mode == 'post':
        from busyrate9.post import registration
        design, shards = registration(files)
    elif mode == 'inline':
        from busyrate9.inline import registration
        design, shards = registration(files)
    elif mode in ('inlinecycle', 'inlineaudit'):
        from busyrate9.inline import retry
        design, shards = retry(files, mode == 'inlineaudit')
    else:
        from busyrate9.calibration import registration
        design, shards, extra = registration(files, manifest.parent)
        staged.extend(extra)
    record = dict(schema='busyrate9/instrument/1', mode=mode, files=files, design=design, shards=shards,
                  staged={name: digest(ROOT / name) for name in staged})
    if mode == 'replicate':
        initial = parse(verified(OUT / 'gemm.json', 'd5ea93582f0c38ad05f9db268c3a1f66692504f3'))
        require(all(encode(record[key]) == encode(initial[key]) for key in ('files', 'design', 'shards')),
                'cannot change panel, prices or programs during envelope retry')
        record['prior'] = sha(encode(initial))
    publish(target, encode(record), True)
    subprocess.run([PTQ, 'freeze', target], check=True)


def stage(target, forecast):
    pin = git('rev-parse', 'HEAD')
    git('merge-base', '--is-ancestor', pin, 'origin/pt/codex-busyrate9')
    record = parse(verified(forecast, pin))
    require(all(sha(verified(name, pin)) == value for name, value in record['staged'].items()), 'stale code')
    target.mkdir()
    subprocess.run(['git', 'init', '-q'], cwd=target, check=True)
    objects = {pin, git('rev-parse', pin + '^{tree}')}
    for path in (forecast, REGISTRY, *(ROOT / name for name in record['staged'])):
        relative = path.relative_to(ROOT.parent)
        copy = target / relative
        copy.parent.mkdir(parents=True, exist_ok=True)
        copy.write_bytes(verified(path, pin))
        copy.chmod(path.stat().st_mode & 0o777)
        while relative.parts:
            objects.add(git('rev-parse', f'{pin}:{relative}'))
            relative = relative.parent
    pack = subprocess.check_output(['git', 'pack-objects', '--stdout'], cwd=ROOT,
                                   input=('\n'.join(sorted(objects)) + '\n').encode())
    subprocess.run(['git', 'unpack-objects', '-q'], cwd=target, input=pack, check=True)
    subprocess.run(['git', 'update-ref', '--no-deref', 'HEAD', pin], cwd=target, check=True)
    subprocess.run([target / PTQ.relative_to(ROOT.parent), 'check-frozen', target / forecast.relative_to(ROOT.parent)],
                   check=True)
    print('published', pin)


def check(root, forecast):
    output(PTQ, 'check-frozen', forecast)
    pin = git('rev-parse', 'HEAD')
    record = parse(verified(forecast, pin))
    for name, value in record['staged'].items():
        require(sha(verified(name, pin)) == value, 'staged code drift: ' + name)
    for name, value in record['files'].items():
        require(digest(root / name) == value, 'build drift: ' + name)
    return record


def confirm_idle(gpu):
    for attempt in range(1, 21):
        try:
            reading = idle(int(gpu))
            if reading == 0:
                return reading, attempt
        except ValueError as error:
            if str(error) != 'unknown process ownership':
                raise
        time.sleep(.5)
    raise ValueError('no confirmed idle sample while locked')


def admission(gpus):
    for attempt in range(1, 21):
        try:
            free = output(POOL, 'gpus').split()
        except subprocess.CalledProcessError:
            free = []
        if set(gpus) <= set(free):
            readings = use()
            if all(readings[int(gpu)] == 0 for gpu in gpus):
                return free, readings, attempt
        time.sleep(1)
    raise ValueError('no confirmed free device set')


def locked(root, forecast):
    record = check(root, forecast)
    gpu = os.environ['PT_GPU']
    require(gpu in record['shards'] and os.environ['HIP_VISIBLE_DEVICES'] == gpu, 'GPU pin')
    start = [item for item in map(parse, LEDGER.read_bytes().splitlines())
             if item['kind'] == 'timed-start' and item['gpu'] == gpu]
    require(len(start) == 1 and start[0]['commit'] == git('rev-parse', 'HEAD')
            and start[0]['sha256'] == digest(forecast), 'locked ptq start required')
    buses = re.findall(rf'GPU\[{gpu}\]\s*:\s*PCI Bus:\s*([0-9a-fA-F:.]+)', output('rocm-smi', '--showbus'))
    require(len(buses) == 1, 'PCI mapping')
    build = root.parent / 'host/build-gfx942'
    env = dict(PATH='/opt/rocm/bin:/opt/rocm/llvm/bin:/usr/bin:/bin', HOME=str(Path.home()), LC_ALL='C',
               LD_LIBRARY_PATH=f'{build}/library:{build}/tensilelite:/opt/rocm/lib:/opt/rocm/llvm/lib',
               PT_GPU=gpu, PT_SPLIT8_BUS=buses[0], HIP_VISIBLE_DEVICES=gpu, OMP_NUM_THREADS='1',
               OPENBLAS_NUM_THREADS='1')
    program = root / record['design']['program']
    if record['mode'] == 'cohort':
        env['PT_MIX_SYNC'] = str(LEDGER.parent)
    links = subprocess.check_output(['ldd', '-r', program], env=env, stderr=subprocess.STDOUT, text=True)
    linked = [Path(item).resolve() for item in re.findall(r' => (\S+) \(0x', links)]
    require(not re.search(r'not found|undefined symbol', links)
            and all(linked.count((root / name).resolve()) == 1 for name in record['files']
                    if name in (SDK, HIP) or name.startswith('../host/')), 'links')
    before, pre_checks = confirm_idle(gpu)
    for case in record['shards'][gpu]:
        time.sleep(.15)
        if 'release' in case:
            env['HIPBLASLT_TENSILE_LIBPATH'] = str(root / 'inputs' / case['release'])
        data = None
        if record['mode'] in ('service', 'precision'):
            env['PT_PERFWAVE_BUS'] = buses[0]
            env['PT_PERFWAVE_FROZEN'] = digest(forecast)
            data = ('\n'.join(case['commands']) + '\n').encode('ascii')
        started = utc()
        run = subprocess.run([program, *case['argv']], input=data, env=env, capture_output=True, timeout=180)
        log = root / f"{case['id']}-{gpu}.stderr"
        log.write_bytes(run.stderr)
        lines = run.stdout.decode('ascii').splitlines()
        require(all(re.fullmatch('[a-zA-Z0-9 .:_+-]+', line) for line in lines), 'unexpected stdout')
        ledger('capture', id=case['id'], gpu=gpu, started=started, ended=utc(), rc=run.returncode,
               stdout=lines, stdout_sha256=sha(run.stdout), stderr_sha256=sha(run.stderr),
               stdin_sha256=sha(data) if data is not None else None,
               argv_sha256=sha(encode(case['argv'])))
        require(run.returncode == 0 and not run.stderr, 'capture failure, retain transcript')
    time.sleep(1)
    after, post_checks = confirm_idle(gpu)
    ledger('shard', gpu=gpu, before_use=before, after_use=after, pre_checks=pre_checks, post_checks=post_checks,
           after_meta=parse(output(POOL, 'meta')),
           rocm=Path('/opt/rocm/.info/version').read_text().strip())


def run(root, forecast):
    require(not LEDGER.exists(), 'fresh stage required')
    record = check(root, forecast)
    gpus = list(record['shards'])
    free, before, checks = admission(gpus)
    ledger('pool', before=before, free=free, checks=checks, started=utc(), sha256=digest(forecast),
           commit=git('rev-parse', 'HEAD'))
    jobs = [subprocess.Popen([PTQ, 'timed', forecast, 'pool', gpu, '--', sys.executable, '-B', '-m',
                              'busyrate9.acquire', record['mode'], 'locked', root]) for gpu in gpus]
    samples = []
    while any(job.poll() is None for job in jobs):
        samples.append([utc(), use()])
        time.sleep(.5)
    codes = [job.wait() for job in jobs]
    ended = utc()
    time.sleep(1)
    free, after, checks = admission(gpus)
    ledger('pool-end', ended=ended, samples=samples, after=after, checks=checks, codes=codes, free=free)
    require(not any(codes), 'worker failure, preserve the entire ledger')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=('smoke', 'clock', 'gemm', 'replicate', 'traffic', 'service', 'cohort',
                                        'precision', 'post', 'inline', 'inlinecycle', 'inlineaudit'))
    parser.add_argument('action', choices=('freeze', 'stage', 'run', 'locked'))
    parser.add_argument('path', type=Path)
    args = parser.parse_args()
    path = OUT / (args.mode + '.json')
    if args.action == 'freeze':
        freeze(args.mode, args.path.resolve(), path)
    else:
        {'stage': stage, 'run': run, 'locked': locked}[args.action](args.path.resolve(), path)
