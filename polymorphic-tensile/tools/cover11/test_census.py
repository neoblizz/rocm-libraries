"""Usage: tools/cover11/cpu.sh python3 -m pytest -q tools/cover11/test_census.py."""

from collections import Counter

import pytest

from cover11 import census
from graph_origami.evidence import parse


@pytest.mark.parametrize('code,pair', [(13, 'f8n/b8n'), (14, 'b8n/f8n')])
def test_resolve_joint_dtype_without_mutating_legacy_buckets(code, pair):
    problem = dict(DataType=code, DataTypeA=code, DataTypeB=code, DestDataType=4, TransposeA=True, TransposeB=False,
                   StridedBatched=True)
    assert census.axes(problem) == (pair + '/f16', 'TN')
    assert census.prior.reason(problem, census.prior.axes(problem)[0]) == census.TYPES


def test_duplicate_index_keeps_entries_without_manufacturing_a_witness():
    entries = b'\n- SolutionIndex: 1\n  MacroTile0: 64\n  MacroTile1: 64' * 2
    assert census.tiles(entries) == ({'small': 2}, {1: 'ambiguous-index'})
    with pytest.raises(ValueError, match='no solution entries'):
        census.tiles(b'')


def test_reconcile_keyed_and_unkeyed_populations():
    result = parse(census.OUTPUT.read_bytes())
    files = result['files']
    assert census.totals(files) == dict(files=859, solutions=378676, exact_keys=38544371, file_cells=7293)
    previous = parse(census.prior.OUTPUT.read_bytes())
    assert files.keys() == previous['files'].keys()
    cells = Counter()
    for path, item in files.items():
        assert item['reason'] == previous['files'][path]['reason']
        assert item['solutions'] == sum(item['by_macro'].values())
        assert item['keys'] == sum(item['by_macro_size'].values())
        if item['reason'] == census.PASS:
            for cell, count in previous['files'][path]['strata'].items():
                cells['/'.join((item['dtype'], item['layout'], cell))] += count
        if item['family'] in ('FreeSize', 'StreamK'):
            assert item['keys'] == 0
    assert cells == result['screened']['keys_by_stratum']
    assert sum(cells.values()) == 6130048 and len(cells) == 496
    assert result['screened']['solutions'] == 21601
