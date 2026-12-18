"""Usage: tools/cover11/cpu.sh python3 -B -m pytest -q tools/cov12b/test_directory.py"""

import pytest

from cov12b import directory


def test_complete_side_groups():
    files = directory.population()
    groups = directory.x3_groups(files)
    assert set(groups) == {'SideFloatB', 'SideFloatD', 'SideFloatE'}
    assert all(set(group) == {'NN', 'TN', 'NT', 'TT'} for group in groups.values())
    files.pop(groups['SideFloatD']['TN']['path'])
    with pytest.raises(ValueError, match='incomplete X3'):
        directory.x3_groups(files)


def test_rebind_filtered_releases():
    tables, aliases = directory.catalog()
    assert len(aliases) == 651
    assert sum(len(table.choices) for table in tables.values()) == 860
    assert sum(table.entry['tranche'].startswith('unreleased_') for table in tables.values()) == 47
    assert all(len(identity) == 4 and identity[0].isdecimal() and
               all(len(bytes.fromhex(value)) == 32 for value in identity[1:]) for identity in aliases)
