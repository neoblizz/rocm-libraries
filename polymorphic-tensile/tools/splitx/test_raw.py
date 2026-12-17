"""Usage: PYTHONPATH=tools python3 -B -m pytest -q tools/splitx/test_raw.py (CPU only)."""

from copy import deepcopy
from datetime import datetime, timedelta

import pytest

from graph_origami.evidence import encode, sha, verified
from splitx import raw
from splitx.protocol import canonical
from splitx.test_primary import preflight_only


@pytest.fixture(scope='module')
def request_record():
    return canonical(verified(raw.ROOT / 'reallocation.json', raw.REALLOCATION))


@pytest.fixture
def one_minute(request_record):
    pending = request_record['submitted']
    first, queued = pending['jobs']
    completed = queued | dict(state='COMPLETED', started_utc='2026-12-17T10:10:00Z', ended_utc='2026-12-17T10:11:00Z')
    return pending | dict(active=0, entries=18, checked_utc='2026-12-17T10:11:01Z', jobs=[first, completed])


def test_only_the_complete_second_history(request_record, one_minute):
    pending = request_record['submitted']
    queued = pending['jobs'][1]
    final = one_minute
    first, completed = final['jobs']
    assert raw.history(request_record, final) == timedelta(minutes=1)
    for change in (pending, dict(entries=17), dict(entries=19), dict(active=False), dict(directory='absent'),
                   dict(permit_sha256=''), dict(command='different'), dict(jobs=[first, completed, completed]),
                   dict(jobs=[queued, completed]), dict(checked_utc='2026-12-17T10:10:01Z')):
        with pytest.raises(ValueError):
            raw.history(request_record, final | change)
    for change in (dict(state='FAILED'), dict(exit_code='1:0'), dict(submitted_utc=first['submitted_utc']),
                   dict(started_utc='2026-12-17T09:00:00Z'), dict(ended_utc=None), dict(ended_utc='not a time')):
        with pytest.raises(ValueError):
            raw.history(request_record, final | dict(jobs=[first, completed | change]))


@pytest.fixture(scope='module')
def synthetic():
    *_, bound = raw.contract()
    entries = [preflight_only(item, index + 600) for index, item in enumerate(bound.values())]
    attempts = sorted(entries, key=lambda item: item['begin']['id'])
    bare = [sha(encode(entry)) for entry in attempts if entry['begin']['lane'] == 'bare']
    return bound, attempts, sha(encode(sorted(bare)))


def test_seal_and_scheduled_order(request_record, one_minute, synthetic, monkeypatch):
    bound, attempts, digest = synthetic
    one_minute['jobs'][1]['started_utc'] = '2026-12-17T10:07:00Z'
    with pytest.raises(ValueError, match='B18'):
        raw.receipts(request_record, one_minute, attempts, bound, float('inf'))
    monkeypatch.setattr(raw, 'BARE_SHA', digest)
    raw.receipts(request_record, one_minute, attempts, bound, float('inf'))
    wrong = deepcopy(attempts)
    scheduled = [entry for entry in wrong if entry['begin']['lane'] == 'scheduled']
    scheduled[0]['end']['clock_brackets'] = scheduled[1]['end']['clock_brackets']
    for bad in (attempts[:-1], attempts + attempts[:1], wrong):
        with pytest.raises(ValueError):
            raw.receipts(request_record, one_minute, bad, bound, float('inf'))
    with pytest.raises(ValueError, match='lane'):
        raw.receipts(request_record | dict(scheduled_order=request_record['scheduled_order'][::-1]),
                     one_minute, attempts, bound, float('inf'))


def test_r39_elapsed_lower_bound(request_record, one_minute, synthetic, monkeypatch):
    bound, original, digest = synthetic
    monkeypatch.setattr(raw, 'BARE_SHA', digest)
    attempts = deepcopy(original)
    with pytest.raises(ValueError, match='exceed allocation duration'):
        raw.receipts(request_record, one_minute, attempts, bound, float('inf'))

    clocks = {entry['begin']['id']: entry['end']['clock_brackets'] for entry in attempts}
    opening = clocks[request_record['scheduled_order'][0]][0]
    closing = clocks[request_record['scheduled_order'][-1]][1]
    start = datetime.fromisoformat(opening['workstation_end'])
    end = datetime.fromisoformat(closing['workstation_start'])
    assert end - start == timedelta(seconds=193)
    opening['workstation_start'] = (start - timedelta(seconds=14)).isoformat(timespec='microseconds')
    closing['workstation_end'] = (end + timedelta(seconds=14)).isoformat(timespec='microseconds')
    closing['workstation_start'] = (end + timedelta(microseconds=1)).isoformat()
    final = one_minute
    final['jobs'][1]['started_utc'] = '2026-12-17T10:07:49Z'
    assert raw.receipts(request_record, final, attempts, bound, float('inf')) == dict(
        scheduler=191000000, workstation_lower=193000001, tolerance=2000001)
    closing['workstation_start'] = (end + timedelta(microseconds=2)).isoformat()
    with pytest.raises(ValueError, match='exceed allocation duration'):
        raw.receipts(request_record, final, attempts, bound, float('inf'))
