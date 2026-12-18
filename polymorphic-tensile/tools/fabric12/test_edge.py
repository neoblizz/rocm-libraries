"""Usage: tools/fabric12/cpu.sh test -k edge"""

from copy import deepcopy
from fractions import Fraction

import pytest

from fabric12 import calibrate, edge


def reference():
    elements = edge.CALIBRATION
    plane = elements // 16
    visit = dict(S=[0, plane], T=[0, 2 * plane], Tp=[plane, plane])
    return dict(elements=elements, visits=[deepcopy(visit) for _ in range(6)], paired_us=[10.] * 12)


def test_exact_widths_and_one_launch():
    profile = edge.identify(reference())
    assert profile['effective_bytes'] == edge.widths()
    assert not profile['replaced_widths']
    requests, cycles = edge.floor_cycles(edge.CALIBRATION, profile)
    assert requests == 3 * 2**20
    assert cycles == pytest.approx(10 * edge.CYCLES_PER_US)
    assert edge.floor_cycles(edge.TRANSFER, profile)[1] == pytest.approx(edge.LAUNCH + (cycles - edge.LAUNCH) / 4)
    assert edge.demand(33, edge.widths()) == 10


def test_width_rule_uses_cancellation_and_only_joint_disagreement():
    control = reference()
    for visit in control['visits']:
        visit['S'][1] += 2
        visit['Tp'][1] += 1
        visit['Tp'][0] += 1
    assert not edge.identify(control)['replaced_widths']
    for visit in control['visits']:
        visit['Tp'][0] += 1
    profile = edge.identify(control)
    payload = 8 * edge.CALIBRATION
    assert profile['replaced_widths']
    assert profile['effective_bytes'] == edge.widths(Fraction(payload, payload // 64 - 1),
                                                     Fraction(payload, payload // 128 + 2))


def test_rate_uses_paired_sum_not_sum_of_medians():
    control = reference()
    for visit, pair in zip(control['visits'], [(1, 1), (1, 9), (9, 1)] * 2, strict=True):
        visit['S'][1], visit['T'][1], visit['Tp'] = 1, 1, list(pair)
    profile = edge.identify(control)
    assert profile['measured_requests'] == 10
    assert profile['write_requests'] == profile['read_requests'] == 1


@pytest.mark.parametrize('change', ['wrong_size', 'no_reads', 'no_writes', 'no_time', 'missing_visit'])
def test_no_substitute_on_refusal(change):
    control = reference()
    if change == 'wrong_size':
        control['elements'] = edge.TRANSFER
    if change == 'no_time':
        control['paired_us'] = [1.] * 12
    if change == 'missing_visit':
        control['visits'].pop()
    for visit in control['visits']:
        if change == 'no_reads':
            visit['Tp'][0] = 0
        if change == 'no_writes':
            visit['T'][1] = 0
    with pytest.raises(ValueError):
        edge.identify(control)


def test_active_and_inactive_floor():
    profile = edge.identify(reference())
    bill = dict(direct_epilogue=1000, split_epilogue=4000, incremental_store=2000, active_post=5000)
    under = edge.charge(edge.CALIBRATION, profile, **bill)
    assert under['paid'] == 10_000 and under['gap'] == pytest.approx(11_000)
    bill['active_post'] = 16_001
    assert edge.charge(edge.CALIBRATION, profile, **bill)['gap'] == 0
    bill['active_post'] = 0
    with pytest.raises(ValueError):
        edge.charge(edge.CALIBRATION, profile, **bill)


def test_counter_order_grid_and_fifth_wave_checks():
    lines, rows = [], []
    for block in range(6):
        for slot, arm in enumerate('TS' if block % 2 else 'ST'):
            lines.append(f'COUNT {block} {slot} {arm} 5')
            for _ in range(5):
                for groups in ([1] if arm == 'S' else [2, 1]):
                    rows.append(dict(id=len(rows), start=len(rows), end=len(rows) + 1, agent=1, queue=2,
                                     groups=groups, width=256, counts=[groups * 4, 7, 9]))
    assert calibrate.requests(lines, rows, 1024) == [dict(S=[7, 9], T=[7, 9], Tp=[7, 9])] * 6
    rows[-1]['counts'][0] -= 1
    with pytest.raises(ValueError, match='fifth'):
        calibrate.requests(lines, rows, 1024)
    rows[0]['groups'] *= 2
    with pytest.raises(ValueError, match='geometry'):
        calibrate.requests(lines, rows, 1024)


def test_slot_order_and_linear_drift():
    lines = []
    for block in range(12):
        for slot, arm in enumerate('TSST' if block % 2 else 'STTS'):
            lines.append(f'EVENT {block} {slot} {arm} {3 + slot + 10 * (arm == "T")}')
    assert calibrate.events(lines)['paired_us'] == [10] * 12
    lines[0] = 'EVENT 0 0 T 1'
    with pytest.raises(ValueError, match='order'):
        calibrate.events(lines)
