"""Usage: PYTHONPATH=tools python3 -B -m pytest -q tools/splitx/test_primary.py (CPU only)."""

from copy import deepcopy
from datetime import datetime, timezone

import pytest

from graph_origami.evidence import encode, sha
from splitx import primary
from splitx.audit import published
from splitx.primary import (CASE, DIGEST, LOSS, PERMIT, REASON, ROOT, acquired, contract, decisions,
                            quarantine, read)
from splitx.score import join, panels


@pytest.fixture(scope='module')
def registered():
    return contract()


def interrupted():
    return {key: read(ROOT / 'interrupted' / f'{CASE}.0000.{key}.json') for key in ('begin', 'end')} | dict(stderr='')


def test_only_the_published_attempt_is_quarantined(registered):
    bound = registered[-1]
    entry = interrupted()
    assert sha(encode(entry)) == DIGEST
    assert quarantine([entry], bound[CASE]) == REASON
    for entries in ([], [entry, entry], [entry | dict(stderr='new')],
                    [entry | dict(end=entry['end'] | dict(clock_brackets=[]))]):
        with pytest.raises(ValueError, match='changed or repeated'):
            quarantine(entries, bound[CASE])
    with pytest.raises(ValueError, match='binding'):
        quarantine([entry], bound[next(key for key in bound if key != CASE)])


def test_no_second_file_pair_even_for_the_quarantine(registered, monkeypatch, tmp_path):
    monkeypatch.setattr(primary, 'DATA', tmp_path)
    directory = tmp_path / 'runs/measure/bare'
    directory.mkdir(parents=True)
    (directory.parent / 'scheduled').mkdir()
    for key in ('begin', 'end'):
        (directory / f'{CASE}.0000.{key}.json').write_bytes(encode(interrupted()[key]))
    assert acquired(registered[-1]) == [interrupted()]
    (directory / f'{CASE}.0001.begin.json').write_bytes(b'{}\n')
    with pytest.raises(ValueError, match='unexpected lane file'):
        acquired(registered[-1])


def preflight_only(bound, ordinal):
    def instant(offset):
        seconds = published(LOSS, PERMIT) + 10 * ordinal + offset
        return datetime.fromtimestamp(seconds, timezone.utc).isoformat(timespec='microseconds')

    def bracket(offset):
        return dict(workstation_start=instant(offset), device_node=instant(offset), workstation_end=instant(offset))

    begin = bound | dict(attempt=0, started_utc=instant(2))
    end = dict(state='preflight-failed', rc=None, before=None, after=None, launched_utc=None,
               ended_utc=instant(3), stdout=[], stdout_sha256=sha(b''), stderr_sha256=sha(b''),
               clock_brackets=[bracket(1), bracket(4)], begin_sha256=sha(encode(begin)))
    return dict(begin=begin, end=end, stderr='')


def test_b15_is_null_but_still_priced_and_in_denominator(registered):
    frame, gate, freeze, _, bound = registered
    attempts = [interrupted()] + [preflight_only(item, index) for index, item in enumerate(bound.values())
                                  if item['id'] != CASE]
    until = published(LOSS, PERMIT) + 1000
    passed, refused = decisions(frame, gate, bound, attempts, until)
    assert not passed and len(refused) == 21 and refused[CASE] == REASON
    rows = join(frame, gate, freeze, dict(track='P', passed=passed, refused=refused))
    lost, = [row for row in rows if row['id'] == CASE]
    assert lost['observed'] is None and lost['floor'] is None and 'ratios' not in lost
    assert lost['prices'] == freeze['forecasts'][CASE]['delta_pct']
    groups = panels(rows)['gfx942']
    assert groups['under']['registered'] == 4 and groups['overall']['registered'] == 25
    assert not groups['overall']['units']
    for invalid in (attempts[1:], attempts[:-1], attempts + [attempts[0]], attempts + [attempts[-1]]):
        with pytest.raises(ValueError):
            decisions(frame, gate, bound, invalid, until)
    for index in range(1, len(attempts)):
        invalid = deepcopy(attempts)
        del invalid[index]['end']['clock_brackets']
        with pytest.raises(ValueError, match='unbracketed'):
            decisions(frame, gate, bound, invalid, until)
