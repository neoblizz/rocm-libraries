"""Usage: tools/cover11/cpu.sh python3 -B -m pytest -q tools/cov12/test_controls.py."""

from copy import deepcopy

import pytest

from cov12 import controls, d18, eqwire
from graph_origami.evidence import parse, sha
from perfwave9.panel import compact, uid_number


def load(tag):
    plan = parse(controls.path(tag, 'plan.json').read_bytes())
    return plan, controls.path(tag, 'packets.tsv').read_text()


def test_proof_set():
    selected = []
    evidence = parse(controls.EDIT.read_bytes())['evidence']
    for tag in controls.TAGS:
        frame, text = load(tag)
        assert frame['inputs'] == evidence['inputs']
        assert sha(compact(frame)) == evidence['files'][f'graph/codex-cov12/{tag}-plan.json']
        assert frame['closure']['tips'].keys() == set(d18.history.BRANCHES) | {d18.PEER}
        assert not any(frame['closure']['joint']['hits'].values())
        assert sha(controls.CATALOG.read_bytes()) == frame['closure']['additions']['sha256']
        assert sha(text.encode()) == frame['cpu']['packets']
        assert sha(eqwire.pack_input(frame)) == frame['cpu']['inputs']
        bound = eqwire.bind(frame, text)
        assert sha(compact(bound)) == frame['cpu']['bound']
        for row in frame['rows']:
            assert controls.eligible(row) and row['id'] in frame['files'][row['logic_file']]['accepted']
            assert [len(bound[row['id']][arm]['launches']) for arm in 'ST'] == [1, 2]
            selected.append(row)
    assert len(selected) == 7 == len({uid_number(row['uid']) for row in selected})
    for key in ('symbol', 'body', 'code', 'problem', 'logic_file'):
        assert len({row[key] for row in selected}) == 7


def test_proof_backtracks_only_on_conflict():
    frame, _ = load('eqs')
    first, second = frame['rows'][:2]
    aliases = {str(uid_number(row['uid'])): index for index, row in enumerate(frame['rows'])}
    common = dict(first, logic_file='a', id='a', problem='taken')
    alternative = dict(common, id='b', problem='free')
    other = dict(second, logic_file='b', id='c', problem='taken')
    last = dict(other, id='d')
    assert controls.choose([last, other, alternative, common], aliases)[0] == [alternative, other]
    with pytest.raises(ValueError, match='no complete'):
        controls.choose([common, other], aliases)
    with pytest.raises(ValueError, match='no complete'):
        controls.choose([alternative, other], dict.fromkeys(aliases, 'alias'))
    assert not controls.eligible(dict(first, cell=dict(first['cell'], M=31)))
    assert not controls.eligible(dict(first, cell=dict(first['cell'], K=8193)))


@pytest.mark.parametrize('field,wrong', [('wire', 'x3f'), ('bias', 1), ('logic_file', 'gfx942/GridBased/a.yaml'),
                                         ('parts', 4), ('scale_ab', 'Scalar'), ('code', '0' * 64)])
def test_refuse_mislabeled_launch(field, wrong):
    frame, text = load('eqs')
    row = next(row for row in frame['rows'] if not row['bias'] and row['scale_ab'] == 'Vector')
    row[field] = wrong
    with pytest.raises(ValueError):
        eqwire.bind(frame, text)


def test_plain_packet_protects_every_word_and_geometry():
    frame, text = load('eqs')
    bound = eqwire.bind(frame, text)
    for row in frame['rows']:
        if row['bias']:
            continue
        kernel = frame['kernels'][row['uid']]
        item = bound[row['id']]['T']
        main, post = item['launches']
        assert len(post['raw']) == (28 if row['scale_ab'] else 24)
        for packet in (main, post):
            for index in range(len(packet['raw'])):
                packet['raw'][index] ^= 1
                with pytest.raises(ValueError):
                    eqwire.plain(row, kernel, item, main, post)
                packet['raw'][index] ^= 1
        for field in ('width', 'groups', 'gsu', 'natural', 'space'):
            wrong = deepcopy(post)
            wrong[field] += 1
            with pytest.raises(ValueError):
                eqwire.plain(row, kernel, item, main, wrong)
        with pytest.raises(ValueError):
            eqwire.plain(row, kernel, item, main, None)
