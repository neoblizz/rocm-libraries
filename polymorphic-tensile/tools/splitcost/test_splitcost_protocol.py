"""Usage: PYTHONPATH=tools python3 -B -m pytest -q tools/splitcost/test_splitcost_protocol.py."""

from copy import deepcopy
import hashlib
import struct

import pytest

from graph_origami.evidence import encode, sha
from splitcost.protocol import OUT, approval, plan, read, stage_frame, validate_pair, validate_permit
from splitcost.trace import ORDER, Transcript, arguments, packet, partial_digest, timed, verify
from splitx.protocol import uid_number
from splitx.trace import exact_digest


@pytest.fixture(scope='module')
def frame():
    return plan()


def probe(frame):
    return next(row for row in frame['rows'] if row['role'] == 'probe' and row['layout'] == 'NN')


def test_design(frame):
    for arch, panel in frame['panels'].items():
        expected = 27 if arch == 'gfx942' else 20
        rows = [row for row in frame['rows'] if row['arch'] == arch]
        probe_rows = [row for row in rows if row['role'] == 'probe']
        tests = [row for row in rows if row['role'] == 'test']
        assert len(probe_rows) == 12 and len(panel['kernels']) == expected + 2
        for key in ('body', 'macro', 'uid', 'symbol', 'source', 'problem'):
            assert {row[key] for row in probe_rows}.isdisjoint(row[key] for row in tests)
        for row in rows:
            assert (row['source'] == row['problem']) == row['exact']
            assert len(arguments(frame, row)) == 23
            if row['stratum'] == 'long4':
                assert row['parts'] == 4 and row['cell']['K'] >= 6144 and 2 * row['tiles'] < row['slots']
        assert len({row['body'] for row in tests if row['stratum'] == 'long4'}) == expected


def test_partial_reference():
    values = [(1 + row % 7) * (1 + col % 5) * 128 / 512
              for _ in range(4) for col in range(16) for row in range(32)]
    assert partial_digest(32, 16, 512, 4) == hashlib.sha256(struct.pack('<2048f', *values)).hexdigest()


def gate_lines(frame, row):
    height, width, _, depth = row['anchor']
    rows, cols, inner = [row['cell'][key] for key in ('M', 'N', 'K')]
    yield 'DEVICE gfx942 304 70200000 70200000 2100000'
    for arm in (0, 1):
        yield f"SOURCE {arm} {row['layout']} {height} {width} {depth} {rows} {cols} {inner}"
        for name in ('PICK', 'BIND'):
            yield f"{name} {arm} {row['index']} {uid_number(row['uid'])} {row['symbol']}"
        yield f"SPACE {arm} {arm * row['padded']}"
    for pattern in ('exact', 'rows', 'cols'):
        for arm in (0, 1):
            if pattern == 'exact':
                for post in range(arm + 1):
                    yield from packet(frame, row, arm, post)[:2]
            for trial in (0, 1):
                yield f'GATE {pattern} {arm} {trial} {rows * cols} 0 {exact_digest(rows, cols, inner)}'
        if pattern == 'exact':
            for omit in (0, 1):
                yield f"PARTIAL {omit} {row['parts'] * rows * cols} {partial_digest(rows, cols, inner, row['parts'])}"
    yield 'END 6 0 8 7 1'


@pytest.mark.parametrize('field', ['PICK 0', 'BIND 1', 'SPACE 1', 'PACK 1 0', 'PACK 1 1', 'SOURCE 0',
                                   'GATE rows', 'GATE cols', 'PARTIAL 0', 'PARTIAL 1', 'END'])
def test_gate(frame, field):
    row = probe(frame)
    lines = list(gate_lines(frame, row))
    end = dict(rc=0, state='complete', stdout=lines)
    result = verify(frame, row, end)
    assert result['source'] != result['problem'] and len(result['packets']) == 3
    index = next(index for index, line in enumerate(lines) if line.startswith(field))
    lines[index] = lines[index][:-1] + ('1' if lines[index][-1] != '1' else '0')
    with pytest.raises(ValueError):
        verify(frame, row, end)


def test_index_uid(frame):
    row = probe(frame)
    with pytest.raises(ValueError):
        arguments(frame, row | dict(index=row['index'] + 1))
    with pytest.raises((KeyError, ValueError)):
        arguments(frame, row | dict(uid=''))
    with pytest.raises(ValueError):
        arguments(frame, row | dict(layout='TN'))


