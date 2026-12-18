"""Usage: tools/cover11/cpu.sh python3 -m pytest -q tools/cover11/test_wire.py."""

import pytest

from cover11 import census, wire
from graph_origami.evidence import parse, sha
from perfwave9.trace import decode


@pytest.fixture
def proof():
    return parse((census.OUT / 'x1a-plan.json').read_bytes()), (census.OUT / 'x1a-packets.tsv').read_text()


def test_match_normalized_packets_and_strided_transport(proof):
    frame, text = proof
    assert sha(text.encode()) == 'ded9120754d8a092d679d8b07964797ed66707dcada623b124c4cf0033d128d2'
    bound = wire.bind(frame, text)
    assert len(bound) == 18 and len(text.splitlines()) == 46
    assert len(wire.pack_input(frame).splitlines()) == 36
    sizes = set()
    for row in frame['rows']:
        arms = bound[row['id']]
        case, decoded, pairs = decode(wire.command(row, arms, ['ST']))
        assert case == row['id'] and set(decoded) == {'S', 'T'} and pairs == ['ST']
        for item in arms.values():
            assert item['mask'] == 3 and item['mode'] == 1 and item['effective'] == 0
            sizes.update(len(packet['raw']) * 4 for packet in item['launches'])
    assert {(row['scale_cd'], row['ga']) for row in frame['rows']} == {(False, 2), (False, 3), (True, 2)}
    assert sizes == {144, 160, 188, 204, 208}


@pytest.mark.parametrize('post,offset', [(False, 1), (False, 26), (False, 30), (True, 8), (True, 14)])
def test_reject_word_change_even_with_new_packet_hash(proof, post, offset):
    frame, text = proof
    lines = text.splitlines()
    scaled = {row['id'] for row in frame['rows'] if row['scale_cd']}
    for index, line in enumerate(lines):
        words = line.split()
        if words[0] in scaled and int(words[4]) == post:
            data = bytearray.fromhex(words[-1])
            data[4 * offset] ^= 1
            words[-1] = data.hex()
            lines[index] = ' '.join(words)
            break
    with pytest.raises(ValueError, match='packet'):
        wire.bind(frame, '\n'.join(lines))


def test_no_reinterpretation_of_the_second_operand(proof):
    frame, text = proof
    row = next(row for row in frame['rows'] if row['cell']['dtype'] != row['cell']['dtypeB'])
    row['cell']['dtypeB'] = row['cell']['dtype']
    with pytest.raises(ValueError, match='scale contract'):
        wire.bind(frame, text)


def test_scale_mode_is_bound_outside_the_equal_length_packets(proof):
    frame, text = proof
    assert wire.abi(frame) == 'abi1'
    row = frame['rows'][0]
    row['scale_ab'] = 'Vector'
    frame['kernels'][row['uid']]['scale_ab'] = 'Vector'
    with pytest.raises(ValueError, match='scale contract'):
        wire.bind(frame, text)
    row['release'] = 'VectorH'
    with pytest.raises(ValueError, match='mixed'):
        wire.pack_input(frame)
    assert wire.abi(dict(rows=[row])) == 'abi2v'


@pytest.mark.parametrize('tag,abi,count,lengths', [('x2va', 'abi2v', 8, {144, 188, 208}),
                                                   ('x2ia', 'abi2i', 7, {120, 156, 176})])
def test_separate_vector_and_integer_packet_contracts(tag, abi, count, lengths):
    frame = parse((census.OUT / (tag + '-plan.json')).read_bytes())
    text = (census.OUT / (tag + '-packets.tsv')).read_text()
    assert wire.abi(frame) == abi
    bound = wire.bind(frame, text)
    assert len(bound) == count
    assert {len(launch['raw']) * 4 for arms in bound.values() for item in arms.values()
            for launch in item['launches']} == lengths
    first = frame['rows'][0]
    if tag == 'x2va':
        assert first['scale_ab'] == 'Vector'
        first['scale_ab'] = 'Scalar'
        with pytest.raises(ValueError, match='scale contract'):
            wire.bind(frame, text)
    else:
        first['cell']['dtypeB'] = 'fp8'
        with pytest.raises(ValueError, match='integer transport'):
            wire.pack_input(frame)


@pytest.mark.parametrize('post,offset', [(0, 16), (1, 8)])
def test_integer_alpha_is_not_float_one(post, offset):
    frame = parse((census.OUT / 'x2ia-plan.json').read_bytes())
    lines = (census.OUT / 'x2ia-packets.tsv').read_text().splitlines()
    for index, line in enumerate(lines):
        words = line.split()
        if int(words[4]) == post:
            data = bytearray.fromhex(words[-1])
            assert data[4 * offset:4 * offset + 4] == bytes.fromhex('01000000')
            data[4 * offset:4 * offset + 4] = bytes.fromhex('0000803f')
            words[-1] = data.hex()
            lines[index] = ' '.join(words)
            break
    with pytest.raises(ValueError, match='packet'):
        wire.bind(frame, '\n'.join(lines))
