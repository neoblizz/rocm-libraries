"""Usage: tools/cover11/cpu.sh python3 -B -m pytest -q tools/cov12/test_eqsupply.py."""

from collections import Counter

import pytest

from cov12 import census, controls, eqsupply, eqwire, equality, joint
from cover11.coverage import check_gate
from eval12 import screen
from graph_origami.evidence import parse, sha
from perfwave9.panel import compact, uid_number


def test_x3_supply_and_proofs_stay_disjoint():
    cases, tables = [], set()
    closures = set()
    aliases = screen.components(sum(joint.additions(), []))
    for tag, extension in controls.TAGS.items():
        raw = eqsupply.path(tag).read_bytes()
        document = parse(raw)
        assert parse(eqsupply.edit_path(tag).read_bytes()) == eqsupply.edit(tag, document)
        assert not document['registration'] and document['extension'] == extension
        assert document['abi'] == eqwire.ABIS[extension]
        assert not any(document['closure']['joint']['hits'].values())
        closures.add(sha(compact(document['closure'])))
        assert not tables.intersection(document['files'])
        tables.update(document['files'])
        proof = parse(controls.path(tag, 'plan.json').read_bytes())
        config = parse(controls.path(tag, 'jobs.json').read_bytes())
        record = parse(controls.path(tag, 'gate.json').read_bytes())
        check_gate(proof['rows'], record, config)
        assert document['releases'] == proof['releases']
        assert proof['files'].keys() == {row['logic_file'] for row in document['rows']}
        counts = document['counts']
        assert len(document['packet_hashes']) == counts['unique'] == len(document['rows'])
        assert counts['unlocked'] == len(proof['files'])
        assert counts['keys'] == sum(file['header']['keys'] for file in document['files'].values())
        for path, file in document['files'].items():
            assert census.partition(path).items() <= file.items()
            assert set(file['accepted']) == set(file['fresh']) | set(file['withheld'])
            assert set(file['fresh']).isdisjoint(file['withheld'])
            if file['fresh']:
                assert file['native_d27']['flags']['11111'] >= 2 * len(file['fresh'])
        for row in document['rows']:
            assert row['id'] in document['files'][row['logic_file']]['fresh']
            assert row['id'] in document['packet_hashes']
            assert (row['wire'], row['ga'], row['natural'], row['parts']) == (extension, 2, 1, 2)
        cases.extend(proof['rows'] + document['rows'])
    assert len(closures) == 1
    assert tables == parse(equality.OUT.read_bytes())['files'].keys()
    assert len({aliases[str(uid_number(row['uid']))] for row in cases}) == len(cases)
    for axis in ('symbol', 'body', 'code', 'problem', 'id'):
        assert max(Counter(row[axis] for row in cases).values()) == 1


def test_no_extra_packets_or_change_to_proof_contract():
    frame = parse(controls.path('eqs', 'plan.json').read_bytes())
    text = controls.path('eqs', 'packets.tsv').read_text()
    expected = sha(compact(eqwire.bind(frame, text)))
    assert expected == frame['cpu']['bound']
    with pytest.raises(ValueError):
        eqwire.bind(frame, text + text)
    with pytest.raises((KeyError, ValueError)):
        eqwire.bind(frame, '\n'.join(text.splitlines()[:-1]))
    with pytest.raises(ValueError):
        eqwire.bind(dict(frame, abi='abi3f'), text)
