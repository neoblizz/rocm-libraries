"""Usage: tools/model12/cpu.sh test -k probe (synthetic events only)."""

import pytest

from busyrate9 import meter
from model12 import calibration, probe


def records(mode, scale=1):
    stream = [meter.DEVICE]
    for key in calibration.sequence(mode):
        value = (key[-1] + 1) * scale
        stream.append('VISIT ' + ' '.join(map(str, [*key, *([value] * probe.HOT)])))
    return [*stream, 'END']


def test_fixed_roster_and_equal_lane_weights():
    runs = {gpu: {mode: records(mode, scale) for mode in probe.MODES}
            for gpu, scale in zip(probe.DEVICES, (1, 3), strict=True)}
    rates, evidence = calibration.estimate(runs)
    assert [len(rates[mode]) for mode in probe.MODES] == [12, 12, 42]
    assert rates['matrix'][0]['cycles'] == 2 * probe.REF / 16
    assert rates['stage'][-1]['cycles'] == 2 * probe.REF / (128 * 256)
    assert rates['helper'][-1]['cycles'] == 2 * probe.REF * 77
    assert evidence['helper'][-1]['median_delta_pct'] == 1440
    assert evidence['matrix'][0]['lane_difference_pct'] == 100
    with pytest.raises(ValueError, match='two lanes'):
        calibration.estimate({'0': runs['0']})


@pytest.mark.parametrize('broken', ['missing', 'order', 'nan', 'negative', 'zero', 'infinite'])
def test_one_bad_visit_aborts(broken):
    lines = records('helper')
    if broken == 'missing':
        del lines[-2]
    elif broken == 'order':
        lines[2], lines[3] = lines[3], lines[2]
    else:
        replacement = {'nan': 'nan', 'negative': '-2', 'zero': '0', 'infinite': 'inf'}[broken]
        lines[4] = lines[4].rsplit(' ', 1)[0] + ' ' + replacement
    with pytest.raises(ValueError):
        calibration.visits('helper', lines)


def test_median_slope_gate_not_visit_filter():
    data = calibration.visits('matrix', records('matrix'))
    for index in range(7):
        data[index, 64, 1, 256] = 1
    result = calibration.lane('matrix', data, 64, 1, 256)
    assert result['minimum'] < 0 < result['median']
    data[7, 64, 1, 256] = 1
    with pytest.raises(ValueError, match='abort'):
        calibration.lane('matrix', data, 64, 1, 256)
