"""Usage: PYTHONPATH=tools python3 -B -m pytest -q tools/ga3_10/test_attribution.py."""

import numpy as np
import pytest

from ga3_10.attribution import drifts, report
from ga3_10.events import stages
from ga3_10.pc import classify, grid


def fixed():
    slots = np.zeros((2, 4, 8), dtype='<u4')
    for wave in range(2):
        slots[0, wave] = [10, 20, 21, 30, 0, 0, 33, 4 * wave]
        slots[1, wave] = [12, 25, 26, 0, 32, 40, 48, 4 * wave]
    return slots


def test_wait_from_latest_ready_not_from_winner_only():
    slots = fixed()
    result = stages(slots.tobytes(), 1, 128, 2)
    assert result['wall'].tolist() == [15, 1, 4, 2, 8, 8, 0]
    assert result['wave'].tolist() == [11.5, 1, 9, 3, 6, 2, 8, 8]
    assert result['tail'].tolist() == [2, 13, 2]
    stamps = slots[:, :, :7]
    stamps[stamps != 0] -= np.uint32(28)
    wrapped = stages(slots.tobytes(), 1, 128, 2)
    assert np.array_equal(wrapped['wall'], result['wall']) and wrapped['span'] == 38


def test_clock_and_key_refusals():
    slots = fixed()
    slots[1, 0, 7] = 4
    with pytest.raises(ValueError, match='synchronizer'):
        stages(slots.tobytes(), 1, 128, 2)
    slots = fixed()
    slots[0, 1, 3] = 33
    with pytest.raises(ValueError, match='winner order'):
        stages(slots.tobytes(), 1, 128, 2)


def test_grid_binding_and_half_open_regions():
    regions = dict(loop=[10, 20], main=[0, 50])
    assert [classify(address, regions) for address in (10, 20, 50)] == ['loop', 'main', 'other']
    info = dict(workgroup_size=dict(x=256, y=1, z=1), grid_size=dict(x=4096, y=1, z=1))
    assert grid(info, dict(width=256, tiles=4)) == 4
    with pytest.raises(ValueError, match='grid'):
        grid(info, dict(width=256, tiles=3))


def test_drift_excludes_self():
    samples = {name: dict(observed=0) for name in ('first', 'second', 'third')}
    between = drifts(samples, dict(first=dict(observed=10), second=dict(observed=21)))
    assert between['first'] == pytest.approx(.21) and between['second'] == pytest.approx(.1)
    assert between['third'] == pytest.approx((1.1 * 1.21) ** .5 - 1)


def test_full_exposed_record():
    results = report(False)
    assert [results[parts]['resolved'] for parts in '248'] == [517, 499, 503]
    assert all(not result['enable'] for result in results.values())
