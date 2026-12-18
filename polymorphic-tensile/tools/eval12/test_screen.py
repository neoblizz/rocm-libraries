"""Usage: tools/cover11/cpu.sh python3 -B -m pytest -q tools/eval12."""

import pytest

from eval12 import preflight, screen
from graph_origami.evidence import parse


ROWS = [dict(id='case', index=17, natural=2, parts=1)]
GOOD = b'case S 17 17 1 1 1 1 2\ncase T 17 17 1 1 1 1 1\n'


def test_two_sided_identity():
    assert preflight.endpoints(ROWS, GOOD) == ({}, {'11111': 2})
    for data in (GOOD + GOOD, GOOD[:GOOD.index(b'case T')], GOOD.replace(b'2\n', b'3\n')):
        with pytest.raises(ValueError):
            preflight.endpoints(ROWS, data)


@pytest.mark.parametrize('pos', [3, 4, 5, 6, 7])
def test_every_veto_removes_whole_pair(pos):
    first, second = GOOD.splitlines()
    fields = second.split()
    fields[pos] = b'0'
    denied, signatures = preflight.endpoints(ROWS, first + b'\n' + b' '.join(fields))
    assert denied['case'][0][0] == 'T' and signatures['11111'] == 1


def test_indirect_alias_and_order():
    entries = [('5', 'a', 'first', 'trim'), ('7', 'a', 'padded', 'short'),
               ('2', 'b', 'short', 'final'), ('9', 'z', 'different', 'clean')]
    lookup = screen.components(entries)
    assert lookup == screen.components(entries[::-1]) == {'2': '2', '5': '2', '7': '2', '9': '9'}
    choices = [dict(id=uid, uid='0u' + uid, problem=uid, logic_file=name)
               for uid, name in [('2', 'one'), ('5', 'one'), ('7', 'two'), ('9', 'two')]]
    selection = screen.choose('removals', choices, lookup, set(), set())
    assert len(selection) == 2 and selection == screen.choose('removals', choices[::-1], lookup, set(), set())
    assert screen.choose('removals', choices, lookup, {'2'}, {'9'}) == []


def test_reservation_contract():
    audit = parse(screen.RECEIPT.read_bytes())
    assert not any(audit['joint']['hits'].values())
    assert sum(value['n'] for value in audit['reserved'].values()) == audit['joint']['components'] == 5021
    assert {key: value['n'] for key, value in audit['reserved'].items()} == {
        'K2': 32, 'packed': 52, 'mixed': 1, 'removals': 1000, 'non_fp8': 0,
        'clip2': 200, 'clip3': 200, 'native': 1024, 'scalar': 512, 'parent': 2000}
