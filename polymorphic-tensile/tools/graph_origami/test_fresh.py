"""Usage: PYTHONPATH=tools python3 -m pytest tools/graph_origami/test_fresh.py. No GPU."""

import pytest

from graph_origami import device, fresh
from graph_origami.evidence import encode, parse, sha


def test_registered_exclusions_and_plan():
    frame = device.frame()
    excluded = frame['exclusions']
    assert len(frame['kernels']) == 8 and frame['strata'] == {'active': 7, 'inactive': 2}
    assert [row['equality'] for row in frame['rows']] == [
        item['candidate'] for item in frame['attempts'] if not item['excluded']]
    assert len(set(row['equality']['problem'] for row in frame['rows'])) == 9
    assert parse(device.BUILD.read_bytes())['plan'] == device.plan(frame)
    for row in frame['rows']:
        kernel = frame['kernels'][row['uid']]
        assert row['equality']['problem'] not in excluded['problems']
        assert row['equality']['macro'] not in excluded['macros']
        assert row['uid'] not in excluded['uids'] and kernel['index'] not in excluded['indices']
        assert kernel['symbol_sha256'] not in excluded['symbols']
        assert fresh.case_for(row['equality'], kernel) == row


def test_cannot_launch_before_publication(monkeypatch):
    monkeypatch.setattr(device, 'locked', lambda *_: pytest.fail('GPU call'))
    for stage in ('gate', 'measure'):
        with pytest.raises(ValueError, match='published'):
            device.run(stage, None, None)


def test_changed_frozen_pin_or_plan_is_not_executable():
    panel = device.frame()
    build = device.BUILD.read_bytes()
    receipt = dict(build_sha256=sha(build), frame_sha256=sha(encode(panel)), plan_sha256=sha(encode(device.plan(panel))))
    rows = panel['rows']
    device.verify_plan(dict(receipt=receipt, rows=rows), panel, build)
    for field in ('uid', 'source_index', 'edit', 'family'):
        corrupt = [dict(rows[0], **{field: str(rows[0][field]) + '1'}), *rows[1:]]
        with pytest.raises(ValueError):
            device.verify_plan(dict(receipt=receipt, rows=corrupt), panel, build)
    with pytest.raises(ValueError):
        device.verify_plan(dict(receipt=dict(receipt, plan_sha256='0' * 64), rows=rows), panel, build)


def test_packet_and_timing_verifier():
    spec = next(iter(device.plan(device.frame()).values()))
    rows, cols, depth, _, index, uid, symbol, groups, word, calls = spec
    lines = ['DEVICE gfx1201 32 70226015 70226015 2520000', f'PICK {index} {uid} {symbol}']
    for pattern in ('exact', 'rows', 'cols', 'general'):
        checksum = device.exact_digest(rows, cols, depth) if pattern == 'exact' else 'a' * 64
        for arm in (0, 1):
            if pattern == 'exact':
                lines.append(f'BIND {arm} 152 {1 if arm else word} {0x08010008} {groups} {groups * 128} 1 1 128 1 1')
            lines.append(f'GATE {pattern} {arm} 0 {rows * cols} {checksum}')
    assert device.verify([*lines, 'END'], spec, False) == ([], [])
    for block in range(10):
        for slot in range(4):
            arm = int(slot in (1, 2)) ^ (block % 2)
            lines.append(f'SLOT {block} {slot} {arm} {calls} 10.000000000 1.000000000')
    lines.append('END')
    blocks, host = device.verify(lines, spec, True)
    assert len(blocks) == 10 and host == [.1] * 40
    for position, replacement in [(1, lines[1][:-2]), (4, lines[2]), (7, lines[7].replace('1 0 ', '1 1 ')),
                                  (-3, lines[-2]), (-2, lines[-2].replace('10.', '0.')),
                                  (-2, lines[-2].replace('10.', 'NaN')), (-2, lines[-2] + ' junk')]:
        corrupt = lines.copy()
        corrupt[position] = replacement
        with pytest.raises(ValueError):
            device.verify(corrupt, spec, True)
    for invalid in (lines[:-1], lines + ['END']):
        with pytest.raises(ValueError):
            device.verify(invalid, spec, True)
    for source, replacement in [(' 152 ', ' 105 '), (str(0x08010008), '4294967304'),
                                (str(0x08010008), '8'), (str(0x08010008), '０' + str(0x08010008)),
                                (f' {groups * 128} 1 1 ', f' 1 {groups * 128} 1 '),
                                (f'rows 1 0 {rows * cols}', 'rows 1 0 1'),
                                ('cols 0 0 ', f'cols 0 {rows * cols} ')]:
        broken = [line.replace(source, replacement) for line in lines]
        assert broken != lines
        with pytest.raises(ValueError):
            device.verify(broken, spec, True)
