"""Usage: tools/cover11/cpu.sh python3 -B -m pytest -q tools/cov12/test_joint.py."""

import pytest

from cov12 import joint
from eval12.screen import components
from graph_origami.evidence import parse


def test_bridge_via_two_unselected_aliases():
    old = [('1', 'left', 'p', 't'), ('2', 'right', 'q', 'u')]
    links = [('3', 'left', 'x', 'y'), ('4', 'different', 'y', 'q')]
    for edge in links:
        result = joint.bridges(components(old), components(old + [edge]), old, [edge])
        assert result['shared_tokens'] == 1 and result['old_components'] == result['components'] == 2
    with pytest.raises(ValueError, match='bridge'):
        joint.bridges(components(old), components(old + links), old, links)


def test_representative_may_change_without_bridge():
    old = [('2', 'right', 'q', 'u')]
    extra = [('1', 'right', 'new', 'new')]
    before, after = components(old), components(old + extra)
    assert before['2'] != after['2']
    assert joint.bridges(before, after, old, extra)['bridges'] == 0


def test_joint_additions_frozen():
    result = parse(joint.OUT.read_bytes())
    first, second = joint.additions()
    assert len(first) == 232 and len(second) == 651
    assert result['inputs'][joint.CATALOG.name] == joint.DIGEST
    assert result['joint']['bridges'] == result['peer']['bridges'] == 0
