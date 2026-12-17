"""Usage: PYTHONPATH=tools python3 -B -m pytest -q tools/splitx/test_protocol.py"""

from copy import deepcopy

import pytest

from graph_origami.evidence import encode, sha
from splitx.collect import records
from splitx.protocol import (FIRST, OUT, allocation, binding, command, envelope, placement, plan, read,
                             remaining, validate_pair)


def fixture():
    frame = plan()
    row = frame['rows'][0]
    build = read(OUT / 'devices.json')
    bound = binding(envelope('gate', build, FIRST), build, placement(frame)[row['id']], row,
                    command(frame, row, initial=True))
    start = '2026-12-17T06:38:00.000001+00:00'
    begin = bound | dict(started_utc=start, attempt=0)
    end = dict(begin_sha256=sha(encode(begin)), ended_utc='2026-12-17T06:38:00.000002+00:00',
               launched_utc=None, before=None, after=None, rc=None, stdout=[], stdout_sha256=sha(b''),
               stderr_sha256=sha(b''), state='busy')
    return bound, dict(begin=begin, end=end, stderr='')


def test_noncontiguous_malformed_and_duplicate(tmp_path):
    bound, entry = fixture()
    stem = bound['id'] + '.0000.'
    begin = tmp_path / (stem + 'begin.json')
    end = tmp_path / (stem + 'end.json')
    begin.write_bytes(encode(entry['begin']))
    end.write_bytes(encode(entry['end']))
    assert records(tmp_path, bound) == [entry]
    for raw in (b'not-json', b'{"attempt":0,"attempt":0}', encode(entry['begin'])[:-1]):
        begin.write_bytes(raw)
        with pytest.raises(ValueError):
            records(tmp_path, bound)
    begin.write_bytes(encode(entry['begin']))
    end.rename(tmp_path / (bound['id'] + '.0010.end.json'))
    with pytest.raises(ValueError):
        records(tmp_path, bound)


@pytest.mark.parametrize('part,field,value', [
    ('begin', 'attempt', False), ('begin', 'id', 'other'), ('begin', 'args', []),
    ('begin', 'image_sha256', '0' * 64), ('begin', 'lane', 'local'), ('begin', 'permit', {}),
    ('end', 'begin_sha256', '0' * 64), ('end', 'launched_utc', '2026-12-17T06:38:00.000001+00:00'),
    ('end', 'rc', 3), ('end', 'before', {}), ('end', 'after', {}),
    ('end', 'ended_utc', '2026-12-17T06:37:00.000001+00:00'), ('end', 'stdout_sha256', '0' * 64),
])
def test_busy_cannot_mask_launch_or_wrong_identity(part, field, value):
    bound, entry = fixture()
    altered = deepcopy(entry)
    altered[part][field] = value
    if part == 'begin':
        altered['end']['begin_sha256'] = sha(encode(altered['begin']))
    with pytest.raises(ValueError):
        validate_pair(altered, bound, 0)


def test_busy_output_or_overlapping_dates():
    bound, entry = fixture()
    ended = validate_pair(entry, bound, 0)
    with pytest.raises(ValueError):
        validate_pair(entry, bound, 0, ended)
    entry['end'].update(stdout=['DEVICE'], stdout_sha256=sha(b'DEVICE\n'))
    with pytest.raises(ValueError):
        validate_pair(entry, bound, 0)


def test_initial_gate_and_workspace_stops():
    frame = plan()
    build = read(OUT / 'devices.json')
    rows = {row['id']: row for row in frame['rows']}
    attempts = read(OUT / 'initial.json')['attempts']
    assert len(attempts) == len({entry['begin']['id'] for entry in attempts}) == 26
    allowed = remaining(frame)
    for entry in attempts:
        row = rows[entry['begin']['id']]
        identity = binding(envelope('gate', build, FIRST), build, placement(frame)[row['id']], row,
                           command(frame, row, initial=True))
        validate_pair(entry, identity, 0)
        lines = entry['end']['stdout']
        if row['id'] in allowed:
            assert lines[-2:] == [f'SPACE 1 {allocation(row)}', 'REJECT workspace']
            assert not any(line.startswith(('KERNEL', 'GATE', 'PACK', 'SLOT')) for line in lines)
    assert len(allowed) == 42
    assert len(set(allowed).intersection(entry['begin']['id'] for entry in attempts)) == 8
