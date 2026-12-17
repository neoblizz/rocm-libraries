"""Usage: PYTHONPATH=tools python3 -B -m pytest -q tools/splitx/test_scheduler.py (CPU only)."""

from pathlib import Path

import pytest

from splitx import scheduler
from splitx.protocol import OUT


def record(stage, state='FAILED', number='12', submitted=scheduler.SUBMITTED, end='2026-12-17T08:25:00Z'):
    command = scheduler.COMMAND.format(partition='pool', name='sample')
    return '|'.join((number, submitted[:-1], 'Unknown', end[:-1] if end else 'Unknown', state, '1:0', 'pool',
                     str(stage), command))


@pytest.fixture
def scheduled(tmp_path, monkeypatch):
    monkeypatch.setattr(Path, 'home', lambda: tmp_path)
    root = tmp_path / 'pt-data/codex-splitx'
    (root / 'runs/adjusted/scheduled').mkdir(parents=True)
    stage = root / 'timed-83247f9094f'
    permit = stage / 'graph/splitx/primary/permit.json'
    permit.parent.mkdir(parents=True)
    permit.write_bytes((OUT / 'primary/permit.json').read_bytes())
    history = [record(stage)]
    active = []

    def query(program, *arguments):
        assert program in ('sacct', 'squeue')
        if program == 'squeue':
            return active
        return ['sample'] if '-j' in arguments else history

    monkeypatch.setattr(scheduler, 'query', query)
    return stage, history, active


def receipt():
    return scheduler.snapshot('12') | dict(checked_utc='2026-12-17T08:26:00Z')


def test_only_terminated_unused_first_request(scheduled):
    stage, history, active = scheduled
    history[0] = record(stage, 'CANCELLED by 12345')
    first = receipt()
    scheduler.vacant(first)
    assert first['jobs'][0]['state'] == 'CANCELLED' and first['directory'] == 'absent'
    for field in ('pool', 'sample', '12345', str(stage)):
        assert field not in str(first)
    for change in (dict(checked_utc=scheduler.ISSUED), dict(entries=False), dict(active=1), dict(permit_sha256='')):
        with pytest.raises(ValueError):
            scheduler.vacant(first | change)
    active.append('13')
    with pytest.raises(ValueError):
        scheduler.vacant(receipt())
    history.append(record(stage, 'PENDING', '13', '2026-12-17T08:27:00Z', None))
    active.clear()
    assert len(receipt()['jobs']) == 2
    with pytest.raises(ValueError):
        scheduler.vacant(receipt())
    history.append(history[1])
    with pytest.raises(ValueError):
        receipt()


@pytest.mark.parametrize('state', ['PENDING', 'RUNNING', 'COMPLETING', 'FAILED pending', 'UNKNOWN'])
def test_no_vacancy_for_active_or_unrecognized_state(scheduled, state):
    stage, history, _ = scheduled
    history[0] = record(stage, state)
    with pytest.raises(ValueError):
        scheduler.vacant(receipt())


def test_no_attempt_or_orphan_file(scheduled):
    stage, _, _ = scheduled
    directory = stage.parent / 'runs/measure/scheduled'
    directory.mkdir(parents=True)
    scheduler.vacant(receipt())
    for name in ('case.0000.begin.json', 'case.0000.end.json', '.unrecognized'):
        path = directory / name
        path.touch()
        with pytest.raises(ValueError):
            scheduler.vacant(receipt())
        path.unlink()
    directory.rmdir()
    directory.symlink_to(stage)
    with pytest.raises(ValueError):
        receipt()


def test_exact_command_path_and_first_request(scheduled):
    stage, history, _ = scheduled
    for wrong in (record(stage.parent), record(stage, number='13'), record(stage, end=None),
                  record(stage).replace('-c2', '-c4'), record(stage).replace('07:57:44', '07:57:45')):
        history[0] = wrong
        with pytest.raises(ValueError):
            receipt()
    history[0] = record(stage)
    (stage / 'graph/splitx/primary/permit.json').write_bytes(b'{}')
    with pytest.raises(ValueError):
        receipt()
