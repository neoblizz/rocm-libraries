"""Usage: tools/sign12/cpu.sh test. Synthetic sign envelopes only."""

import pytest

from sign12 import bounds, pricing, residuals


def bill(after):
    return dict(cycles={'S': {'Fp8': 20000.}, 'T': {'Fp8': after}}, default='Fp8', native_fallback=None,
                predicted_delta=100 * (after / 20000 - 1))


def test_no_pooling_across_split_or_width_and_no_call_at_equality():
    limits = bounds.envelope({(2, 2, 1, 1): 1., (2, 2, 8, 2): 2., (4, 2, 1, 1): 3., (2, 4, 1, 1): 4.})
    assert limits[2, 2] == (1., 2.)
    shape = dict(parts=2, output_bytes=2)
    for after, low, high in ((20000., False, False), (17900., False, True), (17899., True, True)):
        price = pricing.apply(bill(after), None, old=4200., premium_us=1.)
        value = bounds.bound(dict(price, proxy=shape), limits)
        assert value['necessary'] == value['call'] == low and value['possible'] == high
    with pytest.raises(ValueError, match='range'):
        bounds.bound(dict(price, proxy=shape, premium_us=4.), limits)


def test_fallback_is_fixed_even_in_the_outer_bound():
    for after in (19000., 20000.):
        result = bounds.bound(pricing.apply(bill(after), 'outside'), {})
        assert result['possible'] == result['necessary'] == result['call'] == (after < 20000.)
        assert bounds.describe([result])['active_only'] == {}


def test_ratio_of_medians_is_not_the_canonical_paired_measurement():
    price = pricing.apply(bill(19000.), None, old=4200., premium_us=1.)
    row = dict(price=price, first=dict(median_us=[9., 8.]), observed=-8., predicted_pct=price['delta_pct'])
    summary = residuals.describe([row])
    control, edge = summary[pricing.CONTROL], summary[pricing.EDGE]
    assert control['max_abs_pairing'] > .01 and control['both_over'] == 1 and not edge['S_over']
    assert edge['median']['T_us'] == control['median']['T_us']
    assert edge['median']['ratio_log'] > control['median']['ratio_log']
