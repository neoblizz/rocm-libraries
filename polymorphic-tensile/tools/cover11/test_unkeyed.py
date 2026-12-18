"""Usage: tools/cover11/cpu.sh python3 -B -m pytest -q tools/cover11/test_unkeyed.py."""

import pytest

from cover11 import unkeyed
from graph_origami.evidence import ROOT, parse, sha


def test_file_default_does_not_override_a_streamk_solution():
    defaults = dict(StreamK=0, GlobalSplitU=1, GlobalSplitUAlgorithm='MultipleBuffer', StreamKAtomic=0)
    row = dict(StreamK=3, GlobalSplitU=0, InternalSupportParams=dict(SupportUserGSU=True))
    counts = unkeyed.schedules(dict(DefaultSolution=defaults, Solutions=[row, {}, dict(GlobalSplitU=7)]))
    assert counts['policies'] == {'None/StaticGrid': 2, 'StreamK/StaticGrid': 1}
    assert counts['gsu'] == {'0': 1, '1': 1, '7': 1} and counts['inherited_gsu'] == 1
    assert counts['algorithm'] == {'MultipleBuffer': 3}
    assert counts['user_gsu_source'] == {'true': 1, 'unspecified': 2}


@pytest.mark.parametrize('key', ['ExactLogic', 'RangeLogic'])
def test_reject_lookup_tables(key):
    with pytest.raises(ValueError, match='unexpected lookup'):
        unkeyed.schedules({key: [[123, 4]]})


def test_grouped_source_not_counted_as_a_dense_shape():
    example = dict(DataType=7, DestDataType=7, TransposeA=True, TransposeB=False, StridedBatched=True,
                   UseBias=1, BiasSrc='D', UseScaleAlphaVec=True, Activation=True, ActivationType='hipblaslt_all')
    assert unkeyed.shape_gate(example) == ('dense', 'L')
    assert unkeyed.shape_gate(dict(example, GroupedGemm=True)) == ('grouped', 'not_strided_dense')
    assert unkeyed.shape_gate(dict(example, SwizzleTensorA=True))[0] == 'sparse_or_swizzled'


def test_guard_binds_the_three_disjoint_families_without_admitting_any():
    guard = parse((ROOT / 'graph/edits/codex-cover11-unkeyed.json').read_bytes())
    raw = unkeyed.OUTPUT.read_bytes()
    assert guard['evidence']['sha256'] == sha(raw)
    assert not any(guard['counts']['admitted_schedules'].values())
    assert guard['predicted_delta']['edit'] is guard['measured_delta'] is None
    data = parse(raw)
    for family, group in data['families'].items():
        assert all(group[key] == count for key, count in guard['counts'][family].items())
        assert group['solutions'] == sum(group['policies'].values()) == sum(group['gsu'].values())
    assert len(data['files']) == sum(item['files'] for item in data['by_selector'].values()) == 311
    assert sum(item['solutions'] for item in data['by_source_gate'].values()) == 77918
