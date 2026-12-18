"""Usage: tools/cover11/cpu.sh python3 -m pytest -q tools/cover11/test_array.py (synthetic fixtures)."""

import pytest

from cover11 import array
from busyrate9 import meter, neighbors


def capture(gpu, bad=()):
    lines = [meter.DEVICE + ' 100000 1']
    for phase, steps in ([(0, 4)] if gpu == '7' else []) + [(1, steps) for steps in array.MOVES]:
        for position in range(neighbors.COUNT):
            block, step = divmod(position, 4)
            groups = meter.GROUPS[(block + step) % 4]
            start = 1000 + 100000 * phase + 100 * position
            invalid = int(position in bad and steps == 4 and phase == 1)
            lines.append(f'WINDOW {phase} {steps} {start} {start + 19} 8 8 {invalid}')
            counts = [groups // 8 + int(index < groups % 8) for index in range(8)]
            lines.append(f'MIX {block} {groups} 2 ' + ' '.join(f'{count} 18000 1000' for count in counts))
    return dict(gpu=gpu, stdout=lines + ['END'])


def test_bad_group_removes_matched_pair_and_solo_slot_only():
    result = array.measure([capture('7'), capture('6', [0])])
    assert result['rejected'] == {'0': [], '1': [], '4': [0], '8': []}
    assert [row['pressure'] for row in result['profiles']] == [0., .5, 1., 4.]
    assert all(row['ghz'] == [1.8] * 4 for row in result['profiles'])
    for label in ('6', '7', 'solo'):
        assert result['readings']['4'][label][0]['ghz']['median'] == 1.8


def test_pair_required_and_insufficient_blocks_rejected():
    with pytest.raises(ValueError, match='pair'):
        array.measure([capture('7')])
    with pytest.raises(ValueError, match='insufficient'):
        array.measure([capture('6', range(40)), capture('7')])
    window = dict(start_upper=1, end_lower=8, hot_lower=4, hot_upper=5)
    assert array.containment([window, dict(window, start_upper=4)]) == 0
