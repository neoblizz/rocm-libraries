"""Usage: tools/cover11/cpu.sh python3 -B -m pytest -q tools/sweep12s/test_account.py."""

from datetime import timezone

import pytest

from sweep12s.account import check_receipt, reconcile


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
