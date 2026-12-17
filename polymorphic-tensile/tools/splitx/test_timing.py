"""Usage: PYTHONPATH=tools python3 -B -m pytest -q tools/splitx/test_timing.py (CPU only)."""

from copy import deepcopy
import sys

import pytest

from graph_origami.evidence import sha
from splitx.audit import initial_gate
from splitx.clock import exchange
from splitx.prepare import decision
from splitx.protocol import (OUT, PLAN, approval_time, check_authorization, envelope, plan, read,
                             timestamp, validate_clock)
from splitx.trace import verify


PIN = 'a' * 40
LINE = 'APPROVED freeze ' + PIN
ISSUED = '2026-12-17T06:01:02Z'
PAIR = LINE + '\nissued ' + ISSUED


@pytest.mark.parametrize('text', [LINE, LINE + '0\nissued ' + ISSUED, PAIR.replace(PIN, PIN[:11]),
                                  'NOT ' + PAIR, PAIR + '\n' + PAIR, PAIR.replace('Z', ''),
                                  PAIR.replace('freeze', 'panel'), PAIR.replace('issued', 'planned')])
def test_exact_approval_required(text):
    with pytest.raises(ValueError):
        decision(text, PIN, 0)


def test_issuance_and_clock_source():
    stamp = decision(PAIR, PIN, 0) | dict(created_utc='2026-12-17T06:01:03.000000+00:00')
    assert stamp['lines_sha256'] == sha(PAIR.encode())
    check_authorization(stamp, PIN)
    with pytest.raises(ValueError):
        decision(PAIR, PIN, approval_time(ISSUED) + 1)
    for changed in [dict(clock='compute'), dict(approval_sha256='b' * 64), dict(issued_utc='2026-12-17T06:01:04Z')]:
        with pytest.raises(ValueError):
            check_authorization(stamp | changed, PIN)
    with pytest.raises(ValueError):
        envelope('measure', {}, PIN, dict(plan_sha256=PLAN), dict(passed={'case': 1}), None)


def test_clock_round_trip():
    script = 'from splitx.collect import bracket; print(bracket("bare")); print(bracket("scheduled"))'
    assert exchange([sys.executable, '-B', '-c', script]) == 0


def test_remote_clock_lag_is_bounded_not_rewritten():
    def moment(sec):
        return f'2026-12-17T06:0{sec // 60}:{sec % 60:02}.000000+00:00'

    def bracket(start):
        return dict(workstation_start=moment(start), device_node=moment(start - 52), workstation_end=moment(start + 1))

    head = dict(lane='bare', started_utc=moment(68), permit=dict(authorization=dict(created_utc=moment(63))))
    clocks = [bracket(119), bracket(125)]
    end = timestamp(moment(72))
    assert validate_clock(clocks, head, end) == timestamp(moment(126))
    with pytest.raises(ValueError):
        validate_clock(clocks, head, end, until=timestamp(moment(126)))
    with pytest.raises(ValueError):
        validate_clock(clocks, head | dict(lane='local'), end)
    for invalid in [clocks[:1], clocks[::-1], [bracket(114), clocks[1]], [bracket(121), clocks[1]],
                    [clocks[0], bracket(122)], [clocks[0], clocks[1] | dict(workstation_end=moment(141))]]:
        with pytest.raises(ValueError):
            validate_clock(invalid, head, end)


@pytest.fixture(scope='module')
def synthetic_run():
    frame = plan()
    original = initial_gate(frame)
    case, gate = next(iter(original['passed'].items()))
    row = next(row for row in frame['rows'] if row['id'] == case)
    receipt = next(entry for entry in read(OUT / 'initial.json')['attempts'] if entry['begin']['id'] == case)
    lines = [line for line in receipt['end']['stdout'] if not line.startswith(('GATE ', 'END '))]
    counts = [1, 1]
    for block in range(8):
        for slot, arm in enumerate([1, 0, 0, 1] if block % 2 else [0, 1, 1, 0]):
            counts[arm] += 52
            lines.append(f'SLOT {block} {slot} {arm} 48 {counts[arm]} {arm * counts[arm]} 1.000000000 0.250000000')
    lines.append('END 833 0 833 833')
    return frame, row, gate, dict(stdout=lines, rc=0, state='complete')


def test_full_abba_schedule(synthetic_run):
    frame, row, gate, end = synthetic_run
    result = verify(frame, row, end, gate)
    assert result['blocks'] == [[[1., 1.], [1., 1.]]] * 8
    assert result['host_over_event'] == [.25] * 32


@pytest.mark.parametrize('fault', ['arm', 'count', 'packet', 'uid', 'index', 'device', 'missing-slot',
                                   'duplicate-slot', 'zero', 'partial-end', 'post'])
def test_timed_receipt_must_match_capture(synthetic_run, fault):
    frame, row, gate, end = deepcopy(synthetic_run)
    lines = end['stdout']
    start = next(index for index, line in enumerate(lines) if line.startswith('SLOT '))
    if fault == 'arm':
        lines[start + 4] = lines[start + 4].replace('1 0 1 48', '1 0 0 48')
    elif fault == 'count':
        lines[start] = lines[start].replace(' 53 ', ' 49 ')
    elif fault == 'packet':
        gate['packets'][2] = '0' * 64
    elif fault in ('index', 'uid'):
        gate[fault] = None
    elif fault == 'device':
        gate['device']['runtime'] += 1
    elif fault == 'missing-slot':
        lines.pop(start + 7)
    elif fault == 'duplicate-slot':
        lines.insert(start, lines[start])
    elif fault == 'zero':
        lines[start] = lines[start].replace('1.000000000', '0.000000000')
    elif fault == 'partial-end':
        lines.pop()
    else:
        lines.pop(start - 1)
    with pytest.raises(ValueError):
        verify(frame, row, end, gate)
