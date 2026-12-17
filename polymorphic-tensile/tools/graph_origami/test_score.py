"""Usage: PYTHONPATH=tools:<binding-build>/py python3 -m pytest tools/graph_origami/test_score.py"""

import math
import sys

import numpy as np
import pytest

from graph_origami import outcomes, score


@pytest.mark.parametrize('value', [True, None, '-100', -101, 'inf', 'NaN', sys.float_info.max])
def test_invalid_observations(value):
    with pytest.raises(ValueError):
        outcomes.number(value)


def test_floors_and_ordered_ties():
    with pytest.raises(ValueError):
        outcomes.number('-0.01', floor=True)
    assert outcomes.number('0', floor=True) == 0
    assert score.spearman(np.array([0, 0]), np.array([1, 2])) is None
    assert score.spearman(np.array([0, 0, 1]), np.array([1, 2, 3])) == pytest.approx(math.sqrt(3) / 2)


def row(problem, value, price, floor=1.):
    return dict(uid=problem, problem=problem, observed=value, prices={'model': price, 'zero': 0.},
                noise='repeat' if floor is not None else 'unknown', floor=floor)


def test_resolution_unknown_and_fallback():
    rows = [row('one', 1., 1.), row('two', -2., 0.), row('three', -4., -3.), row('four', 8., None, None)]
    with pytest.raises(ValueError, match='unpaired'):
        score.evaluation(rows, ['zero', 'model'])
    panel = score.evaluation(rows, ['zero', 'model'], fallback=True)
    assert panel['sign'] == dict(count=2, fraction=.5, fraction_with_floor=2 / 3)
    assert panel['magnitude'] == dict(count=1, fraction=.25, fraction_with_floor=1 / 3)
    model = panel['models']['model']
    assert model['fallback'] == model['ties'] == 1
    assert model['sign_accuracy'] == .5 and model['magnitude_accuracy'] == 1.
    assert panel['models']['zero']['sign_accuracy'] == 0


def test_problem_weights_and_paired_gap():
    rows = [row('one', 100., 100.)] * 7 + [row('two', 10., 10.), row('three', 20., 20.)]
    result = score.evaluation(rows, ['zero', 'model'])
    baseline = result['models']['zero']
    assert baseline['row_error'] == pytest.approx(math.log(2))
    assert baseline['problem_error'] == baseline['uid_error'] == pytest.approx(math.log(1.2))
    assert baseline['gap_ci'] == [0., 0.]
    model = result['models']['model']
    assert model['gap_vs_zero'] == pytest.approx(-math.log(1.2)) and model['gap_ci'][1] < 0
    assert model['sign_ci'] == [1., 1.]


def test_digest_backed_join_rejects_corruption():
    frame, predictions, _ = outcomes.stock_archive()
    cases = frame['rows']
    position = next(index for index, result in enumerate(predictions) if result['refusal'])
    for index, change in ((0, {'uid': None}), (0, {'delta_cycles': 123}), (position, {'delta_pct': 0.})):
        broken = list(predictions)
        broken[index] = broken[index] | change
        with pytest.raises(ValueError):
            outcomes.forecast_join(cases, broken)
    for broken in (predictions[:-1], predictions[::-1], predictions + predictions[:1]):
        with pytest.raises(ValueError):
            outcomes.forecast_join(cases, broken)


def test_reference_panels_and_exclusions():
    rows, _ = outcomes.rows_and_receipt()
    paired = [item for item in rows if item['cohort'] == 'E' and not item['refusal']]
    assert len(paired) == 204 and len({item['uid'] for item in paired}) == 43
    assert all(item['prices']['stock'] == 0 for item in paired if item['family'] != 'streamk+ws')
    struct = [item for item in rows if item['cohort'] == 'STRUCT']
    assert {item['uid'] for item in struct}.isdisjoint(item['uid'] for item in paired)
    result = score.evaluation(struct, ['p3_structure', 'zero', 'stock'])
    assert result['models']['p3_structure']['problem_error'] == pytest.approx(.110183, abs=1.e-6)
    assert result['models']['zero']['problem_error'] == pytest.approx(.234186, abs=1.e-6)
    assert result['models']['stock']['ties'] == 22 and result['sign']['count'] == 21


def test_loco_is_invariant_without_other_study():
    from graph_origami.freeze import forecast, inputs

    panel, graph = inputs()
    _, archive, _ = outcomes.stock_archive()
    for held in ('gfx1201', 'cdna'):
        pairs = [(case, price) for case, price in zip(panel['rows'], archive, strict=True)
                 if case['cohort'] == 'E' and (case['cell']['arch'] == 'gfx1201') == (held == 'gfx1201')]
        kernels = {case['uid']: panel['kernels'][case['uid']] for case, _ in pairs if not case['refusal']}
        for case, price in reversed(pairs):
            assert forecast(case, kernels, graph) == price
