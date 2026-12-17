"""Usage: python3 -m pytest -q orchestration/tests (CPU only)."""

import fcntl
import json
import os
from pathlib import Path
import shutil
import subprocess
import time

import pytest


SOURCE = Path(__file__).resolve().parents[1]


@pytest.fixture
def sandbox(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv('HOME', str(tmp_path))
    monkeypatch.setenv('PATH', f"{tmp_path}:{os.environ['PATH']}")
    monkeypatch.setenv('PT_POOL_HOST', 'test')
    monkeypatch.setenv('ROCR_VISIBLE_DEVICES', '5')
    (tmp_path / 'bin').mkdir()
    (tmp_path / 'pt-pool').mkdir()
    for name in ('ptpool.sh', 'gpu-lock.sh', 'bin/ptpool', 'bin/ptq'):
        shutil.copy(SOURCE / name, name)
    shutil.copy('ptpool.sh', 'pt-pool')
    Path('ssh').write_text('#!/bin/bash\nexec bash -s\n')
    Path('rocm-smi').write_text(r'''#!/bin/bash
case "$1" in
  --showpidgpus) printf 'PID 43 is using 2 DRM device(s):\n0 3\n'; exit;;
esac
for (( index=0; index<${DEVICES:-8}; index++ )); do
  case "$1" in
    --showuse) echo "GPU[$index] : GPU use (%): ${LOAD:-0}";;
    --showmaxpower) echo "GPU[$index] : Max Graphics Package Power (W): ${CAP:-750}";;
    --showproductname) echo "GPU[$index] : Card SKU: TEST";;
    -c) printf 'GPU[%s]\t\t: %s clock level: 0: (900Mhz)\n' "$index" sclk "$index" "${MEMORY:-mclk}";;
  esac
done
''')
    for name in ('ssh', 'rocm-smi'):
        Path(name).chmod(0o755)
    run('git', 'init', '-q')
    Path('prediction').write_text('before')
    return tmp_path


def run(*args, check=True):
    return subprocess.run(args, text=True, capture_output=True, check=check, timeout=10)


def commit():
    run('git', 'add', 'ledger/frozen.json', 'prediction')
    run('git', '-c', 'user.name=Test', '-c', 'user.email=test', 'commit', '-qm', 'freeze')


def test_freeze(sandbox, monkeypatch):
    command = ['bin/ptq', 'timed', 'prediction', 'pool', '2', '--', 'touch', 'started']
    assert run(*command, check=False).returncode
    run('bin/ptq', 'freeze', 'prediction')
    assert run(*command, check=False).returncode
    commit()
    run('bin/ptq', 'check-frozen', 'prediction')
    Path('prediction').write_text('after')
    assert run(*command, check=False).returncode
    run('bin/ptq', 'freeze', 'prediction')
    assert run(*command, check=False).returncode
    commit()
    monkeypatch.setenv('CAP', '749')
    assert run(*command, check=False).returncode
    assert not Path('started').exists()
    monkeypatch.setenv('CAP', '750')
    run(*command)
    assert Path('started').exists()
    start, end = map(json.loads, Path('ledger/ledger.jsonl').read_text().splitlines())
    assert start['prediction'] == 'prediction' and start['gpu'] == '2'
    assert start['meta']['power_cap_w'] == [750] * 8 and end['returncode'] == 0


@pytest.mark.parametrize('target,lock', [(['pool', '2'], 'pool/gpu2.lock'), (['local'], 'gpu-local.lock')])
def test_lock(sandbox, target, lock, monkeypatch):
    if target == ['local']:
        monkeypatch.setenv('DEVICES', '1')
    run('bin/ptq', 'freeze', 'prediction')
    commit()
    path = sandbox / 'pt-locks' / lock
    path.parent.mkdir(parents=True)
    command = ['bin/ptq', 'timed', 'prediction', *target, '--']
    probe = run(*command, 'flock', '-n', path, 'true', check=False)
    assert probe.returncode == 1 and not probe.stderr
    with path.open('w') as held:
        fcntl.flock(held, fcntl.LOCK_EX)
        with subprocess.Popen([*command, 'touch', 'started']) as child:
            time.sleep(.25)
            assert child.poll() is None
            Path('prediction').write_text('changed in queue')
            fcntl.flock(held, fcntl.LOCK_UN)
            assert child.wait(timeout=6) != 0
    assert not Path('started').exists()


def test_metadata_and_busy_refusal(sandbox, monkeypatch):
    run('bin/ptq', 'freeze', 'prediction')
    commit()
    command = ['bin/ptq', 'timed', 'prediction', 'local', '--', 'touch', 'started']
    assert run(*command, check=False).returncode
    monkeypatch.setenv('DEVICES', '1')
    monkeypatch.setenv('LOAD', '7')
    assert run(*command, check=False).returncode
    monkeypatch.setenv('LOAD', '0')
    monkeypatch.setenv('MEMORY', 'unknown')
    assert run(*command, check=False).returncode
    assert not Path('started').exists()


def test_registry_and_failed_launch(sandbox):
    command = ['bin/ptq', 'timed', 'prediction', 'pool', '4', '--']
    run('bin/ptq', 'freeze', 'prediction')
    commit()
    registry = Path('ledger/frozen.json')
    original = registry.read_bytes()
    registry.write_bytes(original + b'\n')
    assert run(*command, 'true', check=False).returncode
    registry.write_text(json.dumps({str(sandbox / 'prediction'): {}}))
    assert run('bin/ptq', 'freeze', 'prediction', check=False).returncode
    registry.write_bytes(original)
    assert run(*command, './missing-worker', check=False).returncode
    assert run(*command, 'bash', '-c', 'exit 42', check=False).returncode == 42
    records = list(map(json.loads, Path('ledger/ledger.jsonl').read_text().splitlines()))
    assert len(records) == 4 and records[1]['launch_failed'] and records[3]['returncode'] == 42


def test_auto_and_visibility(sandbox, monkeypatch):
    pool = 'bin/ptpool'
    assert run(pool, 'gpus').stdout.split() == list('124567')
    with Path('pt-locks/pool/gpu1.lock').open('w') as held:
        fcntl.flock(held, fcntl.LOCK_EX)
        assert run(pool, 'gpus').stdout.split() == list('24567')
        probe = 'echo "$PT_GPU:$HIP_VISIBLE_DEVICES:${ROCR_VISIBLE_DEVICES-unset}"'
        assert run(pool, 'run', 'auto', 'bash', '-c', probe).stdout.strip() == '2:2:unset'
        assert run(pool, 'nogpu', 'bash', '-c', probe).stdout.strip() == ':-1:unset'
    for invalid in ('', '8', '01', '0,', '-1', '../'):
        assert run(pool, 'run', invalid, 'true', check=False).returncode == 2
    monkeypatch.setenv('LOAD', '99')
    with pytest.raises(subprocess.TimeoutExpired):
        subprocess.run([pool, 'run', 'auto', 'touch', 'started'], timeout=.3)
    assert not Path('started').exists()


def test_detached(sandbox):
    value = "a 'quote' $(echo unsafe)"
    run('bin/ptpool', 'launch', 'probe', '3', 'bash', '-c', 'echo "$PT_GPU:$1"; exit 17', 'test', value)
    log = Path('pt-pool/probe.log')
    for _ in range(100):
        if 'exit 17 ' in log.read_text():
            break
        time.sleep(.02)
    assert f'3:{value}\nexit 17 ' in log.read_text()


def test_idle_snapshot(sandbox, monkeypatch):
    assert 'idle: 1 2 4 5 6 7' in run('bin/ptpool', 'status').stdout
    with Path('pt-locks/pool/gpu4.lock').open('w') as held:
        fcntl.flock(held, fcntl.LOCK_EX)
        assert 'idle snapshot: 62.5% (5/8 available)' in run('bin/ptpool', 'status').stdout
    monkeypatch.setenv('LOAD', '70')
    assert 'idle snapshot: 0.0% (0/8 available)' in run('bin/ptpool', 'status').stdout
    monkeypatch.setenv('DEVICES', '7')
    assert run('bin/ptpool', 'status', check=False).returncode != 0


def test_scoreboard_measurements(sandbox):
    def add(**fields):
        run('bin/ptq', 'ledger-add', json.dumps(fields))
        return run('bin/ptq', 'scoreboard').stdout

    assert 'GPU idle: n/a' in add(kind='empty', idle_fraction=None)
    text = add(kind='batch', idle_pct=8.3, seconds=201.13)
    assert 'GPU idle: 8.30% (batch)' in text and 'suite time: 201.13s (batch)' in text
    assert 'GPU idle: 25.00% (probe)' in add(kind='probe', gpu_idle_fraction=.25)
    assert 'GPU idle: 0.00% (zero)' in add(kind='zero', idle_fraction=0)
    text = add(kind='suite', suite='ptgate smoke', elapsed_s=42, gpu_idle_fraction='not sampled')
    assert 'GPU idle: 0.00% (zero)' in text and 'suite time: 42.00s (ptgate smoke)' in text


def test_weighted_pool_window(sandbox):
    run('bin/ptq', 'pool-sample', 'sample')
    ledger = Path('ledger/ledger.jsonl')
    assert json.loads(ledger.read_text())['idle_gpus'] == [1, 2, 4, 5, 6, 7]

    def event(second, kind, **extra):
        return json.dumps(dict(kind=kind, time=f'2026-12-17T12:00:{second:02d}+00:00', tranche='wave', **extra))

    records = [event(0, 'pool-sample', idle_gpus=[0, 1]),
               event(1, 'timed-start', gpu='0', started='a'),
               event(2, 'timed-start', gpu='1', started='b'),
               event(3, 'pool-sample', idle_gpus=[1]),
               event(6, 'timed-exit', gpu='0', started='a'),
               event(11, 'timed-exit', gpu='1', started='b')]
    ledger.write_text('\n'.join(records) + '\n')
    assert 'wave: suite time 10.00s; GPU idle n/a' in run('bin/ptq', 'scoreboard').stdout
    records.append(event(12, 'pool-sample', idle_gpus=[]))
    ledger.write_text('\n'.join(records) + '\n')
    text = run('bin/ptq', 'scoreboard').stdout
    assert 'wave: suite time 10.00s; GPU idle 15.00%' in text
    assert '0:20.0% 1:100.0% 2:0.0%' in text
    records.append(event(13, 'timed-start', gpu='2', started='c'))
    ledger.write_text('\n'.join(records) + '\n')
    assert 'wave: incomplete' in run('bin/ptq', 'scoreboard').stdout
