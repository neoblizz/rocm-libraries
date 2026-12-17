#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools python3 -B -m underfill.collect STAGE LANE --permit-sha DIGEST --limit N."""

import argparse
from contextlib import ExitStack
from pathlib import Path
import re
import signal
import subprocess
import sys
import time

from graph_origami.evidence import ROOT, encode, parse, require, sha
from splitcost.collect import receipts
from splitcost.protocol import idle_sample
from splitx.collect import bracket, device, idle, interrupted, lock_guard, save
from splitx.protocol import WARNING, read, timestamp, utc
from underfill.protocol import ARCH, DATA, OUT, STAGES, bound, locked_plan, path, selection, validate_permit


def verify_files(frame, lane):
    arch = ARCH[lane]
    binary = DATA / ('batch-' + arch)
    release = Path.home() / 'pt-build/gfx1201/release' if lane == 'local' else DATA / 'release'
    library = (release if lane == 'local' else DATA / 'device') / 'Tensile/library' / arch
    runtime = read(OUT / 'runtime.json')
    require(sha(binary.read_bytes()) == runtime['executables'][arch], 'wrong batch executable')
    env = dict(PATH='/opt/rocm/bin:/usr/local/bin:/usr/bin:/bin', HOME=str(Path.home()), LC_ALL='C',
               LD_LIBRARY_PATH=f'{release}/library:{release}/tensilelite:/opt/rocm/lib:/opt/rocm/lib/llvm/lib:/opt/rocm/llvm/lib',
               HIPBLASLT_TENSILE_LIBPATH=str(library), OMP_NUM_THREADS='2', OPENBLAS_NUM_THREADS='1')
    linked = subprocess.check_output(['ldd', binary], env=env, text=True, stderr=subprocess.STDOUT)
    require('not found' not in linked, 'missing dynamic library')
    handles = [Path(name).resolve() for name in re.findall(r'=> (\S+) \(', linked)]
    panel = frame['panels'][arch]
    libraries = {release / name: checksum for name, checksum in panel['libraries'].items()}
    if lane == 'bare':
        libraries.update({Path('/opt/rocm/lib') / name: digest for name, digest in runtime['sdk'].items()})
        require(sha(Path('/opt/rocm/share/rocprofiler-sdk/counter_defs.yaml').read_bytes()) == runtime['definitions'],
                'wrong counter definitions')
    for file, digest in libraries.items():
        require(sha(file.read_bytes()) == digest and handles.count(file.resolve()) == 1, 'wrong linked library')
    for name, digest in panel['images'].items():
        require(Path(name).name == name and sha((library / name).read_bytes()) == digest, 'wrong image: ' + name)
    return binary, env


def check_device(lane, gpu):
    report = idle(lane, gpu)
    idle_sample(lane, report)
    if lane == 'local':
        return report, None
    cards = parse(subprocess.check_output(['/opt/rocm/bin/rocm-smi', '--showbus', '--json'],
                                          stderr=subprocess.PIPE, timeout=20))
    require(set(cards) == {f'card{index}' for index in range(8)} and gpu == '0', 'not assigned physical GPU')
    bus = cards['card0']['PCI Bus']
    require(re.fullmatch('[a-fA-F0-9]{4}:[a-fA-F0-9]{2}:[a-fA-F0-9]{2}\\.[0-7]', bus), 'missing PCI bus')
    return report, bus


def acquire(folder, frame, rows, gates, expected, ordinal):
    lane, case = expected['lane'], expected['id']
    gpu = device(lane)
    binary, env = verify_files(frame, lane)
    opening = bracket(lane)
    require(timestamp(opening['workstation_start']) > timestamp(expected['created_utc']), 'grant after opening')
    stem = folder / f'{case}.{ordinal:04}'
    head = expected | dict(attempt=ordinal, started_utc=utc())
    save(Path(str(stem) + '.begin.json'), head)
    before = after = status = launched = None
    state = 'preflight-failed'
    output = error = b''
    try:
        with ExitStack() as stack:
            lock_guard(stack, lane, gpu)
            _, first = check_device(lane, gpu)
            time.sleep(1)
            before, bus = check_device(lane, gpu)
            require(first == bus, 'PCI drift')
            if lane == 'bare':
                env.update(ROCR_VISIBLE_DEVICES=gpu, PT_UNDERFILL_BUS=bus)
            state, launched = 'interrupted', utc()
            result = subprocess.run([binary, *expected['args']], env=env | dict(PT_UNDERFILL_LOCKED='1'),
                                    capture_output=True, timeout=180)
            output, error, status = result.stdout, result.stderr, result.returncode
            time.sleep(1)
            after, last = check_device(lane, gpu)
            require(last == bus, 'device changed')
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
    print(lane, case, state, flush=True)
    if state in ('busy', 'interfered', 'interrupted'):
        return 3 if state == 'busy' else 5
    record = receipts(folder, expected)[-1]
    return 0 if record['end']['state'] in ('complete', 'warning') else 4


def run(options):
    stage, lane = options.stage, options.lane
    frame, arch = locked_plan(), ARCH[lane]
    permit = read(path(stage, arch))
    require(sha(encode(permit)) == options.permit_sha, 'wrong permit digest')
    validate_permit(permit, stage, arch)
    folder = DATA / 'runs' / stage / lane
    folder.mkdir(parents=True, exist_ok=True)
    cases = list(selection(frame, stage, arch))
    ids = {item[0] for item in cases}
    require(cases and 0 < options.limit <= (4 if lane == 'local' else 10)
            and all(file.name.split('.')[0] in ids for file in folder.iterdir()), 'foreign scope or batch size')
    count = 0
    for case, rows, args, gates in cases:
        expected = bound(permit, case, args)
        previous = receipts(folder, expected)
        if previous and previous[-1]['end']['state'] != 'busy':
            end = previous[-1]['end']
            require(not options.locked or options.locked != case, 'attempted repeat')
            require(end['state'] in ('complete', 'warning', 'interfered'), 'prior failed attempt; stop')
            continue
        if options.locked:
            require(case == options.locked, 'out-of-order or repeated batch')
            return acquire(folder, frame, rows, gates, expected, len(previous))
        args = [sys.executable, '-B', '-m', 'underfill.collect', stage, lane, '--locked', case, '--limit', '1',
                '--permit-sha', options.permit_sha]
        status = subprocess.run([ROOT / 'orchestration/gpu-lock.sh', '-w', '90', *args]).returncode
        if status:
            return status
        count += 1
        if count == options.limit:
            break
    require(not options.locked and count, 'no remaining registered work')
    return 0


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stage', choices=STAGES)
    parser.add_argument('lane', choices=ARCH)
    parser.add_argument('--permit-sha', required=True)
    parser.add_argument('--locked')
    parser.add_argument('--limit', type=int, required=True)
    signal.signal(signal.SIGTERM, interrupted)
    sys.exit(run(parser.parse_args()))
