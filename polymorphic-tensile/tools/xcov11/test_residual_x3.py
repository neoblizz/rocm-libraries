"""Usage: tools/cover11/cpu.sh python3 -B -m pytest -q tools/xcov11/test_residual_x3.py."""

from collections import Counter, defaultdict

import pytest

from xcov11 import residual


def test_unreleased_entries_and_output_lower_bound():
    groups, additional = residual.sources()
    equal = {entry['path']: entry for group in groups.values() for entry in group.values()}
    assert len(equal) == 13 and len(additional) == 12
    assert residual.reconcile(groups, equal, additional)['exact_keys'] == 287
    equal.popitem()
    with pytest.raises(ValueError, match='population'):
        residual.reconcile(groups, equal, additional)
    outputs = list(residual.output_limits(additional).values())
    assert Counter(row['exceeds_space'] for row in outputs) == {True: 8, False: 4}
    rest = [row for row in outputs if not row['exceeds_space']]
    assert {row['problem'] for row in rest} == {'gfx942|128|128|1280|1'}
    assert all(row['unbound'] == ['UseE', 'Gradient'] for row in rest)


def test_unbound_abis_are_not_equality_witnesses(monkeypatch):
    monkeypatch.setattr(residual.inventory, 'schedule', lambda *_: None)
    for float_missing, swizzle, refusal in [(True, '', 'unbound_float_epilogue'), (False, 'A', 'unbound_plain_post')]:
        candidate = dict(swizzle=swizzle, ga=2, bias=0)
        monkeypatch.setattr(residual.inventory, 'candidate', lambda *_: ('eligible', candidate))
        header = dict(keys=2, unbound_float_epilogue=float_missing)
        choices = [((128, 128, 1, 256), 0, issue) for issue in (None, 'non_dense_stride')]
        result = residual.screen(header, {0: dict(recipe=dict(size=dict(globalAccumulation=2)))},
                                 choices, defaultdict(set))
        assert result['first_reason'] == {refusal: 1, 'non_dense_stride': 1}
        assert result['possible'] == 0 and result['bounded_modes'] == []
