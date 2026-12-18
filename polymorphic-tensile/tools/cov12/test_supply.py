"""Usage: tools/cover11/cpu.sh python3 -B -m pytest -q tools/cov12/test_supply.py."""

from collections import Counter
from copy import deepcopy

import pytest

from cov12 import history, route, supply
from eval12.forecast import packets_for
from graph_origami.evidence import ROOT, parse, sha
from perfwave9.panel import uid_number


def exposed(name):
    folder = ROOT / 'graph/codex-tcov11'
    frame = parse((folder / f'{name}a-plan.json').read_bytes())
    rows = [row for row in frame['rows'] if row['ga'] == 2]
    raw = (folder / f'{name}a-packets.tsv').read_bytes()
    packets = packets_for(raw, {row['id'] for row in rows})
    return dict(frame, rows=rows, extension=name, abi=route.ABIS[name]), packets.decode('ascii')


@pytest.mark.parametrize('name', ['x4e', 'x4p'])
def test_protected_typed_binding(name):
    frame, text = exposed(name)
    assert route.bind(frame, text).keys() == {row['id'] for row in frame['rows']}
    for field, wrong in [('abi', 'abi1'), ('extension', 'x4m')]:
        with pytest.raises(ValueError):
            route.bind(dict(frame, **{field: wrong}), text)
    for field, wrong in [('logic_file', 'gfx942/GridBased/other.yaml'), ('ga', 3), ('parts', 4),
                         ('body', '0' * 64), ('index', -1), ('wire', 'x4m')]:
        changed = deepcopy(frame)
        changed['rows'][0][field] = wrong
        with pytest.raises(ValueError):
            route.bind(changed, text)
    with pytest.raises((ValueError, KeyError)):
        route.bind(frame, text.split('\n', 1)[1])


def test_components_and_problems_are_not_partitioned_by_path():
    rows = parse(supply.path('x4e').read_bytes())['rows'][:3]
    aliases = {str(uid_number(row['uid'])): 'one-component' for row in rows}
    selected, withheld = supply.independent(rows, aliases)
    assert len(selected) == 1 and Counter(withheld.values()) == {'component': 2}
    for number, row in enumerate(rows):
        aliases[str(uid_number(row['uid']))] = number
        row['problem'] = 'same-problem'
    selected, withheld = supply.independent(rows, aliases)
    assert len(selected) == 1 and Counter(withheld.values()) == {'problem': 2}
    assert supply.independent(rows[::-1], aliases) == (selected, withheld)


def test_no_missing_registration_owner():
    with pytest.raises(ValueError, match='four registration tips'):
        history.closure({'codex-sweep12p': 'HEAD'})


def test_published_files_and_identities():
    joint = []
    for name in supply.CLASSES:
        raw = supply.path(name).read_bytes()
        document = parse(raw)
        assert not document['registration']
        assert supply.edit(document)['evidence']['sha256'] == sha(raw)
        assert document['closure']['tips'].keys() == set(history.BRANCHES)
        assert document['closure']['reservations']['e4'] == 5021
        assert document['closure']['reservations']['e8'] == 1000
        rows = document['rows']
        joint.extend(rows)
        assert len(rows) == document['counts']['unique']
        assert {row['id'] for row in rows} == set(document.get('packet_hashes', {}))
        for row in rows:
            file = document['files'][row['logic_file']]
            assert row['id'] in file['fresh'] and row['extension'] == name == row['wire']
            assert file['d27']['flags']['11111'] >= 2 * file['accepted']
            assert row['ga'] == 2 and {row['natural'], row['parts']} == {1, 2}
    assert len(joint) == 13 and len({row['logic_file'] for row in joint}) == 7
    assert len({uid_number(row['uid']) for row in joint}) == len(joint)
    for key in ('symbol', 'code', 'body', 'problem'):
        assert len({row[key] for row in joint}) == len(joint)