def slots(calibration):
    counts = [1, 0, 1]
    if calibration:
        orders = ORDER
    else:
        orders = [(0, 1), (1, 0)] * 4
    for block, order in enumerate(orders):
        for slot, role in enumerate((*order, *order[::-1])):
            counts[role if calibration else 2 * role] += 52
            if calibration:
                counters = f'{counts[0]} {sum(counts[1:])} {counts[2]} {counts[1]}'
            else:
                counters = f'{counts[2 * role]} {role * counts[2]}'
            yield f"{'COMP' if calibration else 'SLOT'} {block} {slot} {role} 48 {counters} 3.070000000 2.000000000"
    yield f'END {counts[0]} 0 {sum(counts[1:])} {counts[2]} {counts[1]}'


@pytest.mark.parametrize('calibration', [True, False])
def test_missing_repeats(calibration):
    lines = list(slots(calibration))
    result = timed(Transcript(lines), calibration)
    assert len(result['blocks']) == (6 if calibration else 8)
    for broken in (lines[:-2] + lines[-1:], lines[1:], lines + [''], [lines[0].replace('3.070000000', 'nan'), *lines[1:]],
                   lines[:7] + [lines[7].replace(' 48 ', ' 46 ')] + lines[8:]):
        with pytest.raises(ValueError):
            timed(Transcript(broken), calibration)


def test_approval():
    pin = '0' * 40
    raw = f'APPROVED probe {pin}\nissued 2026-12-17T12:12:13Z\n'
    assert approval(raw, 'probe', pin)['step'] == 'probe'
    for text in ('', raw * 2, raw.replace('probe', 'gate'), raw.replace('Z', ''), raw.replace(pin, '0' * 11),
                 raw.replace(pin, pin + ' local only'), raw.replace('Z', 'Z local only')):
        with pytest.raises(ValueError):
            approval(text, 'probe', pin)


def test_independent_clock_domains():
    def stamp(minute, second):
        return f'2026-12-17T12:{minute:02}:{second:02}.000000+00:00'

    expected = dict(created_utc=stamp(10, 1), lane='bare')
    head = expected | dict(started_utc=stamp(9, 9), attempt=0)
    bounds = [dict(workstation_start=stamp(10, second), device_node=stamp(9, second),
                   workstation_end=stamp(10, second + 1)) for second in (8, 14)]
    end = dict(state='busy', launched_utc=None, ended_utc=stamp(9, 13), begin_sha256=sha(encode(head)),
               rc=None, before=None, after=None, stdout=[], stdout_sha256=sha(b''), stderr_sha256=sha(b''),
               clock_brackets=bounds)
    item = dict(begin=head, end=end, stderr='')
    assert validate_pair(item, expected, 0) == bounds[-1]
    for key in ('workstation_start', 'workstation_end', 'device_node'):
        broken = deepcopy(item)
        broken['end']['clock_brackets'][1][key] = stamp(9, 8)
        with pytest.raises(ValueError):
            validate_pair(broken, expected, 0)
    with pytest.raises(ValueError):
        validate_pair(item | dict(end=end | dict(launched_utc=stamp(9, 10))), expected, 0)


def test_union(frame):
    extra = stage_frame('s1-gate')['rows']
    assert len(extra) == 12 and stage_frame('probe')['rows'] == frame['rows'] + extra
    assert all(row['role'] == 'probe' and row['level'] in (-1, 3) for row in extra)
    assert {row['id'] for row in extra}.isdisjoint(row['id'] for row in frame['rows'])


def test_recorded_approval():
    permit = read(OUT / 'probe-gate-gfx942-permit.json')
    validate_permit(permit, 'probe-gate', 'gfx942')
    permit['approvals'][0]['lines_sha256'] = '0' * 64
    with pytest.raises(ValueError, match='invalid approval'):
        validate_permit(permit, 'probe-gate', 'gfx942')


def test_scheduled_stop(frame):
    original = [row for row in frame['rows'] if row['role'] == 'test']
    left = stage_frame('test-gate')['rows']
    moved = stage_frame('moved-gate')['rows']
    assert len(left) == 111 and len(moved) == 40
    assert left == [row for row in original if row['lane'] != 'scheduled']
    assert moved == [row | dict(lane='bare') for row in original if row['lane'] == 'scheduled']
    timed = stage_frame('test')['rows']
    assert sorted(row['id'] for row in timed) == sorted(row['id'] for row in left + moved)
    assert {row['lane'] for row in timed} == {'bare', 'local'}


@pytest.mark.parametrize(('sample', 'field', 'value'), [('before', 'mclk', '0Mhz'), ('after', 'sclk', '0Mhz'),
                                                       ('after', 'model', '0x74a1')])
def test_model_and_clock(sample, field, value):
    item = next(record for record in read(OUT / 'probe-gate-raw.json') if record['begin']['lane'] == 'bare')
    expected = {key: value for key, value in item['begin'].items() if key not in ('attempt', 'started_utc')}
    validate_pair(item, expected, 0)
    item['end'][sample][field] = value
    with pytest.raises(ValueError):
        validate_pair(item, expected, 0)
