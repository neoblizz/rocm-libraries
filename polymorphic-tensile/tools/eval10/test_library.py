"""Usage: PYTHONPATH=tools python3 -B -m pytest -q tools/eval10/test_library.py"""

from collections import Counter

import pytest

from eval10 import census
from graph_origami.evidence import parse
from perfwave9.inventory import dense_equality


def test_dense_equality_keys_require_all_four_documented_strides():
    dense = b'- - [1125, 512, 1, 2048, 2048, 512, 1125, 1125]'
    assert dense_equality(dense, True, True) == b'- - [1125, 512, 1, 2048]'
    with pytest.raises(ValueError, match='non-dense'):
        dense_equality(dense, False, True)
    with pytest.raises(ValueError, match='non-dense'):
        dense_equality(dense.replace(b'512, 1125', b'513, 1125'), True, True)


def test_census_covers_all_sources_and_preserves_unresolved_keys():
    record = parse(census.OUTPUT.read_bytes())
    files = record['files']
    assert len(files) == record['file_count'] == 859
    assert record['families']['gfx942'] == 679
    assert record['reasons'] == Counter(item['reason'] for item in files.values())
    assert record['reasons']['different_cu_count'] == 180
    assert record['reasons']['check_serialized_release'] == 30
    counts = Counter()
    for path, item in files.items():
        assert (item['reason'] == 'different_cu_count') == (not path.startswith('gfx942/'))
        if 'keys' not in item:
            continue
        assert sum(item['strata'].values()) == item['keys']
        assert item['strata'].keys() == item['first_exact'].keys()
        counts.update(item['strata'])
        for cell, example in item['first_exact'].items():
            if 'index' in cell:
                assert example['uid'] is None and example['tile'] is None
            else:
                assert census.macro_class(*example['tile'][:2]) == cell.split('/')[0]
    assert sum(counts.values()) == record['exact_keys'] == 35595928
    assert sum(count for cell, count in counts.items() if cell.startswith('ambiguous-index/')) == 4
