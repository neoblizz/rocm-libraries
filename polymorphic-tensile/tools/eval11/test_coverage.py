"""Usage: PYTHONPATH=tools python3 -B -m pytest -q tools/eval11/test_coverage.py"""

import pytest

from eval11 import coverage


def test_coverage_counts_confirmed_direction_without_reclassifying_or_pooling_repeats():
    addition = dict(ga=2, natural=1, parts=2, pair='ST', resolved=True, observed=-3., repeat={'observed': 42.})
    removal = dict(addition, ga=3, natural=4, parts=1, observed=5.)
    summary = coverage.directions([addition, removal, dict(removal, natural=8, resolved=False, observed=-2.)])
    assert summary['all'] == dict(bodies=3, resolved=2, wins=1)
    assert summary['add'] == summary['GA2'] == dict(bodies=1, resolved=1, wins=1)
    assert summary['remove'] == summary['GA3'] == dict(bodies=2, resolved=1, wins=0)


@pytest.mark.parametrize('change', [dict(ga=4), dict(parts=1), dict(pair='SU'), dict(observed=0.)])
def test_coverage_refuses_non_scope_or_invalid_edits(change):
    sample = dict(ga=2, natural=1, parts=2, pair='ST', resolved=True, observed=2.)
    with pytest.raises(ValueError):
        coverage.directions([dict(sample, **change)])
