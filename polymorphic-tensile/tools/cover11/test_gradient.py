"""Usage: tools/cover11/cpu.sh python3 -B -m pytest -q tools/cover11/test_gradient.py."""

import pytest

from cover11 import census, gradient, inventory, wire
from graph_origami.evidence import parse, sha


@pytest.fixture
def proof():
    plan = parse((census.OUT / 'x2ga-plan.json').read_bytes())
    text = (census.OUT / 'x2ga-packets.tsv').read_text()
    return plan, text


def test_gradient_output_bound_in_both_launches(proof):
    plan, text = proof
    assert sha(text.encode()) == 'c9892a7916e7a9c02ef95ccf017c0b7ae223b4d8cf1b1641d65685e3d7553580'
    assert wire.abi(plan) == 'abi2g'
    arms = wire.bind(plan, text)
    assert len({row['body'] for row in plan['rows']}) == len(arms) == 2
    edges = set()
    for row in plan['rows']:
        cell = row['cell']
        edges.add(bool(cell['M'] % cell['MT0'] or cell['N'] % cell['MT1']))
        direct, = arms[row['id']]['S']['launches']
        split, post = arms[row['id']]['T']['launches']
        assert direct['space'] == 0
        assert split['space'] == post['space'] == 8 * (row['tiles'] * cell['MT0'] * cell['MT1'] + cell['N'])
        assert direct['raw'][28:30] == split['raw'][28:30] == post['raw'][6:8] == [5, 0]
        assert [len(packet['raw']) * 4 for packet in (direct, split, post)] == [160, 160, 120]
    assert edges == {False, True}


@pytest.mark.parametrize('post,offset', [(0, 28), (0, 30), (1, 6)])
def test_reject_retagged_gradient_output(proof, post, offset):
    frame, text = proof
    lines = text.splitlines()
    for index, line in enumerate(lines):
        words = line.split()
        if int(words[4]) == post:
            data = bytearray.fromhex(words[-1])
            data[offset * 4] ^= 1
            words[-1] = data.hex()
            lines[index] = ' '.join(words)
            break
    with pytest.raises(ValueError, match='packet'):
        wire.bind(frame, '\n'.join(lines))


@pytest.mark.parametrize('field,bad', [('gradient', 'A'), ('bias_workspace', 0), ('bias_bytes', 0)])
def test_reject_bad_side_output_metadata(proof, field, bad):
    frame, text = proof
    frame['rows'][0][field] = bad
    with pytest.raises(ValueError, match='side output'):
        wire.bind(frame, text)


def test_gradient_requires_b_source_and_no_aux_input():
    problem = dict(aType='BFloat16', bType='BFloat16', cType='BFloat16', dType='BFloat16', computeType='Float',
                   computeInputTypeA='BFloat16', computeInputTypeB='BFloat16', transA=False, transB=True,
                   stridedBatched=True, groupedGemm=False, useGradient=True, useBias=1, biasSrcWhiteList=[1],
                   biasDataTypeWhiteList=['Float', 'BFloat16'], activationType='None', useScaleAlphaVec=True,
                   useE=False, useScaleAB='', useScaleCD=False)
    assert inventory.types(problem, 'x2g') == ('bf16',) * 3
    for bad in [dict(useE=True), dict(useGradient=False), dict(biasSrcWhiteList=[0]), dict(transB=False),
                dict(computeInputTypeA='Half'), dict(biasDataTypeWhiteList=['Float'])]:
        with pytest.raises(ValueError, match='B gradient'):
            inventory.types(problem | bad, 'x2g')


@pytest.mark.parametrize('depth', [128, 160, 254, 256, 1024, 2050])
def test_exact_pattern_in_integer_units(depth):
    count = 1 << (depth.bit_length() - 1)
    left = [1 + (inner >= depth - count // 2) for inner in range(depth)]
    right = [(-1 if inner < (depth - count) // 2 else 1) * (3 - value) for inner, value in enumerate(left)]
    assert sum(first * second for first, second in zip(left, right, strict=True)) == 2 * count
    assert 2 * sum(right) == 3 * count


def test_bf16_preserves_pressure_and_native_post_before_refill():
    bill = dict(pressure=0.5, refill=dict(cycles=2, total=14))
    cycles = [9, 9, 10, 12, 10, 12, 14]
    assert gradient.project(cycles, bill) == [10, 12, 12, 14]
    with pytest.raises(ValueError, match='different-helper'):
        gradient.project(cycles, dict(bill, pressure=None))
    for index in (4, 5, 6):
        changed = list(cycles)
        changed[index] += 1
        with pytest.raises(ValueError, match='different-helper'):
            gradient.project(changed, bill)
