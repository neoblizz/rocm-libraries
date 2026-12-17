"""Usage: PYTHONPATH=tools python3 -m pytest tools/graph_origami/test_fresh.py. No GPU."""

import pytest

from graph_origami import device, fresh
from graph_origami.evidence import parse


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


def test_packet_and_timing_verifier():
    spec = next(iter(device.plan(device.frame()).values()))
    rows, cols, depth, _, index, uid, symbol, groups, word, calls = spec
    lines = ['DEVICE gfx1201 32 70226015 70226015 2520000', f'PICK {index} {uid} {symbol}']
    for pattern in ('exact', 'rows', 'cols', 'general'):
        checksum = device.exact_digest(rows, cols, depth) if pattern == 'exact' else 'a' * 64
        for arm in (0, 1):
            if pattern == 'exact':
                lines.append(f'BIND {arm} 208 {1 if arm else word} 65544 {groups} {groups * 128} 1 1 128 1 1')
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
