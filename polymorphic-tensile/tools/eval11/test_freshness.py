"""Usage: PYTHONPATH=tools python3 -B -m pytest -q tools/eval11/test_freshness.py"""

import pytest

from eval11 import extensions, extent, followup, local_history, multiples, shadow


def test_exposed_packed_proofs_advance_without_altering_the_native_registration():
    assert set(followup.EXPOSED['x3f']) == {'x3sa'}
    assert followup.sources('x3f') == dict(x3f=followup.FLOAT, x4t=followup.EXPLICIT)
    for target in ('x4t', 'x3s'):
        assert set(followup.EXPOSED[target]) == {'x4ma', 'x4ea', 'x4va'}
        pins = followup.sources(target)
        assert pins['x3s'] == pins['x3f'] == followup.SWIZZLE
        assert pins[target] == followup.PINS[target]


def test_equality_requires_scalar_vector_and_mixed_closure_and_plain_exposure():
    sources = followup.sources('x4e')
    assert {key for key in sources if sources[key] == followup.JOINT} == {'x4e', 'x4v', 'x4m', 'x4t'}
    assert followup.EXPOSED['x4e'] == {'x4pa': followup.PLAIN}
    assert extensions.logic_file({'file': 'old'}) == 'gfx942/GridBased/old'
    header = dict(family='Equality', path='gfx942/Equality/new', file='new')
    assert extensions.logic_file(header) == header['path']
    with pytest.raises(ValueError, match='family'):
        extensions.logic_file(dict(header, family='GridBased'))


@pytest.mark.parametrize('depth,remainder', [(5560, 24), (2872, 24), (5744, 16), (8192, 0)])
def test_k_predicate_is_a_launch_prerequisite_not_a_packet_property(depth, remainder):
    uid = '0uR2vpinVUuq'
    row = dict(cell=dict(M=2048, N=2048, K=depth), index=153, uid=uid, symbol=multiples.sha(b'kernel'))
    predicate = dict(type='BoundSizeMultiple', index=-1, value=32)
    solution = dict(index=153, solutionUid=multiples.uid_number(uid), kernelName='kernel',
                    problemPredicate=dict(type='And', value=[predicate]))
    assert multiples.checks(row, solution)['BoundSizeMultiple']['remainder'] == remainder
    with pytest.raises(ValueError, match='wrong solution'):
        multiples.checks(row, dict(solution, index=143))
    predicate['value'] = 0
    with pytest.raises(ValueError, match='unsupported multiple'):
        multiples.checks(row, solution)


def test_extent_closure_blocks_all_padding_variants_but_not_a_distinct_code():
    texts = dict(body_a='code', body_b='code', other='different')
    assert extent.families(texts) == {'code': ['body_a', 'body_b']}
    blocked = dict(body={'body_a', 'not_in_release'})
    assert extent.close(blocked, texts) == 1
    assert extent.close(blocked, texts) == 0
    assert blocked['body'] == {'body_a', 'body_b', 'not_in_release'}


def test_joint_scan_follows_a_newly_blocked_extent_across_libraries():
    texts = dict(body_a='shared', body_b='shared', body_c='other')
    blocked = dict(uid=set(), symbol=set(), body={'body_a'}, problem=set(), macro=set())
    rows = [dict(abi=dict(body=body), recipe=dict(uid='0u1', symbol_sha256=body, index=index),
                 release='new', macro='test') for index, body in enumerate(('body_c', 'body_b'))]
    assert followup.joint(blocked, rows, texts) == {'shared', 'other'}
    assert 'body_c' in blocked['body']


def test_trimmed_selection_rejects_padding_only_reuse_within_and_across_panels():
    rows = [dict(code='first'), dict(code='second')]
    assert followup.trimmed_scan(rows, {'third'})['bodies'] == 2
    with pytest.raises(ValueError, match='unpadded'):
        followup.trimmed_scan(rows, {'second'})
    with pytest.raises(ValueError, match='unpadded'):
        followup.trimmed_scan(rows * 2, set())


@pytest.mark.parametrize('axis', local_history.AXES)
def test_shadow_sampling_is_order_independent_and_disjoint_on_every_axis(axis, monkeypatch):
    monkeypatch.setattr(shadow, 'SIZE', 3)
    rows = [dict(id=str(index), **dict.fromkeys(local_history.AXES, index)) for index in range(4)]
    rows[1][axis] = rows[0][axis]
    first = shadow.draw(rows)
    assert first == shadow.draw(rows[::-1])
    assert len({row[axis] for row in first}) == 3
    with pytest.raises(ValueError, match='insufficient'):
        shadow.draw(rows[:3])
