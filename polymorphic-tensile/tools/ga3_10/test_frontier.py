"""Usage: PYTHONPATH=tools python3 -B -m pytest -q tools/ga3_10/test_frontier.py."""

import math

import pytest

from ga3_10.frontier import CYCLES_PER_US, LAUNCH_CYCLES, cohorts, intercept, price


def test_intercept_cancels_variable_work_and_credits_paid_setup():
    tiles = 130
    launch = LAUNCH_CYCLES / CYCLES_PER_US
    for rate in (1., 8., 31.):
        times, costs = {}, {}
        for parts in (4, 8):
            rounds = cohorts(tiles * parts, 1)
            times[parts] = (rounds - 1) * (rate / parts + 7)
            costs[parts] = launch + rounds * (3 * rate / parts + 2)
        assert intercept(tiles, times, costs) == pytest.approx(dict(interval=7, paid=2, excess=5))
        costs[8] += 10 * rounds
        assert intercept(tiles, times, costs)['excess'] == pytest.approx(-15)
    with pytest.raises(ValueError, match='preceding cohort'):
        intercept(76, times, costs)


def test_increment_counts_only_new_resident_cohorts():
    assert price(100, 152, 1, 304, 2, 2)['total'] == 100
    assert price(100, 153, 1, 306, 2, 2)['total'] == 4300
    assert price(100, 153, 2, 306, 2, 2)['total'] == 100
    assert price(100, 305, 1, 305, 1, 2)['total'] == 100
    assert price(100, 305, 1, 1220, 4, 2)['extra'] == 3
    assert price(100, 305, 1, 2440, 8, 0)['total'] == 100


@pytest.mark.parametrize('groups,parts,occupancy,cost', [
    (304, 4, 1, 1), (456, 3, 1, 1), (304, 2, 0, 1), (304, 2, 1, -1), (304, 2, 1, math.inf),
])
def test_no_implicit_grid_or_invalid_cost(groups, parts, occupancy, cost):
    with pytest.raises(ValueError):
        price(100, 152, occupancy, groups, parts, cost)
