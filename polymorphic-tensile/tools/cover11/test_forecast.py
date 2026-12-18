"""Usage: tools/cover11/cpu.sh python3 -m pytest -q tools/cover11/test_forecast.py."""

import pytest

from cover11 import forecast, price, secondary
from ga3_10 import replicate
from graph_origami.evidence import parse, sha
from perfwave9.panel import compact


def test_bf16_gradient_points_to_the_parent_pressure_clock_not_the_fallback():
    previous = parse(replicate.HELD.read_bytes())
    paths = forecast.graph_paths(previous, secondary.METHODS, 'L7')
    assert paths['Fp'] == previous['graph_paths']['Fp'] and 'native post' in paths['F2']
    assert 'F2 = Fp' in paths['F2'] and 'Fp8' not in paths and 'Fp-reuse' not in paths


def test_prediction_record_selects_method_not_incumbent():
    previous = parse(replicate.HELD.read_bytes())
    paths = forecast.graph_paths(previous, price.METHODS)
    assert set(paths) == set(price.METHODS + [price.EDIT])
    rows = {str(mode): dict(ga=mode, delta_pct={price.EDIT: dict(edit=[1., 1., 3., 4., 5., 0.])}) for mode in (2, 3)}
    doc = dict(rows=rows, graph_paths=paths, methods=price.METHODS, ops=[], primary={'GA3': ['Fp', 'zero']},
               secondaries=[], regime='test', peer='peer',
               disjoint_sha256='admission', peer_sha256={}, components_sha256='test')
    raw = compact(doc)
    record = forecast.record('L3', doc, raw, previous, 'model', 'frozen')
    assert record['measured_delta'] is None and record['evidence']['forecast'] == sha(raw)
    assert [(item['method'], item['pred_pct']) for item in record['predictions']] == [('F2+GA3', 4.), ('Fp', 1.)]
    assert not record['structural_changes']
    doc.update(graph_paths=forecast.graph_paths(previous, price.L4), methods=price.L4, primary={'GA3': ['Fp8', 'F0']})
    record = forecast.record('L4', doc, compact(doc), previous, 'model', 'frozen')
    assert [(item['method'], item['pred_pct']) for item in record['predictions']] == [('F2+GA3', 5.), ('Fp8', 4.)]
    assert 'F2' not in record['paths'] and 'Fp8' in record['paths']


def projection():
    cycles = dict(S=[7., 7., 11., 8., 10.], T=[13., 13., 17., 9., 16.])
    rows = {'case': dict(cycles=cycles, delta_pct={price.EDIT: dict(edit=price.deltas(cycles))})}
    bills = {arm: dict(f2=dict(total=values[-1] - 2., original=values[0]),
                       refill=dict(total=values[-1], cycles=2.)) for arm, values in cycles.items()}
    return rows, dict(case='case', arms=bills)


def test_d16_projects_the_unrounded_f2_bill_without_changing_c14():
    rows, components = projection()
    original = dict(zip(price.L4, rows['case']['delta_pct'][price.EDIT]['edit'], strict=True))
    methods = forecast.project_f2(rows, compact(components), price.L4)
    assert methods == ['F0', 'Fp', 'Fp-reuse', 'Fp8', 'F2', 'F2+GA3', 'zero']
    assert dict(zip(methods, rows['case']['delta_pct'][price.EDIT]['edit'], strict=True)) == {
        **original, 'F2': 100 * (14. / 8. - 1)}
    assert rows['case']['cycles']['S'] == [7., 7., 11., 8., 8., 10.]
    paths = forecast.graph_paths(parse(replicate.HELD.read_bytes()), secondary.METHODS, 'L6')
    assert 'i8' in paths['Fp'] and 'Fp8' not in paths and 'Fp-reuse' not in paths


def test_d16_rejects_missing_bills_changed_arms_and_refill_drift():
    rows, components = projection()
    with pytest.raises(ValueError, match='incomplete F2'):
        forecast.project_f2(rows, b'', price.L4)
    components['arms']['T']['refill']['cycles'] = 3.
    with pytest.raises(ValueError, match='refill'):
        forecast.project_f2(rows, compact(components), price.L4)
    rows, components = projection()
    rows['case']['delta_pct'][price.EDIT]['edit'][2] = 0.
    with pytest.raises(ValueError, match='changed C14 comparator'):
        forecast.project_f2(rows, compact(components), price.L4)
