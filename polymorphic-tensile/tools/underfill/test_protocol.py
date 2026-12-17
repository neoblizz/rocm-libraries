"""Usage: PYTHONPATH=tools python3 -B -m pytest -q tools/underfill/test_protocol.py. CPU only."""

from copy import deepcopy

import pytest

from graph_origami.evidence import encode, parse, sha
from splitx.protocol import read
from underfill.audit import replay
from underfill.protocol import REGISTRATION, approvals, gate_set, locked_plan, path, selection
from underfill.trace import arguments, dispatches, packet, roles, verify, verify_time
from splitcost.trace import Transcript


@pytest.fixture(scope='module')
def frame():
    return locked_plan()


def test_bad_approval():
    pin = 'b' * 40
    design = f'APPROVED probe {REGISTRATION}\nissued 2026-12-17T14:38:54Z\n'
    timing = f'APPROVED acquisition {pin}\nissued 2026-12-17T16:00:00Z\n'
    assert len(approvals('probe', 'gfx942', pin, design + timing)) == 2
    for malformed in ('', timing, design, design + timing * 2, design + timing.replace(pin, pin[:12]),
                      design + timing.replace('00Z', '99Z'), design + timing.replace('acquisition', 'panel')):
        with pytest.raises(ValueError):
            approvals('probe', 'gfx942', pin, malformed)


@pytest.mark.parametrize('arch,stage', [('gfx1201', 'probe'), ('gfx942', 'probe'), ('gfx942', 'panel')])
def test_unbound_timed_launch(frame, arch, stage):
    gate = gate_set(frame, stage, arch)
    case, rows, _, captures = next(selection(frame, stage, arch))
    assert captures == gate['passed'][case]
    row = rows[0]
    receipt = captures[row['id']]
    for key in ('uid', 'index', 'symbol', 'problem', 'body', 'packets', 'exact_sha256', 'device'):
        for bad in (receipt | {key: None}, {name: value for name, value in receipt.items() if name != key}):
            with pytest.raises((KeyError, TypeError, ValueError)):
                arguments(frame, row, bad)
    for bad in (row | dict(index=False), row | dict(uid='0'), row | dict(parts=3), row | dict(layout='NT')):
        with pytest.raises((KeyError, ValueError)):
            arguments(frame, bad, receipt)


def test_gate_contradiction(frame):
    _, rows, _, _ = next(selection(frame, 'panel-gate', 'gfx1201'))
    end = read(path('panel-gate', 'gfx1201', 'raw'))['attempts'][0]['end']
    verify(frame, rows, end)
    lines = end['stdout']
    first = next(line for line in lines if line.startswith('GATE rows 0 0 '))
    other = rows[0]['cell']['M']
    assert other != int(first.split()[4])
    for pos, line in enumerate(lines):
        if line.startswith('GATE rows 1 '):
            lines[pos] = ' '.join(line.split()[:4] + [str(other), '0', first.split()[-1]])
    with pytest.raises(ValueError, match='inconsistent output digest'):
        verify(frame, rows, end)


def test_archive_rejects_malformed_and_extra(frame):
    stage, arch = 'probe-gate', 'gfx1201'
    raw = read(path(stage, arch, 'raw'))
    permit = read(path(stage, arch))
    for tamper in ('chronology', 'partial', 'extra', 'uid', 'payload', 'incomplete', 'index', 'identity', 'swap'):
        copy = deepcopy(raw)
        attempts = copy['attempts']
        first = attempts[0]
        end = first['end']
        if tamper == 'chronology':
            end['clock_brackets'].reverse()
        elif tamper == 'partial':
            attempts.pop()
        elif tamper == 'extra':
            attempts.append(attempts[-1])
        elif tamper == 'swap':
            attempts.reverse()
        elif tamper in ('uid', 'index', 'identity'):
            first['begin']['args'][{'uid': 6, 'index': 5, 'identity': 7}[tamper]] = '0'
            end['begin_sha256'] = sha(encode(first['begin']))
        else:
            if tamper == 'payload':
                end['stdout'][1] += ' changed'
            else:
                end['stdout'].pop()
            end['stdout_sha256'] = sha(('\n'.join(end['stdout']) + '\n').encode())
        with pytest.raises(ValueError):
            replay(frame, permit, copy, 0, float('inf'))
    with pytest.raises(ValueError):
        parse(b'{"id":1,"id":1}')


def samples(frame, rows):
    arms = roles(rows)
    levels = len(arms)
    probe = levels == 7
    timed = rows[0]['arch'] == 'gfx942'
    blocks, hot = (7, 24) if probe else (8, 48)
    totals = [1] * levels
    lines = []
    for row, edit in arms:
        for arm, post in dispatches(row):
            if arm == edit:
                lines.extend(packet(frame, row, arm, post)[:2])
    sequence = 0
    for block in range(blocks):
        order = [(block + position) % levels for position in range(levels)]
        for slot, role in enumerate(order + order[::-1]):
            row, edit = arms[role]
            totals[role] += 4 + hot
            lines.append(f'SLOT {block} {slot} {role} {hot} {totals[role]} {edit * totals[role]} '
                         f'{(1 + edit) * 10}.000000000 1.000000000')
            if timed and slot < levels:
                totals[role] += 1
                for part in range(1 + edit):
                    groups, width = packet(frame, row, edit, part)[0].split()[-2:]
                    begin = 100000 * (1 + sequence)
                    lines.append(f'BUSY {block} {slot} {role} {part} {sequence} {sequence + 1} 9 22 {part + 100} '
                                 f'{begin} {begin + 10000} {groups} {width} 1 3 20000 4 5 6 0 0')
                    sequence += 1
    for total, (_, edit) in zip(totals, arms, strict=True):
        lines.append(f'END {total} {total * edit}')
    return lines


@pytest.mark.parametrize('arch,stage', [('gfx1201', 'probe'), ('gfx942', 'probe'), ('gfx942', 'panel')])
def test_synthetic_time(frame, arch, stage):
    _, rows, _, _ = next(selection(frame, stage, arch))
    lines = samples(frame, rows)

    def accept(sample):
        stream = Transcript(sample)
        record = verify_time(stream, frame, roles(rows))
        stream.finish()
        return record

    clean = accept(lines)
    assert len(clean['blocks']) == (7 if stage == 'probe' else 8)
    assert bool(clean['busy']) == (arch == 'gfx942')
    for bad in (lines[:-1], lines[1:], lines + ['EXTRA']):
        with pytest.raises(ValueError):
            accept(bad)
    if arch == 'gfx942':
        assert clean['busy'][0][0][0] == {'cycles': 20000, 'ns': 10000}
        index = next(pos for pos, line in enumerate(lines) if line.startswith('BUSY '))
        first = lines[index].split()
        for bad in (first[:-1], first + ['1'], first[:6] + ['999999'] + first[7:],
                    first[:10] + first[11:12] + first[11:], first[:12] + ['2'] + first[13:],
                    first[:14] + ['0'] * 8, first[:14] + ['-1'] + first[15:]):
            with pytest.raises(ValueError):
                accept(lines[:index] + [' '.join(bad)] + lines[index + 1:])
