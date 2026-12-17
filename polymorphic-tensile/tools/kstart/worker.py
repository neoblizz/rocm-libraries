#!/usr/bin/env python3
"""Usage: kstart.acquire runs python3 -B -m kstart.worker STAGE LANE under gpu-lock.sh."""

from contextlib import ExitStack
from datetime import datetime
import fcntl
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time

from guard import check, digest, encode, read, sha, stamp, utc, write
from kstart.frame import packets_for, parse_frame


ROOT = Path(__file__).resolve().parents[2]
STORE = ROOT / 'graph/origami/kstart'
DRIVER = ('orchestration/gpu-lock.sh', 'tools/demand/guard.py', 'tools/kstart/worker.py',
          'tools/kstart/acquire.py', 'tools/kstart/frame.py', 'tools/kstart/build.sh',
          'tools/kstart/frame.patch', 'tools/graph_origami/fresh_probe.cpp')
DESIGN = '0330df99ac398b5870c4d3315de698b911578586'
ACCESS = {'probe': 'acquisition', 'gate': 'panel', 'measure': 'freeze'}
LANES = ('bare', 'scheduled')
IDENTITY = ('id', 'uid', 'index', 'body', 'symbol', 'problem', 'macro', 'lane')


def issued(approval):
    match = re.fullmatch(r'issued (\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d)Z', approval, re.ASCII)
    check(match, 'require UTC issuance')
    return datetime.fromisoformat(match[1] + '+00:00').timestamp()


def permits(stage, pin, plan, freeze):
    if stage == 'probe':
        return {'probe': DESIGN, 'acquisition': pin}
    if stage == 'gate':
        return {'constants': plan['constants'], 'panel': pin}
    check(stage == 'measure', 'unknown stage')
    return {'constants': plan['constants'], 'panel': freeze['panel'], 'freeze': pin}


def authorize(revisions, lines, checked):
    result = {}
    previous = 0
    for step, pin in revisions.items():
        line = f'APPROVED {step} {pin}'
        check(re.fullmatch('[0-9a-f]{40}', pin) and lines.count(line) == 1
              and lines.index(line) + 1 < len(lines), 'no unique steering approval for ' + step)
        date = lines[lines.index(line) + 1]
        check(previous <= issued(date) < stamp(checked), 'approval order')
        previous = issued(date)
        result[step] = dict(line=line, issued=date, sha256=sha((line + '\n' + date + '\n').encode()))
    return dict(permits=result, checked=checked)


def schedule(stage, plan, freeze):
    rows = plan['rows']
    check(rows and all(len({row[key] for row in rows}) == len(rows) for key in IDENTITY[:-2]),
          'duplicate or absent identity')
    cases = {}
    for offset, row in enumerate(rows):
        kernel = plan['kernels'][row['uid']]
        recipe = kernel['recipe']
        check(isinstance(row['index'], int) and not isinstance(row['index'], bool)
              and row['lane'] in LANES and row['uid'] == recipe['uid']
              and row['index'] == recipe['index'] == row['launch'][4]
              and row['symbol'] == recipe['symbol_sha256'] == row['launch'][6]
              and row['body'] == kernel['abi']['text_sha256']
              and row['packets'] == packets_for(row['launch'], stage == 'probe'), 'release identity mismatch')
        prior = '-'
        if stage == 'measure':
            check(freeze['plan_sha256'] == sha(encode(plan)) and len(rows) == len(freeze['rows']), 'not this plan')
            price = freeze['rows'][offset]
            check(encode({key: row[key] for key in IDENTITY}) == encode(price['key']), 'forecast identity')
            if price['refusal'] is not None:
                continue
            prior = price['identity']
            check(re.fullmatch('[0-9a-f]{64}', prior), 'no gate signature')
        cases[row['id']] = row, prior
    return cases


def bound(stage, pin, plan, freeze, row, prior, approval, sources):
    revisions = permits(stage, pin, plan, freeze)
    lines = [approval['permits'][step][field] for step in revisions for field in ('line', 'issued')]
    check(encode(approval) == encode(authorize(revisions, lines, approval['checked'])), 'altered authorization')
    return dict(stage=stage, revision=pin, approval=approval, path='OFF-heuristic/same-function/packet-replay',
                key={key: row[key] for key in IDENTITY}, prior=prior, sources=sources,
                plan_sha256=sha(encode(plan)), forecast_sha256=sha(encode(freeze)) if freeze else None,
                device_sha256=sha(encode(plan['device'])), frame=plan['binary'], compiled=plan['compiled'],
                runtime=plan['runtime'], command=([stage] + row['launch'] + [prior]))


def runtime(plan):
    build = Path.home() / 'pt-data/codex-splitx/build-gfx942'
    device = plan['device']
    library = ROOT / 'inputs'
    check(digest(ROOT / 'frame') == plan['binary'] and digest(ROOT / 'frame.cpp') == plan['compiled'],
          'frame mismatch')
    check({path.name: digest(path) for path in library.iterdir()} == device['images'], 'device library mismatch')
    env = dict(PATH='/opt/rocm/bin:/opt/rocm/llvm/bin:/usr/bin:/bin', HOME=str(Path.home()), LC_ALL='C',
               LD_LIBRARY_PATH=f'{build}/library:{build}/tensilelite:/opt/rocm/lib:/opt/rocm/llvm/lib',
               HIPBLASLT_TENSILE_LIBPATH=str(library), OMP_NUM_THREADS='1', OPENBLAS_NUM_THREADS='1')
    linked = subprocess.check_output(['ldd', '-r', ROOT / 'frame'], env=env, text=True, stderr=subprocess.STDOUT)
    check(not re.search(r'not found|undefined symbol', linked), 'loader failure')
    resolved = [Path(item).resolve() for item in re.findall(r' => (\S+) \(0x', linked)]
    for name, expected in device['libraries'].items():
        path = build / name
        check(resolved.count(path.resolve()) == 1 and digest(path) == expected, 'host library mismatch')
    hip = Path('/opt/rocm/lib/libamdhip64.so')
    check(hip.resolve() in resolved and digest(hip) == plan['runtime'], 'HIP runtime mismatch')
    return env


