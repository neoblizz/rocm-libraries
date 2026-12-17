"""Usage: PYTHONPATH=tools python3 -B -m pytest -q tools/splitx/test_check.py"""

import pytest

from splitx.check import compare, reviewer, table
from splitx.score import panel
from splitx.test_splitx_score import fixtures


def test_independent_arm_reference_unit_cross_product():
    review = reviewer()
    rows = fixtures()
    results = panel(rows)['units']
    assert table(review, rows, results) == 36
    assert table(review, [], {}) == 0
    with pytest.raises(ValueError):
        table(review, [], results)
    results['uid']['models']['all']['vs_zero']['ci'][1] += .1
    with pytest.raises(ValueError, match='discrepancy: ci'):
        table(review, rows, results)


def test_null_statistic_is_not_a_numeric_zero():
    for expected, actual in [(None, 0.), (0., None), (0., float('nan'))]:
        with pytest.raises(ValueError):
            compare({'rank': expected}, {'rank': actual})
