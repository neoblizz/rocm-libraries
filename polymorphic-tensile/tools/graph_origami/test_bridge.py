"""Usage: PYTHONPATH=tools:<stock-build>/py python3 -m pytest tools/graph_origami/test_bridge.py"""

from copy import deepcopy

import pytest

import graph_core as core
from graph_origami import backend, bridge, menu
from graph_origami.evidence import encode


def test_one_joint_price_no_structure_changes_or_selector(monkeypatch):
    case, kernel = bridge.case_inputs('F-6636724d3ff1')
    graph = bridge.fixed_graph()
    original = encode([graph, case, kernel])
    api = backend.binding()
    for name in dir(api):
        if name.startswith(('rank_', 'select_', 'predict_')):
            monkeypatch.setattr(api, name, lambda *_: pytest.fail('selector called'))
    for name in ('predict', 'log_cost', 'load_constants', '_measured_support'):
        monkeypatch.setattr(core, name, lambda *_args, **_kwargs: pytest.fail('old price or timing anchor'))
    price = bridge.predict(case['edit'], kernel, case['cell'], graph=graph)
    assert price['status'] == 'projected_tie' and price['delta_pct'] == 0
    assert price['edited']['SU'] == 0 and price['edited'][core.REQ]['SU'] == price['reference']['SU'] > 0
    assert price['edge_ids'] == ['perf:CHANNEL_CAMPING->TIME', 'perf:SHARED_OPERAND_REUSE->TIME']
    with pytest.raises(ValueError, match='duplicate weight id'):
        bridge.attach([price, price], graph)
    marked = bridge.attach([price], graph)
    table = marked.pop('origami')['weights']
    assert table == {price['weight_id']: price['weight']}
    for edge in marked['edges']:
        if edge['id'] in price['edge_ids']:
            assert edge['type'] == 'perf' and edge.pop('origami_weight_ids') == [price['weight_id']]
    assert encode(marked) == encode(graph)
    assert encode([graph, case, kernel]) == original
    bad = deepcopy(price)
    bad['edge_ids'].append('clamp:USO1->StaggerU')
    with pytest.raises(ValueError):
        bridge.attach([bad])
    bad['weight']['edge_ids'] = bad['edge_ids']
    bad['weight_id'] = bridge.sha(encode(bad['weight']))
    with pytest.raises(ValueError, match='weight edge'):
        bridge.attach([bad])
    graph['edges'].pop()
    with pytest.raises(ValueError, match='fixed structural'):
        bridge.predict(case['edit'], kernel, case['cell'], graph=graph)


@pytest.mark.parametrize('change', [dict(base_us=1), dict(meas_pct=1), dict(_req={'SU': 0}), dict(GSU=True),
                                   dict(uid='0uBAD'), dict(uso=3), dict(occupancy=0), dict(grouped=True)])
def test_no_injected_fields(change):
    case, kernel = bridge.case_inputs('C1')
    with pytest.raises(ValueError):
        bridge.predict(case['edit'], kernel, case['cell'] | change)


@pytest.mark.parametrize('change', [dict(mapping=False), dict(n_sum_idx=True), dict(SU=32.), dict(PGR=2.),
                                   dict(ws_bpe=4.), dict(fusedA2A=0), dict(persistent=0), dict(shift=0.),
                                   dict(prepacked=0), dict(occupancy=1.), dict(SU_eff_override=0.),
                                   dict(SU_eff_override=0, SU_eff_at=[32, 1, 128, 64, True, 2])])
def test_raw_types_before_binding(change, monkeypatch):
    case, kernel = bridge.case_inputs('K1s')
    monkeypatch.setattr(backend, 'bind', lambda *_args, **_kwargs: pytest.fail('accepted malformed input'))
    with pytest.raises(ValueError):
        bridge.predict(case['edit'], kernel, case['cell'] | change)