def locks(lane, stack):
    check(bool(os.environ.get('SLURM_JOB_ID')) == (lane == 'scheduled'), 'wrong execution lane')
    gpu = '0'
    if lane == 'scheduled':
        gpu = os.environ['ROCR_VISIBLE_DEVICES']
        check(re.fullmatch('[0-7]', gpu) and gpu == os.environ['SLURM_STEP_GPUS']
              and os.environ['SLURM_JOB_PARTITION'] == 'mi300x', 'one allocated MI300X required')
    with (Path.home() / 'pt-locks/gpu-local.lock').open('a') as handle:
        try:
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            pass
        else:
            raise ValueError('not inside gpu-lock.sh')
    for path in (Path.home() / '.pt-gfx942-service.lock', ROOT.parent / f'gpu{gpu}.lock'):
        handle = stack.enter_context(path.open('a'))
        fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
    return gpu


def idle(gpu):
    command = ['/opt/rocm/bin/rocm-smi', '--showuse', '--showmemuse', '--showclocks', '--showproductname', '--json']
    info = json.loads(subprocess.check_output(command, timeout=25, stderr=subprocess.PIPE))['card' + gpu]
    check(info['Card Model'] in ('0x74a9', '0x74a1'), 'not MI300X')
    if int(info['GPU use (%)']) or int(info['GPU Memory Allocated (VRAM%)']) or any(
            Path('/sys/class/kfd/kfd/proc').iterdir()):
        raise BlockingIOError('busy device')
    return dict(model=info['Card Model'], sclk=info['sclk clock speed:'], mclk=info['mclk clock speed:'])


def bracket():
    print('CLOCK', flush=True)
    left = input()
    sample = utc()
    print('SAMPLE ' + sample, flush=True)
    right = input()
    check(0 < stamp(right) - stamp(left) < 15, 'unbounded clock exchange')
    return dict(left=left, device=sample, right=right)


def attempt(directory, pins, gpu, env):
    directory.mkdir()
    opening = bracket()
    stage = pins['stage']
    check(stamp(opening['device']) > issued(pins['approval']['permits'][ACCESS[stage]]['issued']),
          'remote clock before permit')
    begin = dict(pins=pins, opening=opening, started=utc())
    write(directory / 'begin.json', begin)
    before = after = launched = status = None
    output = errors = b''
    outcome = 'interrupted'
    try:
        idle(gpu)
        time.sleep(1)
        before = idle(gpu)
        launched = utc()
        result = subprocess.run([ROOT / 'frame', *map(str, pins['command'])], capture_output=True,
                                env=dict(env, PT_KSTART_LOCKED='1', ROCR_VISIBLE_DEVICES=gpu), timeout=120)
        output, errors, status = result.stdout, result.stderr, result.returncode
        time.sleep(1)
        after = idle(gpu)
        outcome = 'complete' if not status and not errors else 'rejected'
    except BlockingIOError:
        outcome = 'interference' if launched else 'busy'
    except subprocess.TimeoutExpired as exc:
        output, errors = exc.stdout or b'', exc.stderr or b''
    finally:
        end = dict(ended=utc(), launched=launched, status=status, outcome=outcome, before=before, after=after,
                   stdout_sha256=sha(output), stderr_sha256=sha(errors), begin_sha256=sha(encode(begin)))
        for name, raw in [('stdout', output), ('stderr', errors)]:
            with (directory / name).open('xb') as stream:
                stream.write(raw)
        write(directory / 'end.json', end)
    closing = bracket()
    write(directory / 'closing.json', closing)
    return dict(begin=begin, end=end, closing=closing, stdout=output.decode('ascii'))


def run(stage, lane):
    check(ROOT == Path.cwd() == Path.home() / 'pt-data/codex-kstart', 'wrong working directory')
    plan = read(STORE / ('probe.json' if stage == 'probe' else 'panel.json'))
    freeze = read(STORE / 'forecast.json') if stage == 'measure' else None
    if lane == 'verify':
        runtime(plan)
        print('CPU preflight passed')
        return
    check(stage in ACCESS and lane in LANES, 'bad stage')
    cases = schedule(stage, plan, freeze)
    directory = ROOT / 'receipts' / stage
    directory.mkdir(parents=True, exist_ok=True)
    with ExitStack() as stack:
        gpu = locks(lane, stack)
        print('READY ' + utc(), flush=True)
        for line in sys.stdin:
            request = json.loads(line)
            row, prior = cases[request['key']['id']]
            sources = {name: digest(ROOT / name) for name in DRIVER}
            pins = bound(stage, request['revision'], plan, freeze, row, prior, request['approval'], sources)
            check(row['lane'] == lane and line == compact(pins), 'wrong request or release')
            record = attempt(directory / row['id'], pins, gpu, runtime(plan))
            print(compact(record), end='', flush=True)
            if record['end']['outcome'] != 'complete':
                break
            parse_frame(record['stdout'], row['launch'], stage, prior)


def compact(item):
    return json.dumps(item, allow_nan=False, separators=(',', ':'), sort_keys=True) + '\n'


if __name__ == '__main__':
    run(*sys.argv[1:])
