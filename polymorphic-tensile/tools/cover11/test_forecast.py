"""Usage: tools/cover11/cpu.sh python3 -m pytest -q tools/cover11/test_forecast.py."""

from cover11 import forecast, price
from ga3_10 import replicate
from graph_origami.evidence import parse, sha
from perfwave9.panel import compact


def test_prediction_record_selects_method_not_incumbent():
    previous = parse(replicate.HELD.read_bytes())
    paths = forecast.graph_paths(previous)
    assert set(paths) == set(price.METHODS + [price.EDIT])
    rows = {str(mode): dict(ga=mode, delta_pct={price.EDIT: dict(edit=[1., 1., 3., 4., 5., 0.])}) for mode in (2, 3)}
    doc = dict(rows=rows, graph_paths=paths, ops=[], primary={}, secondaries=[], regime='test', peer='peer',
               disjoint_sha256='admission', peer_sha256={}, components_sha256='test')
    raw = compact(doc)
    record = forecast.record('L3', doc, raw, previous, 'model', 'frozen')
    assert record['measured_delta'] is None and record['evidence']['forecast'] == sha(raw)
    assert [(item['method'], item['pred_pct']) for item in record['predictions']] == [('F2+GA3', 4.), ('Fp', 1.)]
    assert not record['structural_changes']
