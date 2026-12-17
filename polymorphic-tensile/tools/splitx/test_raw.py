"""Usage: PYTHONPATH=tools python3 -B -m pytest -q tools/splitx/test_raw.py (CPU only)."""

from copy import deepcopy

import pytest

from graph_origami.evidence import encode, sha, verified
from splitx import raw
from splitx.protocol import canonical
from splitx.test_primary import preflight_only


@pytest.fixture(scope='module')
def request_record():
    return canonical(verified(raw.ROOT / 'reallocation.json', raw.REALLOCATION))


def test_only_the_complete_second_history(request_record):
    pending = request_record['submitted']
    first, queued = pending['jobs']
    completed = queued | dict(state='COMPLETED', started_utc='2026-12-17T10:10:00Z', ended_utc='2026-12-17T10:11:00Z')
    final = pending | dict(active=0, entries=18, checked_utc='2026-12-17T10:11:01Z', jobs=[first, completed])
    raw.history(request_record, final)
    for change in (pending, dict(entries=17), dict(entries=19), dict(active=False), dict(directory='absent'),
                   dict(permit_sha256=''), dict(command='different'), dict(jobs=[first, completed, completed]),
                   dict(jobs=[queued, completed]), dict(checked_utc='2026-12-17T10:10:01Z')):
        with pytest.raises(ValueError):
            raw.history(request_record, final | change)
    for change in (dict(state='FAILED'), dict(exit_code='1:0'), dict(submitted_utc=first['submitted_utc']),
                   dict(started_utc='2026-12-17T09:00:00Z'), dict(ended_utc=None), dict(ended_utc='not a time')):
        with pytest.raises(ValueError):
            raw.history(request_record, final | dict(jobs=[first, completed | change]))


def test_seal_and_scheduled_order(request_record, monkeypatch):
    *_, bound = raw.contract()
    entries = [preflight_only(item, index + 600) for index, item in enumerate(bound.values())]
    attempts = sorted(entries, key=lambda item: item['begin']['id'])
    with pytest.raises(ValueError, match='B18'):
        raw.receipts(request_record, attempts, bound, float('inf'))
    bare = [sha(encode(entry)) for entry in attempts if entry['begin']['lane'] == 'bare']
    monkeypatch.setattr(raw, 'BARE_SHA', sha(encode(sorted(bare))))
    raw.receipts(request_record, attempts, bound, float('inf'))
    wrong = deepcopy(attempts)
    scheduled = [entry for entry in wrong if entry['begin']['lane'] == 'scheduled']
    scheduled[0]['end']['clock_brackets'] = scheduled[1]['end']['clock_brackets']
    for bad in (attempts[:-1], attempts + attempts[:1], wrong):
        with pytest.raises(ValueError):
            raw.receipts(request_record, bad, bound, float('inf'))
    with pytest.raises(ValueError, match='lane'):
        raw.receipts(request_record | dict(scheduled_order=request_record['scheduled_order'][::-1]),
                     attempts, bound, float('inf'))
