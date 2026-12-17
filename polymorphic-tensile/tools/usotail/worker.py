#!/usr/bin/env python3
"""Usage: usotail.acquire invokes python3 -u -B -m usotail.worker STEP LANE under gpu-lock.sh."""

from contextlib import ExitStack
import fcntl
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time

from guard import check, digest, encode, read, sha, utc, write
from kstart.worker import authorize, bracket, compact, locks
from splitx.collect import idle
from usotail.frame import bound_launch, parse_frame


ROOT = Path(__file__).resolve().parents[2]
STORAGE = Path.home() / 'pt-data/codex-usotail'
DESIGN = '619fe78f46de7df8c31a0ea47af153370443c562'
PRE = '5d4b390595b1666044380af8aac7d5132b6fe0e8'
STEPS = ('local-gate', 'probe-gate', 'panel-gate')
LANES = {'local': ('local',), 'probe': ('bare',), 'panel': ('bare', 'scheduled')}
KEYS = ('id', 'arch', 'uid', 'index', 'symbol', 'body', 'macro', 'problem', 'lane')
COMMON = ('orchestration/gpu-lock.sh', 'bench/gfx1201/gpu_busy_check.sh', 'tools/demand/guard.py',
          'tools/graph_origami/evidence.py', 'tools/graph_origami/fresh_probe.cpp', 'tools/kstart/worker.py',
          'tools/kstart/frame.py', 'tools/kstart/acquire.py', 'tools/splitx/collect.py', 'tools/splitx/protocol.py',
          'tools/usotail/build.sh', 'tools/usotail/frame.patch', 'tools/usotail/frame.py',
          'tools/usotail/worker.py', 'tools/usotail/acquire.py')


def files(step):
    check(step in STEPS, 'unknown step')
    name = step.split('-')[0]
    return [*COMMON, f'graph/origami/usotail/{name}.json', 'graph/origami/usotail/ledger6.json']


def inputs(step):
    data = {Path(path).stem: read(ROOT / path) for path in files(step) if path.endswith('.json')}
    name = step.split('-')[0]
    plan = data[name]
    check(plan['name'] == name and plan['arch'] == ('gfx1201' if name == 'local' else 'gfx942')
          and (plan['blocks'], plan['slots_per_block'], plan['warm']) == (10, 4, 4), 'wrong plan')
    check(data['ledger6']['sets'][name]['plan'] == sha(encode(plan)), 'not admitted')
    rows = plan['rows']
    check(rows and all(len({row[field] for row in rows}) == len(rows)
                       for field in ('id', 'uid', 'index', 'symbol', 'body', 'problem')), 'duplicate case')
    cases = {}
    for row in rows:
        key = {field: row[field] for field in KEYS}
        check(row['lane'] in LANES[name] and row['arch'] == plan['arch']
              and re.fullmatch('u-[0-9a-f]{16}', row['id']), 'wrong lane or key')
        launch = bound_launch(row, plan['kernels'][row['uid']])
        cases[row['id']] = key, launch
    return plan, cases


def bound(step, pin, plan, case, approval, sources):
    revisions = {'panel': DESIGN}
    lines = [approval['permits'][label][field] for label in revisions for field in ('line', 'issued')]
    check(encode(approval) == encode(authorize(revisions, lines, approval['checked'])), 'invalid approval')
    check(step in STEPS and re.fullmatch('[0-9a-f]{40}', pin), 'gate only')
    key, launch = case
    command = ['gate', *launch, '-']
    return dict(step=step, registration=pin, path='OFF-heuristic/same-function/packet-replay',
                key=key, approval=approval, sources=sources, binary=plan['binary'], compiled=plan['compiled'],
                runtime=plan['runtime'], release_sha256=sha(encode(plan['release'])), command=command)


