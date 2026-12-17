#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools python3 -B -m splitx.collect {gate,measure} {local,bare,scheduled} [--limit N]."""

import argparse
from contextlib import ExitStack
import fcntl
import os
from pathlib import Path
import re
import signal
import subprocess
import sys
import time

from graph_origami.evidence import ROOT, encode, parse, require, sha
from splitx.protocol import (ARCH, DATA, OUT, WARNING, binding, command, envelope, placement, plan,
                             read, remaining, source, timestamp, utc, validate_pair)


def save(path, item):
    with path.open('xb') as stream:
        stream.write(encode(item))
        stream.flush()
        os.fsync(stream.fileno())


def verify_files(lane, panel, build):
    arch = ARCH[lane]
    binary = DATA / ('probe2-' + arch)
    release = Path.home() / 'pt-build/gfx1201/release' if lane == 'local' else DATA / 'build-gfx942'
    library = release / 'Tensile/library' / arch
    expected = {'libraries': panel['libraries'], 'images': panel['images']}
    require(build['sources'] == source() and sha(binary.read_bytes()) == build['executables'][arch]
            and sha(encode(expected)) == build['artifacts'][arch], 'source or image digest mismatch')
    env = dict(PATH='/opt/rocm/bin:/usr/local/bin:/usr/bin:/bin', HOME=str(Path.home()), LC_ALL='C',
               LD_LIBRARY_PATH=f'{release}/library:{release}/tensilelite:/opt/rocm/lib:/opt/rocm/lib/llvm/lib:/opt/rocm/llvm/lib',
               HIPBLASLT_TENSILE_LIBPATH=str(library), OMP_NUM_THREADS='2', OPENBLAS_NUM_THREADS='1')
    linked = subprocess.check_output(['ldd', binary], env=env, text=True)
    require('not found' not in linked, 'missing dynamic library')
    for name, digest in panel['libraries'].items():
        path = release / name
        handles = re.findall(r'=> (\S+) \(', linked)
        require(sha(path.read_bytes()) == digest and sum(Path(link).resolve() == path.resolve()
                                                       for link in handles) == 1, 'wrong linked library')
    for name, digest in panel['images'].items():
        require(sha((library / name).read_bytes()) == digest, 'wrong device library')
    return binary, env


def device(lane):
    scheduled = bool(os.environ.get('SLURM_JOB_ID'))
    require((lane == 'scheduled') == scheduled, 'scheduler mismatch')
    if scheduled:
        value = os.environ.get('ROCR_VISIBLE_DEVICES', '')
        require(re.fullmatch('[0-7]', value) and os.environ.get('SLURM_STEP_GPUS') == value,
                'expected one assigned MI300X')
        return value
    return '0'


def idle(lane, gpu):
    smi = ['/opt/rocm/bin/rocm-smi', '--showuse']
    if lane == 'local':
        result = subprocess.run(smi, capture_output=True, timeout=20)
        fallback = b'Driver not initialized' in result.stderr + result.stdout
        require(Path('/dev/dxg').exists() and (not result.returncode or fallback), 'unexpected local driver')
        if not fallback:
            usage = parse(subprocess.check_output([*smi, '--json'], timeout=20))['card0']['GPU use (%)']
            if int(usage):
                raise BlockingIOError('busy')
        users = subprocess.run(['fuser', '-s', '/dev/dxg'], capture_output=True, timeout=10)
        require(users.returncode in (0, 1) and not users.stderr, 'unknown device users')
        busy = subprocess.run(['bash', '-c', 'source "$1" && gpu_busy_check', 'check',
                               ROOT / 'bench/gfx1201/gpu_busy_check.sh'], capture_output=True, timeout=10)
        if not users.returncode or busy.returncode:
            raise BlockingIOError('busy')
        return {'check': 'smi+dxg+workloads', 'smi_rc': result.returncode, 'fallback': fallback}
    info = parse(subprocess.check_output([*smi, '--showmemuse', '--showclocks', '--showproductname', '--json'],
                                         stderr=subprocess.PIPE, timeout=20))['card' + gpu]
    require(info['Card Model'] in ('0x74a9', '0x74a1'), 'not MI300X')
    if int(info['GPU use (%)']) or int(info['GPU Memory Allocated (VRAM%)']):
        raise BlockingIOError('busy')
    kfd = Path('/sys/class/kfd/kfd/proc')
    if any(kfd.iterdir()):
        raise BlockingIOError('busy')
    clocks = {name: info[name + ' clock speed:'].strip('()') for name in ('sclk', 'mclk')}
    require(all(re.fullmatch(r'[0-9]+Mhz', value) for value in clocks.values()), 'malformed clocks')
    return dict(check='smi+kfd', model=info['Card Model'], **clocks)


def records(folder, bound):
    case = bound['id']
    files = set(folder.glob(f'{case}.*'))
    entries = []
    previous = 0
    while files:
        number = len(entries)
        stem = folder / f'{case}.{number:04}'
        begin, end, stderr = (Path(str(stem) + suffix) for suffix in ('.begin.json', '.end.json', '.stderr'))
        require(begin in files and end in files, 'missing, extra or noncontiguous attempt; no retry')
        files.difference_update({begin, end})
        error = b''
        if stderr in files:
            require(stderr.is_file() and not stderr.is_symlink() and stderr.stat().st_nlink == 1
                    and stderr.stat().st_size > 0, 'bad stderr')
            files.remove(stderr)
            error = stderr.read_bytes()
        entry = dict(begin=read(begin), end=read(end), stderr=error.decode('ascii'))
        previous = validate_pair(entry, bound, number, previous)
        require(not files or entry['end']['state'] == 'busy', 'attempt after launch')
        entries.append(entry)
    return entries


