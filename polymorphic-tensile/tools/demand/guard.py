#!/usr/bin/env python3
"""Usage: import guard; guard.locked() re-execs the staged runner under gpu-lock.sh."""

from datetime import datetime, timezone
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time


HERE = Path(__file__).resolve().parent
DATA = Path.home() / 'pt-data/codex-demand'


def check(condition, message):
    if not condition:
        raise ValueError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def digest(path):
    return sha(path.read_bytes())


def encode(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + '\n').encode('ascii')


def read(path):
    raw = path.read_bytes()
    value = json.loads(raw)
    check(encode(value) == raw, 'noncanonical or duplicate JSON in ' + path.name)
    return value


def write(path, value):
    with path.open('xb') as output:
        output.write(encode(value))


def utc():
    return datetime.now(timezone.utc).isoformat(timespec='microseconds')


def stamp(value):
    check(isinstance(value, str) and re.fullmatch(r'\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d{6}\+00:00',
                                                  value, re.ASCII), 'not microsecond UTC')
    return datetime.fromisoformat(value).timestamp()


def locked():
    check(Path.cwd() == HERE and HERE.is_relative_to(DATA), 'wrong staging directory')
    if sys.argv[-1] != '--locked':
        os.execvp('bash', ['bash', str(HERE / 'gpu-lock.sh'), '-w', '30', sys.executable, '-B',
                           *sys.argv, '--locked'])
    sys.argv.pop()
    with (Path.home() / 'pt-locks/gpu-local.lock').open('a') as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            pass
        else:
            raise ValueError('not inside gpu-lock.sh')
    check(not os.environ.get('SLURM_JOB_ID'), 'bare device runner only')
    second = (Path.home() / '.pt-gfx942-service.lock').open('a')
    fcntl.flock(second, fcntl.LOCK_EX | fcntl.LOCK_NB)
    return second


def environment():
    return {'PATH': '/opt/rocm/bin:/opt/rocm/llvm/bin:/usr/bin:/bin', 'HOME': str(Path.home()),
            'ROCR_VISIBLE_DEVICES': '0', 'LD_LIBRARY_PATH': '/opt/rocm/lib', 'LC_ALL': 'C',
            'OMP_NUM_THREADS': '2', 'OPENBLAS_NUM_THREADS': '1'}


def idle():
    smi = ['/opt/rocm/bin/rocm-smi']
    info = json.loads(subprocess.check_output(smi + ['--showuse', '--showmemuse', '--showclocks',
                                                 '--showproductname', '--json']))['card0']
    check(info['Card Model'] == '0x74a9', 'not MI300X')
    if (int(info['GPU use (%)']) or int(info['GPU Memory Allocated (VRAM%)'])
            or any(Path('/sys/class/kfd/kfd/proc').iterdir())):
        raise BlockingIOError('device busy')
    return {'sclk': info['sclk clock speed:'], 'mclk': info['mclk clock speed:']}


def pmc_file(target):
    directory = target / 'pmc'
    check(directory.is_dir() and not directory.is_symlink() and not target.is_symlink(), 'PMC directory')
    files = []
    for item in directory.rglob('*'):
        check(not item.is_symlink() and (item.is_file() or item.is_dir()), 'irregular PMC artifact')
        if item.is_file() and item.name.endswith('counter_collection.csv'):
            files.append(item)
    check(len(files) == 1 and files[0].name == 'frame_counter_collection.csv'
          and files[0].stat().st_nlink == 1, 'expected one regular counter collection')
    return files[0]


def run(target, pins, command, env):
    """One bounded call, no retry/overwrite. Even a refusal retains its UTC/source pins."""
    target.mkdir()
    receipt = dict(pins=pins, started=utc(), before=None, after=None, rc=None, outcome='failed')
    write(target / 'start.json', receipt)
    try:
        receipt['before'] = idle()
        time.sleep(1)
        with (target / 'stdout').open('xb') as output, (target / 'stderr').open('xb') as errors:
            completed = subprocess.run(command, env=env, stdout=output, stderr=errors)
        receipt.update(rc=completed.returncode, stdout_sha256=digest(target / 'stdout'),
                       stderr_sha256=digest(target / 'stderr'))
        if pins.get('mode') == 'profile' and completed.returncode == 0:
            receipt.update(csv_sha256=digest(pmc_file(target)))
        time.sleep(1)
        receipt['after'] = idle()
        completed.check_returncode()
        receipt['outcome'] = 'complete'
    except BlockingIOError:
        receipt['outcome'] = 'prelaunch_busy' if receipt['before'] is None else 'launched_failure'
        raise
    finally:
        receipt.update(ended=utc())
        write(target / 'end.json', receipt)


def accepted(receipt, pins, after):
    keys = {'pins', 'started', 'ended', 'rc', 'outcome', 'before', 'after', 'stdout_sha256', 'stderr_sha256'}
    if pins.get('mode') == 'profile':
        keys.add('csv_sha256')
    check(set(receipt) == keys, 'attempt fields')
    check(encode(receipt['pins']) == encode(pins) and type(receipt['rc']) is int
          and receipt['rc'] == 0 and receipt['outcome'] == 'complete', 'failed or different execution')
    check(after < stamp(receipt['started']) < stamp(receipt['ended']), 'acquisition order')
    for side in ('before', 'after'):
        clocks = receipt[side]
        check(set(clocks) == {'sclk', 'mclk'} and all(re.fullmatch(r'\([0-9]+Mhz\)', value)
                                                       for value in clocks.values()), 'clock receipt')
    for key in keys & {'stdout_sha256', 'stderr_sha256', 'csv_sha256'}:
        check(re.fullmatch('[0-9a-f]{64}', receipt[key]), 'invalid output hash')
    return stamp(receipt['ended'])


def capture(path):
    check(not path.is_symlink() and all(not entry.is_symlink() for entry in path.iterdir()), 'linked attempt')
    record = read(path / 'end.json')
    start = dict(pins=record['pins'], started=record['started'], before=None, after=None,
                 rc=None, outcome='failed')
    check(encode(start) == (path / 'start.json').read_bytes(), 'modified start')
    for name in ('stdout', 'stderr'):
        check(digest(path / name) == record[name + '_sha256'], 'changed ' + name)
    if record['pins'].get('mode') == 'profile':
        check(digest(pmc_file(path)) == record['csv_sha256'], 'changed counter collection')
    return record
