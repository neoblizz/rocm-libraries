"""Usage: PYTHONPATH=tools python3 -B -m pytest -q tools/splitx/test_audit.py"""

from collections import Counter
from copy import deepcopy

import pytest

from graph_origami.evidence import sha
from splitx.audit import ADJUSTED, initial_gate, inputs, process, published
from splitx.protocol import AMENDMENT, FIRST, OUT, plan, read
from splitx.trace import verify
from splitx.workspace import DENSE_LIMIT, workspace


def test_workspace_design_and_code_pins():
    _, permit = inputs(ADJUSTED)
    assert permit['approved']['workspace'] == AMENDMENT
    assert permit['code_pin'] == ADJUSTED


def test_initial_evidence():
    result = initial_gate(plan())
    assert len(result['passed']) == 13
    assert Counter(result['refused'].values()) == {
        'support-status-3': 4, 'pre-dispatch-workspace': 8, 'initial-warning-quarantine': 1}


def test_two_workspace_bounds_are_distinct():
    frame = plan()
    sizes = {row['index']: workspace(row, frame['limit']) for row in frame['rows'] if row['arch'] == 'gfx942'}
    assert {index for index, item in sizes.items() if not item['within_gsu_limit']} == {119, 83, 3, 35}
    assert {index for index, item in sizes.items() if not item['within_budget']} == {119}
    for index in (33, 84):
        assert sizes[index]['within_gsu_limit'] and sizes[index]['within_budget']
        assert sizes[index]['partial_store_bytes'] == DENSE_LIMIT < sizes[index]['allocation_bytes']
        assert sizes[index]['post_read_bytes'] == DENSE_LIMIT


@pytest.mark.parametrize('fault', ['wrong-case', 'partial', 'ordinal', 'missing', 'repeat', 'late'])
def test_replay_validates_attempt_pairs(fault):
    frame = plan()
    attempts = read(OUT / 'initial.json')['attempts']
    until = published(AMENDMENT, FIRST) + 1
    if fault == 'wrong-case':
        attempts[0]['end'] = deepcopy(attempts[1]['end'])
    elif fault == 'partial':
        attempts[0]['end']['stdout'].pop()
    elif fault == 'ordinal':
        attempts[0]['begin']['attempt'] = 1
    elif fault == 'missing':
        attempts.pop()
    elif fault == 'repeat':
        attempts.append(deepcopy(attempts[0]))
    else:
        until = published(FIRST, FIRST)
    with pytest.raises(ValueError):
        process(frame, FIRST, until, attempts)


@pytest.mark.parametrize('marker', ['PICK 1', 'SPACE 1', 'KERNEL 1 1', 'PACK 0', 'PACK 1 0', 'PACK 1 1',
                                    'GATE exact', 'GATE rows', 'GATE cols', 'END'])
def test_rehashed_transcript_is_not_authentication(marker):
    frame = plan()
    attempt = next(item for item in read(OUT / 'initial.json')['attempts'] if item['end']['state'] == 'complete')
    row = next(item for item in frame['rows'] if item['id'] == attempt['begin']['id'])
    end = attempt['end']
    lines = end['stdout']
    position = next(index for index, line in enumerate(lines) if line.startswith(marker))
    lines[position] = lines[position][:-1] + ('1' if lines[position][-1] == '0' else '0')
    end['stdout_sha256'] = sha(('\n'.join(lines) + '\n').encode())
    with pytest.raises(ValueError):
        verify(frame, row, end)
