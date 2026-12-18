"""Usage: tools/cover11/cpu.sh python3 -B -m pytest -q tools/sweep12s."""

from datetime import timedelta

import pytest

from sweep12s.score import D28_PUSH, d19_long, d28, d28_eligible, d28b, secondary


def test_long_requires_both_fp8_inputs():
    row = dict(wire='x1', scale_ab='Scalar', cell=dict(dtype='bf8', dtypeB='fp8'), ga=3, natural=1, parts=2)
    edge = dict(cycles={'S': {'F0': 262144}})
    assert d19_long(row, edge)
    assert not d19_long(row, dict(cycles={'S': {'F0': 262143}}))
    for operand in ('dtype', 'dtypeB'):
        assert not d19_long(dict(row, cell=dict(row['cell'], **{operand: 'bf16'})), edge)
    for key, value in [('wire', 'x2v'), ('ga', 2), ('scale_ab', 'Vector'), ('natural', 2), ('parts', 4)]:
        assert not d19_long(dict(row, **{key: value}), edge)


def test_d19_cutoffs():
    rows = [dict(long=True, observed=10., predicted_pct={'F2+GA3': 10., 'Fp8': 0.})] * 32
    assert secondary(rows[:9], 12201)['status'] == 'insufficient'
    assert secondary(rows[:10], 12201)['status'] == 'descriptive'
    assert secondary(rows[:31], 12299, True)['status'] == 'descriptive'
    assert secondary(rows, 12299, True)['passed']
    assert secondary(rows, 12201)['status'] == 'descriptive'


def test_missing_and_short_never_imputed():
    rows = [dict(long=False), dict(long=True, predicted_pct={'Fp8': 0})]
    assert secondary(rows, 12201) == dict(n=0, not_computed=1, seed=12201, status='not computed')


def test_d28_boundary_and_exclusions():
    row = dict(wire='x1', scale_ab='Scalar', cell=dict(dtype='bf8', dtypeB='fp8'), ga=2, natural=1, parts=2,
               stratum='regular')
    after = D28_PUSH + timedelta(seconds=1)
    assert d28_eligible(row, {}, after)
    assert not d28_eligible(row, {}, D28_PUSH)
    assert not d28_eligible(row, dict(allocation='X1-F'), after)
    for key, value in [('wire', 'x3s'), ('ga', 3), ('scale_ab', 'Vector'), ('natural', 2), ('parts', 4),
                       ('stratum', 'X1-F/test'), ('cell', dict(dtype='bf16', dtypeB='bf8'))]:
        assert not d28_eligible(dict(row, **{key: value}), {}, after)


def test_d28_arms_signs_and_cutoffs():
    rows = [dict(d28=True, predicted_pct={'F2+GA3': -10., 'P1': 0.}, observed=-10., resolved=False)] * 32
    assert d28([dict(d28=False)], True)['status'] == 'untested'
    assert d28(rows[:9])['status'] == 'insufficient'
    assert d28(rows[:10])['status'] == 'descriptive'
    assert d28(rows[:31], True)['status'] == 'descriptive'
    assert d28(rows)['status'] == 'descriptive'
    result = d28(rows, True)
    assert result['seed'] == 12298 and result['passed']
    assert result['gains']['F2+GA3']['unresolved'] == 32 and not result['gains']['P1']['calls']
    with pytest.raises(ValueError, match='missing D28 arm'):
        d28([dict(d28=True, predicted_pct={'P1': 0})])


def test_fabric_contrast_is_not_primary():
    rows = [dict(d28b=True, predicted_pct={'F2+GA3+fabric': 5., 'F2+GA3': 0.}, observed=5.)] * 32
    assert d28b([dict(d28b=False)], True)['status'] == 'not run'
    assert d28b(rows)['status'] == 'descriptive'
    assert d28b(rows[:31], True)['status'] == 'descriptive'
    result = d28b(rows, True)
    assert result['seed'] == 12296 and result['passed']
    assert result['F2+GA3+fabric minus F2+GA3']['difference'] < 0
    with pytest.raises(ValueError, match='missing contrast arm'):
        d28b([dict(d28b=True, predicted_pct={'F2+GA3': 0})])
