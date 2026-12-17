#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools python3 -B -m splitcost.collect STAGE LANE --permit-sha SHA256 [--limit N]."""

import argparse
from contextlib import ExitStack
from pathlib import Path
import re
import signal
import subprocess
import sys
import time

from graph_origami.evidence import ROOT, encode, require, sha
from splitcost.protocol import (ARCH, DATA, OUT, STAGES, WARNING, bound, gates, idle_sample, permit_path, read,
                                selection, stage_frame, validate_pair, validate_permit)
from splitcost.trace import verify
from splitx.collect import bracket, device, idle, interrupted, lock_guard, save
from splitx.protocol import timestamp, utc


def verify_files(frame, lane):
    arch = ARCH[lane]
    binary = DATA / ('probe-' + arch)
    release = Path.home() / 'pt-build/gfx1201/release' if lane == 'local' else DATA / 'build-gfx942'
    library = release / 'Tensile/library' / arch
    runtime = read(OUT / 'runtime.json')
    require(sha(binary.read_bytes()) == runtime['executables'][arch], 'wrong probe executable')
    env = dict(PATH='/opt/rocm/bin:/usr/local/bin:/usr/bin:/bin', HOME=str(Path.home()), LC_ALL='C',
               LD_LIBRARY_PATH=f'{release}/library:{release}/tensilelite:/opt/rocm/lib:/opt/rocm/lib/llvm/lib:/opt/rocm/llvm/lib',
               HIPBLASLT_TENSILE_LIBPATH=str(library), OMP_NUM_THREADS='2', OPENBLAS_NUM_THREADS='1')
    linked = subprocess.check_output(['ldd', binary], env=env, text=True, stderr=subprocess.STDOUT)
    require('not found' not in linked, 'missing dynamic library')
    handles = [Path(name).resolve() for name in re.findall(r'=> (\S+) \(', linked)]
    for name, digest in runtime['libraries'][arch].items():
        path = release / name
        require(sha(path.read_bytes()) == digest and handles.count(path.resolve()) == 1, 'wrong linked library')
    for name, digest in frame['panels'][arch]['images'].items():
        require(Path(name).name == name and sha((library / name).read_bytes()) == digest, 'wrong image: ' + name)
    return binary, env


def receipts(folder, expected):
    files = set(folder.glob(expected['id'] + '.*'))
    attempts = []
    previous = None
    while files:
        ordinal = len(attempts)
        prefix = folder / f"{expected['id']}.{ordinal:04}"
        begin, end, stderr = (Path(str(prefix) + suffix) for suffix in ('.begin.json', '.end.json', '.stderr'))
        require(begin in files and end in files, 'missing, extra or noncontiguous evidence; no retry')
        files.difference_update({begin, end})
        error = ''
        if stderr in files:
            require(not stderr.is_symlink() and stderr.is_file() and stderr.stat().st_nlink == 1
                    and stderr.stat().st_size > 0, 'stderr path')
            files.remove(stderr)
            error = stderr.read_bytes().decode('ascii')
        record = dict(begin=read(begin), end=read(end), stderr=error)
        previous = validate_pair(record, expected, ordinal, previous)
        require(not files or record['end']['state'] == 'busy', 'retry after launch')
        attempts.append(record)
    return attempts


def acquire(folder, frame, row, expected, previous):
    lane = row['lane']
    gpu = device(lane)
    binary, env = verify_files(frame, lane)
    if lane != 'local':
        env['ROCR_VISIBLE_DEVICES'] = gpu
    opening = bracket(lane)
    require(timestamp(opening['workstation_start']) > timestamp(expected['created_utc']), 'grant after opening')
    head = expected | dict(attempt=len(previous), started_utc=utc())
    require(not previous or previous[-1]['end']['state'] == 'busy', 'no retry after launch')
    stem = folder / f"{row['id']}.{len(previous):04}"
    save(Path(str(stem) + '.begin.json'), head)
    before = after = status = launched = None
    state = 'preflight-failed'
    output = error = b''
    try:
        with ExitStack() as stack:
            lock_guard(stack, lane, gpu)
            idle_sample(lane, idle(lane, gpu))
            time.sleep(1)
            before = idle(lane, gpu)
            idle_sample(lane, before)
            state, launched = 'interrupted', utc()
            result = subprocess.run([binary, *expected['args']], env=env | dict(PT_SPLITCOST_LOCKED='1'),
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
        end = dict(begin_sha256=sha(encode(head)), state=state, launched_utc=launched, ended_utc=utc(),
                   before=before, after=after, rc=status, stdout_sha256=sha(output), stderr_sha256=sha(error),
                   stdout=output.decode('ascii', errors='replace').splitlines())
        try:
            end['clock_brackets'] = [opening, bracket(lane)]
        finally:
            if error:
                with Path(str(stem) + '.stderr').open('xb') as stream:
                    stream.write(error)
            save(Path(str(stem) + '.end.json'), end)
    print(lane, row['id'], state, flush=True)
    if state in ('busy', 'interfered', 'interrupted'):
        return 3 if state == 'busy' else 5
    record = receipts(folder, expected)[-1]
    gate = None
    if not head['stage'].endswith('-gate'):
        gate = gates(head['stage'])['passed'][row['id']]
    verify(frame, row, record['end'], gate)
    return 0


def run(options):
    stage, lane = options.stage, options.lane
    frame = stage_frame(stage)
    permit = read(permit_path(stage, ARCH[lane]))
    require(sha(encode(permit)) == options.permit_sha, 'wrong permit file')
    validate_permit(permit, stage, ARCH[lane])
    require(permit['sources'] == {name: sha((ROOT / name).read_bytes()) for name in permit['sources']},
            'use the original pinned launcher')
    folder = DATA / 'runs' / stage / lane
    folder.mkdir(parents=True, exist_ok=True)
    rows = list(selection(frame, stage, lane))
    require(rows and options.limit > 0, 'no work registered')
    ids = {row['id'] for row, _ in rows}
    require(all(path.name.split('.')[0] in ids for path in folder.iterdir()), 'foreign evidence')
    count = 0
    for row, args in rows:
        case = row['id']
        if options.locked and case != options.locked:
            continue
        expected = bound(permit, frame, row, args)
        previous = receipts(folder, expected)
        if previous and previous[-1]['end']['state'] != 'busy':
            require(not options.locked, 'no retry')
            continue
        if options.locked:
            return acquire(folder, frame, row, expected, previous)
        status = subprocess.run([ROOT / 'orchestration/gpu-lock.sh', '-w', '90', sys.executable, '-B',
                                 '-m', 'splitcost.collect', stage, lane, '--locked', case,
                                 '--permit-sha', options.permit_sha]).returncode
        if status:
            return status
        count += 1
        if count == options.limit:
            break
    require(not options.locked, 'unregistered case')
    return 0


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stage', choices=STAGES)
    parser.add_argument('lane', choices=ARCH)
    parser.add_argument('--permit-sha', required=True)
    parser.add_argument('--locked')
    parser.add_argument('--limit', type=int, default=100)
    signal.signal(signal.SIGTERM, interrupted)
    sys.exit(run(parser.parse_args()))
