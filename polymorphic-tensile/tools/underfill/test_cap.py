"""Usage: PYTHONPATH=tools:$BUILD/py python3 -B -m pytest -q tools/underfill/test_cap.py. All data synthetic."""

import math
from statistics import median

import pytest

from underfill.cap import FLOOR, LOCAL, PRIMARY, curves, fit, inverse, plan, probe_points


@pytest.fixture(scope='module')
def probes():
    frame = plan()
    models = curves(frame, {(arch, 'probe') for arch in (LOCAL, PRIMARY)})
    return {arch: probe_points(frame, models, arch) for arch in (LOCAL, PRIMARY)}


def synthetic(points, target):
    return {key: target(item['curve']) / item['reference'] for key, item in points.items()}


def test_leverage_is_not_roof_activity(probes):
    assert len(probes[PRIMARY]) == len(probes[LOCAL]) == 72
    assert max(item['leverage'] for item in probes[PRIMARY].values()) < .00266 < FLOOR
    assert min(item['leverage'] for item in probes[LOCAL].values()) > .044 > FLOOR
    with pytest.raises(ValueError):
        fit(probes[PRIMARY], {})


def test_exact_inversion_and_shape_support(probes):
    points = probes[LOCAL]
    ratios = synthetic(points, lambda curve: curve.price(1.01 * curve.share))
    result = fit(points, ratios)
    assert result['support'] == dict(bodies=6, series=12, shapes=4, points=72)
    assert result['stop'] == [] and result['service'] == pytest.approx(result['domain'][0] * 1.01)
    assert result['held_out_loss'] < 2.e-12 and result['inverse_counts'] == {'interior': 72}
    first = next(iter(points.values()))['row']['series']
    one = {key: ratios[key] for key, point in points.items() if point['row']['series'] == first}
    assert fit(points, one)['stop'] == ['not-identifiable']
    ratios.pop(next(iter(ratios)))
    with pytest.raises(ValueError, match='partial series'):
        fit(points, ratios)


def test_hold_out_both_k_series(probes):
    points = probes[LOCAL]
    bodies = sorted({point['row']['body'] for point in points.values()})
    ratios = {}
    for key, point in points.items():
        requested = point['curve'].share * (1.01 + bodies.index(point['row']['body']) * .002)
        ratios[key] = point['curve'].price(requested) / point['reference']
    result = fit(points, ratios)
    for body, fold in result['folds'].items():
        expected = [entry['inverse']['low'] for entry in result['rows'].values() if entry['body'] != body]
        assert fold['training_points'] == len(expected) == 60
        assert fold['service'] == median(expected) != result['service']
        changed = {key: (value * 2 if points[key]['row']['body'] == body else value) for key, value in ratios.items()}
        assert fit(points, changed)['folds'][body] == fold


def test_equal_loss_and_clipped_slow_stop(probes):
    points = probes[LOCAL]
    for scale, kind in ((1, 'at-share'), (1.1, 'below-share')):
        result = fit(points, synthetic(points, lambda curve: scale * curve.fair))
        assert result['stop'] == ['no-held-out-shrinkage', 'fair-share-boundary']
        assert result['inverse_counts'] == {kind: 72} and result['service'] is None
        assert result['median_inverse_interval'] == [result['domain'][0]] * 2


def test_unreachable_saturation_must_stop(probes):
    points = probes[LOCAL]
    result = fit(points, synthetic(points, lambda curve: .9 * curve.fastest))
    assert result['uncapped_loss'] == pytest.approx(.318267, abs=1.e-6)
    assert result['held_out_loss'] == pytest.approx(.105394, abs=1.e-6)
    assert result['inverse_counts'] == {'above-plateau': 72}
    low, high = result['median_inverse_interval']
    assert low == pytest.approx(181.187, abs=.001) and high == result['domain'][1]
    assert all(fold['interval'][1] == high and fold['service'] < high for fold in result['folds'].values())
    assert result['stop'] == ['peak-boundary'] and result['service'] is None
    contact = fit(points, synthetic(points, lambda curve: curve.fastest))
    assert contact['inverse_counts'] == {'at-plateau': 72} and contact['median_inverse_interval'] == [low, high]
    assert contact['stop'] == ['peak-boundary'] and contact['service'] is None


def test_reject_unphysical(probes):
    point = next(iter(probes[LOCAL].values()))
    for bad in (math.nan, -1, math.inf, False, 0, '30'):
        with pytest.raises(ValueError):
            inverse(point['curve'], bad)
