"""Usage: tools/cover11/cpu.sh python3 -B -m pytest -q tools/sweep12s/test_account.py."""

from datetime import timezone

import pytest

from sweep12s import account
from sweep12s.account import check_receipt, reconcile
from sweep12s.transport import prepare


NAME = 'pt-s12-s07-gate'
EXPECTED = {'42': NAME}
ACTIVE = '42_0 ' + NAME
PENDING = f'42_[0]|42|{NAME}|PENDING|0:0|Unknown|Unknown'
FINISHED = f'42_0|42|{NAME}|COMPLETED|0:0|2026-12-18T16:00:00|2026-12-18T16:01:00'


def test_pending_not_terminal():
    row = reconcile(EXPECTED, ACTIVE, PENDING, timezone.utc)['42_0']
    with pytest.raises(ValueError, match='not terminal'):
        check_receipt('42_0', row)


def test_shadow_requires_same_physical_id_and_no_live_task():
    raw = PENDING + '\n' + FINISHED
    row = reconcile(EXPECTED, '', raw, timezone.utc)['42_0']
    assert row['duplicate_unstarted'] and row['start'] == '2026-12-18T08:00:00-08:00'
    for active, records in [(ACTIVE, raw), ('', raw.replace('|42|', '|43|', 1)), ('', FINISHED + '\n' + FINISHED)]:
        with pytest.raises(ValueError, match='ambiguous'):
            reconcile(EXPECTED, active, records, timezone.utc)


@pytest.mark.parametrize('raw', ['', FINISHED.replace('s07', 's08'), PENDING])
def test_missing_wrong_or_stale(raw):
    with pytest.raises(ValueError):
        reconcile(EXPECTED, '', raw, timezone.utc)


def test_cancelled_before_start_only(tmp_path, monkeypatch):
    monkeypatch.setattr(account, 'path', lambda group, suffix: tmp_path / suffix)
    task = '68908490_0'
    raw = '68908490_[0]|68908490|pt-s12-s07-gate|CANCELLED by 1|0:0|None|2026-12-18T17:53:09'
    row = reconcile({'68908490': NAME}, '', raw, timezone.utc)[task]
    assert row['start'] is None and row['state'] == 'CANCELLED'
    monkeypatch.setattr(account, 'verified', lambda *args: b'{"task":"68908490_0","status":"revoked",'
                        b'"after":{"end":"2026-12-18T09:53:09-08:00"}}')
    check_receipt(task, row)
    with pytest.raises(ValueError, match='started or credited'):
        check_receipt(task, dict(row, start=row['end']))
    (tmp_path / 'labels.jsonl').touch()
    with pytest.raises(ValueError, match='started or credited'):
        check_receipt(task, row)


def test_revoked_submission_refused():
    for kind in ('gate', 'timed'):
        with pytest.raises(ValueError, match='revoked registration'):
            prepare('S07', kind, None, None)


@pytest.mark.parametrize('number', [8, 9])
def test_require_submitted_ids_even_after_queue_exit(tmp_path, monkeypatch, number):
    monkeypatch.setattr(account, 'DATA', tmp_path)
    monkeypatch.setattr(account, 'path', lambda group, suffix: tmp_path / suffix)
    files = [tmp_path / 'alt01.id', *(tmp_path / f's12-inv{index:02}/id' for index in range(1, 6))]
    files += [tmp_path / f'jobs/s12-s{index:02}-{kind}/id' for index in range(1, 10)
              for kind in ('gate', 'timed') if (index, kind) != (7, 'timed')]
    for index, file in enumerate(files):
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(str(index))
    for index in (8, 9):
        (tmp_path / f'jobs/s12-s{index:02}-timed/id').write_text(str(624158 + index))
    assert sum(map(len, account.submissions().values())) == 23
    target = tmp_path / f'jobs/s12-s{number:02}-timed/id'
    target.write_text('999999')
    with pytest.raises(ValueError, match='submission drift'):
        account.submissions()
    target.unlink()
    with pytest.raises(ValueError, match='missing submission'):
        account.submissions()