def runtime(plan):
    local = plan['arch'] == 'gfx1201'
    build = Path.home() / ('pt-build/gfx1201/release' if local else 'pt-data/codex-splitx/build-gfx942')
    release = plan['release']
    library = ROOT / 'inputs'
    check(digest(ROOT / 'frame') == plan['binary'] and digest(ROOT / 'frame.cpp') == plan['compiled'],
          'frame source or binary')
    check(not library.is_symlink() and all(path.is_file() and not path.is_symlink() for path in library.iterdir())
          and {path.name: digest(path) for path in library.iterdir()} == release['images'], 'device release')
    paths = [build / 'library', build / 'tensilelite'] + ([build / 'rocroller'] if local else [])
    env = dict(PATH='/opt/rocm/bin:/opt/rocm/llvm/bin:/usr/bin:/bin', HOME=str(Path.home()), LC_ALL='C',
               LD_LIBRARY_PATH=':'.join(map(str, paths)) + ':/opt/rocm/lib:/opt/rocm/llvm/lib',
               HIPBLASLT_TENSILE_LIBPATH=str(library), OMP_NUM_THREADS='1', OPENBLAS_NUM_THREADS='1')
    if local:
        env['LD_LIBRARY_PATH'] += ':/usr/lib/wsl/lib'
    linked = subprocess.check_output(['ldd', '-r', ROOT / 'frame'], env=env, text=True, stderr=subprocess.STDOUT)
    check(not re.search(r'not found|undefined symbol', linked), 'unresolved library')
    resolved = [Path(item).resolve() for item in re.findall(r' => (\S+) \(0x', linked)]
    for name, expected in release['libraries'].items():
        path = build / name
        check(resolved.count(path.resolve()) == 1 and digest(path) == expected, 'host library mismatch')
    hip = Path('/opt/rocm/lib/libamdhip64.so')
    check(hip.resolve() in resolved and digest(hip) == plan['runtime'], 'wrong HIP runtime')
    return env


def locked(lane, stack):
    if lane != 'local':
        return locks(lane, stack)
    check(not os.environ.get('SLURM_JOB_ID') and Path('/dev/dxg').exists(), 'local workstation required')
    with (Path.home() / 'pt-locks/gpu-local.lock').open('a') as handle:
        try:
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return '0'
        raise ValueError('local gpu-lock required')


def attempt(directory, pins, gpu, env):
    directory.mkdir()
    lane = pins['key']['lane']
    counter = pins['step'] == 'probe-counter'
    begin = dict(pins=pins, opening=bracket(), started=utc())
    write(directory / 'begin.json', begin)
    before = after = launched = status = pmc = None
    output = errors = b''
    outcome = 'interrupted'
    command = pins['command'] if counter else ['./frame', *pins['command']]
    try:
        idle(lane, gpu)
        time.sleep(1)
        before = idle(lane, gpu)
        launched = utc()
        result = subprocess.run(list(map(str, command)), env=dict(env, ROCR_VISIBLE_DEVICES=gpu,
                                PT_USOTAIL_LOCKED='1'), capture_output=True, timeout=120)
        output, errors, status = result.stdout, result.stderr, result.returncode
        time.sleep(1)
        after = idle(lane, gpu)
        if counter and not status:
            from usotail.pmc import collect
            pmc = collect(directory)
        outcome = 'complete' if status == 0 else 'rejected'
    except BlockingIOError:
        outcome = 'interference' if launched else 'busy'
    except subprocess.TimeoutExpired as exc:
        output, errors = exc.stdout or b'', exc.stderr or b''
    finally:
        end = dict(ended=utc(), launched=launched, status=status, outcome=outcome, before=before, after=after,
                   stdout_sha256=sha(output), stderr_sha256=sha(errors), begin_sha256=sha(encode(begin)),
                   pmc_sha256=sha(encode(pmc)) if pmc else None)
        for name, raw in [('stdout', output), ('stderr', errors)]:
            with (directory / name).open('xb') as stream:
                stream.write(raw)
        write(directory / 'end.json', end)
    closing = bracket()
    write(directory / 'closing.json', closing)
    return dict(begin=begin, end=end, closing=closing, stdout=output.decode('ascii'), pmc=pmc)


def run(step, lane):
    check(step in STEPS and ROOT == Path.cwd() == STORAGE / 'work' / step, 'staging root')
    plan, cases = inputs(step)
    if lane == 'verify':
        runtime(plan)
        print('CPU preflight passed', step, len(cases))
        return
    check(lane in LANES[plan['name']], 'wrong lane')
    directory = ROOT / 'receipts'
    directory.mkdir(exist_ok=True)
    with ExitStack() as stack:
        gpu = locked(lane, stack)
        print('READY ' + utc(), flush=True)
        for line in sys.stdin:
            request = json.loads(line)
            case = cases[request['key']['id']]
            key, launch = case
            sources = {name: digest(ROOT / name) for name in files(step)}
            pins = bound(step, request['registration'], plan, case, request['approval'], sources)
            check(key['lane'] == lane and line == compact(pins), 'wrong request or release')
            record = attempt(directory / key['id'], pins, gpu, runtime(plan))
            print(compact(record), end='', flush=True)
            if lane == 'local' or record['end']['outcome'] != 'complete':
                break
            parse_frame(record['stdout'], 'gate', launch)


if __name__ == '__main__':
    run(*sys.argv[1:])