def test_rehashed_but_inapplicable_routes_and_contradictory_summary():
    case, kernel = bridge.case_inputs('K1s')
    direct = bridge.predict(case['edit'], kernel, case['cell'], base_edit=case['base'])
    for extra in ('perf:SummationSplit->GRID_FILL', 'sub:SummationSplit~StaggerU', 'perf:QUEUE_ATOMIC->TIME',
                  'perf:GRID_FILL->TIME'):
        bad = deepcopy(direct)
        bad['edge_ids'].append(extra)
        bad['weight']['edge_ids'] = bad['edge_ids']
        bad['weight_id'] = bridge.sha(encode(bad['weight']))
        with pytest.raises(ValueError):
            bridge.attach([bad])
    for key, value in [('delta_pct', 0), ('status', 'projected_tie'), ('refusals', []), ('uid', None), ('needs', [])]:
        with pytest.raises(ValueError, match='summary'):
            bridge.attach([direct | {key: value}])
    result = menu.propose(case['base'], kernel, case['cell'], available=['WORKSPACE'])
    wrong = deepcopy(result['prices'][1])
    wrong['edge_ids'] = [key for key in wrong['edge_ids'] if not key.startswith('sub:')] + ['sub:StripA~StaggerU']
    wrong['weight']['edge_ids'] = wrong['edge_ids']
    wrong['weight_id'] = bridge.sha(encode(wrong['weight']))
    with pytest.raises(ValueError, match='not a weight edge'):
        bridge.attach([wrong])


def test_unsupported_is_not_zero():
    case, kernel = bridge.case_inputs('m5f2598e925')
    price = bridge.predict(case['edit'], kernel, case['cell'])
    assert 'dp_gsu_unmodeled' in price['refusals'] and price['delta_pct'] is None
    assert price['weight']['projection']['delta_pct'] < -80
    case, kernel = bridge.case_inputs('K1s')
    split = bridge.predict(case['edit'], kernel, case['cell'], base_edit=case['base'])
    assert split['delta_pct'] is None and split['weight']['projection']['delta_pct'] == 0
    assert split['needs'] == ['WORKSPACE']
    for edit in ('add_node(KernelSubstitution)', 'set(MacroTile0=999)', 'set(WorkGroupMapping=0)',
                 'add_node(USO,mode=1);add_node(StreamK)', 'add_node(StreamK,WA=hybrid)',
                 'add_node(StreamK,WA=static,parts=4)'):
        with pytest.raises(ValueError):
            bridge.predict(edit, kernel, case['cell'])
    for edit, reason in [('add_node(KRing)', 'kring_work_unpriced'), ('add_node(StripA)', 'packing_unpriced')]:
        quote = bridge.predict(edit, kernel, case['cell'])
        assert quote['status'] == 'unsupported' and reason in quote['refusals']


def test_filter_before_pricing_and_only_declared_contracts(monkeypatch):
    case, kernel = bridge.case_inputs('K1s')
    original = bridge.endpoint
    priced = []

    def capture(incumbent, cell, method):
        assert incumbent == kernel and not cell.get('kernel_substituted')
        priced.append(cell)
        return original(incumbent, cell, method)

    monkeypatch.setattr(bridge, 'endpoint', capture)
    result = menu.propose(case['base'], kernel, case['cell'])
    assert len(priced) == 2 and not result['candidates'] and not result['ranked']
    assert any('missing contract' in reason for row in result['excluded'] for reason in row['reasons'])
    result = menu.propose(case['base'], kernel, case['cell'], available=['WORKSPACE'])
    assert len(result['candidates']) == 4 and not result['ranked']
    assert all(item['status'] == 'unsupported' and item['recovery_pct'] is None for item in result['candidates'])
    assert all('KernelSubstitution' not in item['edit'] for item in result['candidates'])


def test_fixed_menu_ignores_all_empirical_contents(monkeypatch):
    case, kernel = bridge.case_inputs('C1')
    expected = menu.propose(case['base'], kernel, case['cell'], requirement='col')
    patterns = core.load_patterns()
    for pattern in patterns:
        pattern.update(measured_recovery=object(), derived_from=object(), costs=object(), expected_recovery=object())
    monkeypatch.setattr(core, 'load_patterns', lambda: patterns)
    monkeypatch.setattr(core, 'predict', lambda *_args, **_kwargs: pytest.fail('old graph price'))
    result = menu.propose(case['base'], kernel, case['cell'], requirement='col')
    assert encode(expected) == encode(result)
    assert len(result['candidates']) == 4 and not result['ranked']
    assert len(result['candidates'][0]['patterns']) == 2
    assert all(item['recovery_pct'] == 0 for item in result['candidates'])
