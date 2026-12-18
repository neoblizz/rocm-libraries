"""Usage: tools/gfx1201_10/cpu.sh -m pytest -q tools/burst12/test_account.py (simulated Slurm only)."""

from datetime import timedelta
from pathlib import Path
import subprocess

import pytest

from burst12 import account


TAG = 'd12-a-gate'
IDS = {'42': TAG}
DUPLICATE = b'42|pt-d12-a-gate|FAILED|1:0|00:00:00|01|None|01|\n'
CANCEL = b'42|pt-d12-a-gate|CANCELLED by 123|0:0|00:00:00|01|None|03|\n'


def test_owner_wind_down_matches_only_the_two_pending_gates():
    assert account.deadline(TAG, '68907975') == account.deadline('m12-eq-gate-b', '40651') == account.WIND_DOWN
    for tag, job in [(TAG, '40651'), ('m12-eq-gate', '40651'), ('d12-a-aa', '68907975'), (TAG, '42')]:
        assert account.deadline(tag, job) == account.CUTOFF > account.WIND_DOWN


@pytest.fixture
def controller(tmp_path, monkeypatch):
    jobs = tmp_path / 'pt-data/codex-burst12/jobs'
    folder = jobs / TAG
    folder.mkdir(parents=True)
    (folder / 'id').write_text('42\n')
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(account, 'JOBS', jobs)
    monkeypatch.setattr(account, 'CUTOFF', account.datetime.now(account.timezone.utc) - timedelta(seconds=1))
    monkeypatch.setenv('FAKE_QUEUE', '42|pt-d12-a-gate|PENDING|owner')

    def simulate(script):
        mock = '''id() { echo owner; }
squeue() { echo "$FAKE_QUEUE"; if test -n "${RACE:-}"; then touch pt-data/codex-burst12/jobs/d12-a-gate/started; fi; }
scancel() { echo "$*" >> calls; }
'''
        return subprocess.check_output(['bash', '-s'], input=(mock + script).encode())

    monkeypatch.setattr(account, 'control', simulate)
    return folder


def test_pending_stop_requires_terminal_proof(controller):
    account.cutoff(TAG, '42')
    assert Path('calls').read_text().splitlines() == ['--user=owner --name=pt-d12-a-gate --state=PENDING 42']
    with pytest.raises(ValueError, match='already stopped'):
        account.cutoff(TAG, '42')
    for raw in (CANCEL, DUPLICATE + CANCEL, CANCEL + DUPLICATE):
        terminal = account.check_rows(IDS, raw)['42']
        assert terminal['startup_duplicate'] == (raw != CANCEL)
        report = account.audit('42', TAG, terminal, [])
        assert report['state'] == 'CANCELLED' and report['start'] is None and report['action'] == 'unallocated'
        assert report['result'] is None and report['ledger_entries'] == 0 and not report['pci']
        with pytest.raises(ValueError):
            account.audit('42', TAG, terminal, [{}])
    (controller / 'out').mkdir()
    with pytest.raises(ValueError):
        account.audit('42', TAG, terminal, [])


def test_reject_unproven_or_started_cancellation():
    for raw in (DUPLICATE, CANCEL * 2, CANCEL.replace(b'None', b'02'), CANCEL.replace(b'00:00:00', b'00:00:01'),
                CANCEL.replace(b'0:0|', b'1:0|'), CANCEL.replace(b' by 123', b'+'), DUPLICATE + CANCEL.replace(b'01', b'02')):
        with pytest.raises(ValueError):
            account.check_rows(IDS, raw)


@pytest.mark.parametrize('queue', ['', '43|pt-d12-a-gate|PENDING|owner', '42|pt-d12-a-gate|PENDING|other',
                                    '42|pt-d12-a-gate|RUNNING|owner', '42|pt-d12-a-aa|PENDING|owner'])
def test_refuse_mismatched_queue(controller, monkeypatch, queue):
    monkeypatch.setenv('FAKE_QUEUE', queue)
    with pytest.raises(subprocess.CalledProcessError):
        account.cutoff(TAG, '42')
    assert not Path('calls').exists() and not (controller / 'cancel-request').exists()


def test_refuse_start_race_early_cutoff_or_wrong_submission(controller, monkeypatch):
    for tag, job in [(TAG, '43'), ('m12-eq-gate-b', '42'), ('d12-inventory', '42'), (TAG, '42,43')]:
        with pytest.raises(ValueError):
            account.cutoff(tag, job)
    monkeypatch.setenv('RACE', '1')
    with pytest.raises(subprocess.CalledProcessError):
        account.cutoff(TAG, '42')
    assert (controller / 'started').exists()
    monkeypatch.setattr(account, 'CUTOFF', account.CUTOFF + timedelta(hours=1))
    with pytest.raises(ValueError, match='before the pending cutoff'):
        account.cutoff(TAG, '42')
    assert not Path('calls').exists()
