"""Usage: PYTHONPATH=tools:<extension-build>/py python3 -m pytest tools/graph_origami/native_checks.py"""

import copy

import pytest

from graph_origami import backend, extensions, freeze, switched
from graph_origami.evidence import parse, verified


@pytest.fixture(scope='module')
def history():
    panel, graph = freeze.inputs()
    archive = parse(verified(freeze.STOCK, switched.STOCK_ARCHIVE))
    return panel, graph, archive['rows']


def example(history, edit):
    panel, graph, references = history
    index, case = next((index, row) for index, row in enumerate(panel['rows'])
                       if row['edit_id'] == edit and references[index]['delta_pct'] is not None)
    kernel = panel['kernels'][case['uid']]
    before, after, *_ = backend.close(kernel, case['cell'], case['base'], case['edit'], graph,
                                      revision=extensions.NATIVE)
    return kernel, before, after, references[index]


def test_no_selector_off_switch_and_stagger(history, monkeypatch):
    api = backend.binding(extensions.NATIVE)
    for name in dir(api):
        if name.startswith(('rank_', 'select_', 'predict_')):
            monkeypatch.setattr(api, name, lambda *_: pytest.fail('selector called'))
    kernel, before, after, reference = example(history, 'cap')
    original = copy.deepcopy((kernel, before, after))
    result = extensions.transition(kernel, before, after, switched.PRIMARY, reference)
    assert result['before']['launch']['stagger']['staggerU'] > 2
    assert result['after']['launch']['stagger']['staggerU'] == 2
    for side in ('before', 'after'):
        price = result[side]
        assert price['costs']['stock'] == reference[side]['cycles']
        assert price['costs']['traffic'] == price['costs']['all']
        assert price['observables']['traffic']['resident_workers'] == min(price['launch']['grid'],
                                                                          32 * before['occupancy'])
        assert price['launch']['warm'] and price['launch']['mapping']['wgm'] == 8
    assert (kernel, before, after) == original
    for change in (dict(input_sha256='0' * 64), dict(cycles=1.0)):
        with pytest.raises(ValueError, match='stock inputs or cycles'):
            extensions.endpoint(kernel, before, ['traffic'], reference['before'] | change)


def test_override_and_no_automatic_mapping(history):
    kernel, before, after, _ = example(history, 'uso1')
    override = dict(before, SU_eff_override=2, SU_eff_at=backend.core._su_sig(before))
    assert extensions.resolved_launch(override, kernel)[0]['stagger']['staggerU'] == 2
    assert extensions.resolved_launch(after, kernel)[0]['stagger']['staggerU'] == 0
    with pytest.raises(ValueError, match='automatic mapping'):
        extensions.resolved_launch(dict(before, WGM=0), kernel)
    with pytest.raises(ValueError, match='unknown mechanisms'):
        extensions.transition(kernel, before, after, ['auto'])


def test_split_y_post_and_planned_static(history):
    kernel, before, after, reference = example(history, 'under')
    result = extensions.transition(kernel, before, after, ['fixup'], reference)
    left, right = result['before'], result['after']
    assert right['launch']['parts'] == after['GSU'] > 1
    assert right['launch']['grid'] == left['launch']['grid'] * after['GSU']
    assert right['launch']['reduction'] == 'parallel'
    assert right['observables']['fixup']['partial_bytes'] > 0
    kernel, _, after, _ = example(history, 'sk_sk3')
    launch, _ = extensions.resolved_launch(after, kernel)
    assert launch['grid'] == after['planned_grid'] and not launch['dynamic']
    assert launch['reduction'] == after['planned_reduction'] and not launch['warm']
    assert launch['mall_phase_excess'] == launch['dram_phase_excess'] == 0
    for missing in ('planned_grid', 'planned_reduction'):
        with pytest.raises(ValueError, match='resolved'):
            extensions.resolved_launch({key: value for key, value in after.items() if key != missing}, kernel)


def test_queue_fixed_for_both_arms(history):
    kernel, before, after, reference = example(history, 'ws_SQ')
    result = extensions.transition(kernel, before, after, ['all', 'stock'], reference)
    left, right = result['before'], result['after']
    assert left['launch']['dynamic'] and not left['launch']['work_stealing']
    assert right['launch'] == dict(left['launch'], work_stealing=True)
    assert right['launch']['grid'] == after['queue_grid'] and right['launch']['parts'] == after['queue_parts']
    assert right['observables']['all']['tickets'] > left['observables']['all']['tickets'] > 0
    assert result['delta_cycles']['stock'] == 0
    with pytest.raises(ValueError, match='stealing requires'):
        extensions.resolved_launch(dict(after, TPS='DP', GSU=1), kernel)


def test_frozen_reversed_loco(history, monkeypatch):
    from graph_origami.extended_score import FROZEN

    panel, graph, references = history
    api = backend.binding(extensions.NATIVE)
    for name in dir(api):
        if name.startswith(('rank_', 'select_', 'predict_')):
            monkeypatch.setattr(api, name, lambda *_: pytest.fail('selector called'))
    prices = parse(verified(switched.SWITCHED, FROZEN))['rows']
    for local in (False, True):
        study = [(case, reference, price) for case, reference, price in zip(panel['rows'], references, prices, strict=True)
                 if case['cohort'] == 'E' and (case['cell']['arch'] == 'gfx1201') == local]
        kernels = {case['uid']: panel['kernels'][case['uid']] for case, *_ in study if not case['refusal']}
        for case, reference, price in reversed(study):
            kernel = None if case['refusal'] else kernels[case['uid']]
            assert switched.switched_row(case, kernel, graph, reference) == price
