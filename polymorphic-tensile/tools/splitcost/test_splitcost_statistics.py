"""Usage: PYTHONPATH=tools python3 -B -m pytest -q tools/splitcost/test_splitcost_statistics.py."""

import numpy as np
import pytest

from graph_origami.score import spearman
from splitcost.statistics import cluster_weights, contrasts, pair, rank_correlation, score, weighted_median


def test_weighted_draws():
    inverse = np.array([0, 0, 0, 1, 2, 2])
    counts = cluster_weights(inverse, 'uid', 200)
    weights = cluster_weights(inverse, 'problem', 200)
    assert (weights == counts[:, inverse]).all()
    assert set(np.unique(weights.sum(axis=1))) == set(range(3, 10))
    left = np.array([1, 3, 5, 7, 9, 1])
    right = np.array([1, 1, 5, 3, 4, 9])
    expected = [np.median(np.repeat(left, sample)) for sample in weights]
    assert np.array_equal(weighted_median(left, weights), expected)
    correlations = [spearman(np.repeat(left, sample), np.repeat(right, sample)) for sample in weights]
    rho = rank_correlation(left, right, weights)
    assert rho['estimate'] == pytest.approx(correlations[0])
    assert rho['ci95'] == pytest.approx(np.quantile([val for val in correlations[1:] if val is not None], [.025, .975]))
    assert rank_correlation(left * 0, right, weights)['estimate'] is None


def test_host_order():
    blocks = [[[1, 2], [3, 4]] for _ in range(8)]
    observation = pair(dict(blocks=blocks, host_slots=[1, 3, 4, 2, 3, 1, 2, 4] * 4))
    assert observation['host_at_least_event'] == 32 and observation['host_over_event_max'] == 1
    with pytest.raises(ValueError):
        pair(dict(blocks=blocks[:-1], host_slots=[1] * 32))


def test_signed_size_and_resolution():
    rows = [dict(arch='gfx942', uid='first', problem='p1', floor=2., observed=10.,
                 prices={'stock': 0., 'zero': 0., 'ext': -10., 'ext+cost': 10.})]
    controls = score(rows, 'uid', 50)['models']
    assert controls['ext']['signed_within_floor']['estimate'] == 0
    assert controls['ext']['absolute_within_floor']['estimate'] == 1
    assert controls['ext+cost']['loss']['estimate'] == 0 and controls['zero']['sign_accuracy']['estimate'] == 0
    for observed in (2., 4.):
        data = score([rows[0] | dict(observed=observed)], 'uid', 50)
        assert data['sign_resolved']['estimate'] == int(observed > 2.)
        assert data['models']['ext']['absolute_within_floor']['estimate'] is None
    with pytest.raises(ValueError):
        score(rows * 2, 'uid', 50)


@pytest.mark.parametrize(('first', 'second', 'passed'), [(-1, -1, True), (-1, 0, False), (0, -1, False)])
def test_fixed_sequence(first, second, passed):
    models = {'ext+cost': {key: dict(loss=dict(ci95=[-2, high])) for key, high in [('vs_zero', first), ('vs_ext', second)]}}
    verdict = contrasts(dict(uid=dict(models=models)))
    assert verdict['H1']['passed'] == verdict['H2']['confirmatory'] == (first < 0)
    assert verdict['H2']['passed'] == passed
