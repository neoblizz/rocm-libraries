"""Usage: PYTHONPATH=tools:<binding-build>/py python3 -m pytest tools/graph_origami/test_backend.py"""

import copy
import math
import sys

import pytest

from graph_origami import backend, freeze
from graph_origami.evidence import csv_rows, parse


@pytest.fixture(scope='module')
def inputs():
    return freeze.inputs()


def example(inputs, edit_id):
    panel, graph = inputs
    row = next(row for row in panel['rows'] if row['edit_id'] == edit_id and not row['refusal'])
    return row, panel['kernels'][row['uid']], graph


@pytest.mark.parametrize('value', [sys.float_info.max, 0, -0.5, math.nan, math.inf, None, True])
def test_invalid_latency(value):
    assert not backend.valid_cost(value)


@pytest.mark.parametrize('pair', [(1, 0), (0, 1), (1, 1)])
def test_rejected_side_is_not_a_tie(inputs, monkeypatch, pair):
    row, kernel, graph = example(inputs, 'uso1')
    costs = iter(sys.float_info.max if reject else 1234.0 for reject in pair)
    monkeypatch.setattr(backend.binding(), 'compute_total_latency', lambda *_: next(costs))
    result = backend.predict(row['edit'], kernel, row['cell'], graph=graph)
    assert result['refusal'] == 'stock_rejected'
    assert result['delta_pct'] is result['delta_cycles'] is None
    assert not result['compatible']


def test_closed_reference_and_no_rank(inputs, monkeypatch):
    row, kernel, graph = example(inputs, 'cap')
    monkeypatch.setattr(backend.binding(), 'rank_configs', lambda *_: pytest.fail('selector called'))
    original = copy.deepcopy((row, kernel, graph))
    result = backend.predict(row['edit'], kernel, row['cell'], base_edit=row['base'], graph=graph)
    assert result['before']['mapping'] == result['after']['mapping'] == 0
    assert result['before']['effective_su'] > result['after']['effective_su'] == 2
    assert result['before']['stream_k'] == result['after']['stream_k'] == 0
    assert result['before']['cycles'] == result['after']['cycles'] > 0
    assert result['projected_tie'] and result['delta_pct'] == 0
    assert original == (row, kernel, graph)


def test_static_gsu_and_queue_are_not_confused(inputs):
    row, kernel, graph = example(inputs, 'under')
    result = backend.predict(row['edit'], kernel, row['cell'], base_edit=row['base'], graph=graph)
    assert result['before']['gsu'] == 1 < result['after']['gsu']
    assert not result['grid_compatible'] and 'dp_gsu_unmodeled' in result['after']['launch']['flags']
    assert result['delta_pct'] == 0
    queue, incumbent, _ = example(inputs, 'ws_SQ')
    result = backend.predict(queue['edit'], incumbent, queue['cell'], base_edit=queue['base'], graph=graph)
    assert result['before']['stream_k'] == result['after']['stream_k'] == 4
    assert result['after']['stealing'] and not result['before']['stealing']
    assert result['before']['launch']['expected_grid'] == queue['cell']['queue_grid']
    assert not result['compatible']


def test_inert_substitution_and_invalid_gate_refused(inputs):
    row, kernel, graph = example(inputs, 'uso1')
    for edit in ('add_node(KernelSubstitution,MT0=128)', 'set(DepthU=32)',
                 'add_node(USO,mode=1);add_node(SummationSplit,g=4,GA=1)'):
        with pytest.raises(ValueError):
            backend.predict(edit, kernel, row['cell'], graph=graph)


def test_binding_corruption(inputs):
    row, kernel, graph = example(inputs, 'uso1')
    for broken in [dict(row, source_index=kernel['index'] + 1), dict(row, cell=dict(row['cell'], DU=0))]:
        with pytest.raises(ValueError):
            freeze.forecast(broken, {row['uid']: kernel}, graph)
    for uid in ('', '0u0', '0u00001', 'invalid'):
        with pytest.raises(ValueError):
            backend.bind(dict(kernel, uid=uid), row['cell'])
    with pytest.raises(ValueError):
        parse('{"a":1,"a":2}')
    with pytest.raises(ValueError):
        list(csv_rows(b'a,b\n1,2,3\n'))


def test_no_outcomes_or_training(inputs, monkeypatch):
    panel, graph = inputs
    assert panel['calibration'] == []
    assert len(panel['rows']) == 330
    monkeypatch.setattr(freeze, 'predict', lambda *_args, **_kw: pytest.fail('priced refused row'))
    for row in panel['rows']:
        assert not {'base_us', 'meas_pct', 'noise_pct', 'predicted_delta'}.intersection(row['cell'])
        if row['refusal']:
            assert freeze.forecast(row, panel['kernels'], graph)['delta_pct'] is None


def test_override_guard(inputs, monkeypatch):
    row, kernel, graph = example(inputs, 'uso1')
    monkeypatch.setenv('ANALYTICAL_GEMM_PICK', '128x256x32')
    with pytest.raises(ValueError, match='overrides'):
        backend.predict(row['edit'], kernel, row['cell'], graph=graph)
