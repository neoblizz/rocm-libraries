"""Usage: PYTHONPATH=tools python3 -B -m pytest -q tools/test_graph_auto_gsu.py"""

import pytest

import graph_core as graph


CELL = dict(arch='gfx942', M=128, N=64, K=6144, MT0=64, MT1=64, DU=64,
            SU=32, shift=1, mapping=0, GSU=-1, GA=3, sync_per_wg=8, wg_threads=256)


@pytest.mark.parametrize('changes,split', [({}, 32), ({'batch': 8}, 19), ({'arch': 'gfx1201'}, 32),
                                           ({'M': 64 * 305}, 1), ({'GSU': 7}, 7),
                                           ({'sync_per_wg': 409600 * 8}, 32),
                                           ({'sync_per_wg': 409600 * 8 + 1}, 1)])
def test_auto_matches_resolved_launch(changes, split):
    cell = dict(CELL, **changes)
    explicit = dict(cell, GSU=split)
    assert graph.regime(cell) == graph.regime(explicit)
    assert graph.mechanism_state(cell) == graph.mechanism_state(explicit)
    assert graph.correctness(cell) == graph.correctness(explicit)
    assert cell['GSU'] == changes.get('GSU', -1)


def test_split_remainder_can_cross_mask_or_prefetch_threshold():
    assert graph.effective_su(32, 1, 6144, 64, -1, cell=CELL) == 1
    assert graph.effective_su(32, 1, 6208, 64, -1, cell=dict(CELL, K=6208)) == 2
    assert graph.effective_su(32, 1, 6208, 64, 32, 4) == 2
    assert graph.correctness(CELL)['ROW_UNIFORM']
    assert not graph.correctness(dict(CELL, K=6208))['ROW_UNIFORM']


def test_auto_needs_geometry_and_respects_accumulation_gate():
    with pytest.raises(ValueError, match='auto GSU'):
        graph.effective_su(32, 1, 6144, 64, -1)
    with pytest.raises(ValueError, match='auto GSU'):
        graph.regime(dict(CELL, MT1=0))
    ops = graph.parse_edit('add_node(USO,mode=1)')
    assert not graph.apply_edit(CELL, ops)[2]
    assert graph.apply_edit(dict(CELL, GA=0), ops)[2]
    assert graph.apply_edit(dict(CELL, GA=None), ops)[2]
    assert not graph.apply_edit(dict(CELL, GA=0, K=64), ops)[2]


def test_trigger_effect_and_streamk_incumbent():
    explicit = dict(CELL, GSU=32)
    single = dict(CELL, GSU=1)
    assert graph.trigger_effect(CELL, single) == graph.trigger_effect(explicit, single) == (['GlobalSplitU'], [])
    assert graph.trigger_effect(CELL, explicit) == graph.trigger_effect(explicit, CELL) == ([], [])
    assert graph.trigger_effect(single, CELL) == graph.trigger_effect(single, explicit)
    ops = graph.parse_edit('add_node(StreamK)')
    auto, fixed = [graph.apply_edit(cell, ops)[0] for cell in (CELL, explicit)]
    assert auto['GSU_inc'] == -1 and auto['GSU'] == 1
    assert graph.streamk_structure(auto) == graph.streamk_structure(fixed)
    assert graph.streamk_structure(dict(auto, sync_per_wg=409600 * 8 + 1)) == graph.streamk_structure(
        dict(fixed, GSU_inc=1))
