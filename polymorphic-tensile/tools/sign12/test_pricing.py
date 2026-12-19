"""Usage: tools/sign12/cpu.sh test. Synthetic bills and revealed packet contracts, no SG2 prices."""

from copy import deepcopy
from math import nan

import pytest

from sign12 import exposed, pricing


def bill():
    return dict(cycles={'S': {'Fp8': 20000.}, 'T': {'Fp8': 19000.}}, default='Fp8', native_fallback=None,
                predicted_delta=100 * (19000 / 20000 - 1))


def test_one_subtraction_one_wall_price_and_unchanged_fallback():
    current = bill()
    original = deepcopy(current)
    reduced = pricing.apply(current, None, old=4200., premium_us=1.)
    assert reduced['cycles']['S'] == {'P1': 20000., 'P1+S': 17900.}
    assert reduced['cycles']['T'] == {'P1': 19000., 'P1+S': 19000.}
    assert reduced['delta_pct']['P1'] < 0 < reduced['delta_pct']['P1+S']
    increased = pricing.apply(current, None, old=2100., premium_us=2.)
    assert increased['delta_pct']['P1+S'] < increased['delta_pct']['P1']
    control = pricing.apply(current, 'outside')
    assert control['delta_pct']['P1+S'] == control['delta_pct']['P1'] == current['predicted_delta']
    assert control['premium_us'] is control['removed_cycles'] is None and original == current


@pytest.mark.parametrize('reason,old,premium', [(None, 0, 1), (None, 4200, nan), (None, 12000, 1),
                                                (None, None, None), ('outside', 4200, 1)])
def test_never_convert_broken_bills_to_a_fallback(reason, old, premium):
    with pytest.raises(ValueError):
        pricing.apply(bill(), reason, old=old, premium_us=premium)


def test_two_dimensional_service_no_extrapolation():
    service = pricing.Premium()
    assert all(service.lookup(*key) == value for key, value in service.values.items())
    expected = sum(service.values[2, 4, tiles, words] for tiles in (8, 38) for words in (2, 4)) / 4
    assert service.lookup(2, 4, 23, 3) == pytest.approx(expected)
    for bad in ((1, 4, 1, 2), (8, 4, 39, 2), (2, 1, 1, 1), (4, 2, 20, 17), (4, 2, 0, 2)):
        with pytest.raises(ValueError):
            service.lookup(*bad)


def test_exposed_schedule_binding_and_fixed_support():
    frame, text, *_ = exposed.read('SG', None)
    packets = pricing.p1.bind(frame, text)
    decisions = set()
    corrupt_checked = False
    for row in frame['rows']:
        if row['ga'] != 3 or row['parts'] != 1:
            continue
        kernel = frame['kernels'][row['uid']]
        arms = packets[row['id']]
        shape = pricing.schedule(row, kernel, arms)
        cell = row['cell']
        allowed = (kernel['recipe']['size']['LocalSplitU'] == 4 and kernel['threads'] == 256
                   and row['out'] in ('f32', 'bf16', 'f16') and cell['MT0'] * cell['MT1'] <= 4096
                   and cell['K'] % (row['natural'] * cell['DU']) == 0 and row['tiles'] * row['natural'] <= 304)
        assert isinstance(shape, dict) == allowed
        decisions.add((row['natural'], allowed))
        if allowed:
            assert shape['words'] * 256 == cell['MT0'] * cell['MT1']
            assert shape['tickets'] == row['tiles'] * 4
            if not corrupt_checked:
                corrupted = deepcopy(arms)
                corrupted['S']['launches'][0]['raw'][1] ^= 1
                with pytest.raises(ValueError, match='unbound main'):
                    pricing.schedule(row, kernel, corrupted)
                corrupt_checked = True
    assert corrupt_checked and decisions == {(parts, allowed) for parts in (2, 4, 8) for allowed in (True, False)}