def lock_guard(stack, lane, gpu):
    with (Path.home() / 'pt-locks/gpu-local.lock').open('a') as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            pass
        else:
            raise ValueError('not inside gpu-lock.sh')
    if lane != 'local':
        for path in (Path.home() / '.pt-gfx942-service.lock', DATA.parent / f'gpu{gpu}.lock'):
            second = stack.enter_context(path.open('a'))
            fcntl.flock(second, fcntl.LOCK_EX | fcntl.LOCK_NB)


def bracket(lane):
    if lane == 'local':
        left = sample = right = utc()
    else:
        print('CLOCK', flush=True)
        left = input()
        sample = utc()
        print('SAMPLE ' + sample, flush=True)
        right = input()
        require(0 <= timestamp(right) - timestamp(left) < 15, 'clock exchange timed out')
    return dict(workstation_start=left, device_node=sample, workstation_end=right)


def acquire(folder, frame, permit, build, lane, row, args):
    gpu = device(lane)
    binary, env = verify_files(lane, frame['panels'][ARCH[lane]], build)
    if lane != 'local':
        env['ROCR_VISIBLE_DEVICES'] = gpu
    bound = binding(permit, build, lane, row, args)
    previous = records(folder, bound)
    require(all(record['end']['state'] == 'busy' for record in previous), 'no retries after launch')
    timed = permit['stage'] == 'measure'
    if timed:
        opening = bracket(lane)
        created = timestamp(permit['authorization']['created_utc'])
        require(min(timestamp(value) for value in opening.values()) > created, 'clock precedes permit')
    head = bound | dict(attempt=len(previous), started_utc=utc())
    require(not previous or head['started_utc'] > previous[-1]['end']['ended_utc'], 'overlapping attempts')
    stem = folder / f"{row['id']}.{len(previous):04}"
    save(Path(str(stem) + '.begin.json'), head)
    state = 'preflight-failed'
    before = after = status = launched = None
    output = error = b''
    try:
        with ExitStack() as stack:
            lock_guard(stack, lane, gpu)
            idle(lane, gpu)
            time.sleep(1)
            before = idle(lane, gpu)
            launched = utc()
            state = 'interrupted'
            result = subprocess.run([binary, *args], env=env | dict(PT_SPLITX_LOCKED='1'),
                                    capture_output=True, timeout=120)
            output, error, status = result.stdout, result.stderr, result.returncode
            time.sleep(1)
            after = idle(lane, gpu)
            warning = lane == 'local' and error == WARNING.encode()
            state = 'rejected' if status or (error and not warning) else 'warning' if warning else 'complete'
    except BlockingIOError:
        state = 'interfered' if launched else 'busy'
    except subprocess.TimeoutExpired as exc:
        output, error = exc.output or b'', exc.stderr or b''
    finally:
        result = dict(begin_sha256=sha(encode(head)), state=state, launched_utc=launched, ended_utc=utc(),
                      before=before, after=after, rc=status, stdout_sha256=sha(output), stderr_sha256=sha(error),
                      stdout=output.decode('ascii', errors='replace').splitlines())
        try:
            if timed:
                result['clock_brackets'] = [opening, bracket(lane)]
        finally:
            save(Path(str(stem) + '.end.json'), result)
            if error:
                with Path(str(stem) + '.stderr').open('xb') as stream:
                    stream.write(error)
    print(lane, row['id'], state, flush=True)
    return {'complete': 0, 'warning': 0, 'busy': 3, 'rejected': 4}.get(state, 5)


def run(options):
    frame = plan()
    lane, stage = options.lane, options.stage
    folder = DATA / 'runs' / ('adjusted' if stage == 'gate' else stage) / lane
    folder.mkdir(parents=True, exist_ok=True)
    build = read(OUT / ('devices-staged.json' if stage == 'measure' else 'devices-v2.json'))
    scope = OUT if lane == 'local' else OUT / 'primary'
    permit = read(scope / 'permit.json') if stage == 'measure' else read(DATA / 'gate.permit-v2.json')
    freeze = read(scope / 'freeze.json') if stage == 'measure' else None
    capture = read(scope / 'gate.json') if stage == 'measure' else None
    expected = envelope(stage, build, permit['code_pin'], freeze, capture, permit.get('authorization'))
    require(encode(permit) == encode(expected), 'wrong permit')
    if stage == 'measure':
        require(freeze['timing_arch'] == ARCH[lane] and freeze['track'] == capture['track'] ==
                ('L' if lane == 'local' else 'P'), 'approval does not cover this lane')
    assignments = placement(frame)
    allowed = set(freeze['forecasts']) if freeze else remaining(frame)
    count = 0
    for row in frame['rows']:
        case = row['id']
        if assignments[case] != lane or case not in allowed:
            continue
        args = command(frame, row, capture['passed'][case]['packets'] if capture else None)
        if options.locked:
            if options.locked == case:
                return acquire(folder, frame, permit, build, lane, row, args)
            continue
        if any(item['end']['state'] != 'busy' for item in records(folder, binding(permit, build, lane, row, args))):
            continue
        status = subprocess.run([ROOT / 'orchestration/gpu-lock.sh', '-w', '90', sys.executable, '-B',
                                 '-m', 'splitx.collect', stage, lane, '--locked', case]).returncode
        if status and status != 4:
            return status
        count += 1
        if count == options.limit:
            break
    require(not options.locked, 'unregistered case')
    return 0


def interrupted(signum, frame):
    raise InterruptedError('terminated')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stage', choices=('gate', 'measure'))
    parser.add_argument('lane', choices=ARCH)
    parser.add_argument('--limit', type=int)
    parser.add_argument('--locked')
    signal.signal(signal.SIGTERM, interrupted)
    sys.exit(run(parser.parse_args()))
