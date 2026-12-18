"""Usage: PYTHONPATH=tools python3 -B -m pytest -q tools/eval11/test_registry.py"""

import pytest

from eval10 import panel
from eval11 import disjoint, registry
from graph_origami.evidence import ROOT, parse, verified
from perfwave9.panel import IDENTITY
from perfwave9.panel_d import token


def test_only_later_exposed_proof_problems_can_match_released_panels():
    disclosure = dict(pushed='2026-12-17T21:17:29-08:00')
    later = dict(pushed='2026-12-17T23:16:39-08:00', problems=['shape'])
    overlaps = dict(uid=set(), body=set(), symbol=set(), problem={'shape'})
    result = disjoint.later_proof('old', overlaps, disclosure, [later])
    assert result['hits']['problem'] == 1 and result['proofs'] == [later]
    with pytest.raises(ValueError, match='before disclosure'):
        disjoint.later_proof('old', overlaps, disclosure, [dict(later, **disclosure)])
    with pytest.raises(ValueError, match='unexplained'):
        disjoint.later_proof('old', overlaps, disclosure, [])
    for key in ('uid', 'body', 'symbol'):
        with pytest.raises(ValueError, match='kernel exposure'):
            disjoint.later_proof('old', dict(overlaps, **{key: {'shared'}}), disclosure, [later])


def test_all_incumbent_and_calibration_sets_are_blocked():
    blocked, _ = registry.history()
    assert {field: len(blocked[field]) for field in IDENTITY} == dict(uid=21395, symbol=11779, body=10996, problem=10922)
    prior = {row['id']: row for group in panel.REGISTRATIONS for row in panel.plan(group)['rows']}
    assert len(prior) == 4394
    for field in IDENTITY:
        assert {token(row, field) for row in prior.values()} <= blocked[field]
    for path, field, count in [('busyrate9/calibration', 'rows', 43), ('perfwave9/inline-plan', 'cases', 883),
                               ('ga3-10/attribution-jobs', 'jobs', 528), ('ga3-10/clock-jobs', 'jobs', 162)]:
        rows = parse(verified(ROOT / ('graph/' + path + '.json'), registry.BASE))[field]
        assert len(rows) == count
        for case, row in rows.items():
            source = row if 'uid' in row else prior[case]
            assert token(source, 'uid') in blocked['uid']
            if 'body' in source:
                assert source['body'] in blocked['body']


def test_each_control_has_a_separate_uid_intersection():
    record = parse(registry.path('A', 'disjoint.json').read_bytes())
    assert record['cardinality']['P3 exposed']['uid'] == 2648
    assert set('A vs ' + name for name in panel.REGISTRATIONS) <= record['hits'].keys()
    assert len(record['hits']) == 11
    assert all(values['uid'] == 0 and not any(values.values()) for values in record['hits'].values())


@pytest.mark.parametrize('field', IDENTITY)
def test_any_one_identity_blocks_a_candidate(field):
    samples = [dict(uid='0u1', id='case1', symbol='s1', body='b1', problem='p1', macro='m1'),
               dict(uid='0u2', id='case2', symbol='s2', body='b2', problem='p2', macro='m1')]
    blocked = {key: set() for key in registry.FIELDS}
    assert registry.crosscheck(blocked, samples) == dict.fromkeys(IDENTITY, 0)
    registry.include(blocked, samples[:1])
    samples[1][field] = samples[0][field]
    with pytest.raises(ValueError, match=field):
        registry.crosscheck(blocked, samples[1:])
    with pytest.raises(ValueError, match=field):
        registry.crosscheck(dict.fromkeys(IDENTITY, set()), samples)
