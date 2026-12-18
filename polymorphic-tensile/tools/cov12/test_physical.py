"""Usage: tools/cover11/cpu.sh python3 -B -m pytest -q tools/cov12/test_physical.py."""

from collections import Counter

from cov12 import census, physical
from eval10 import library, strata
from graph_origami.evidence import parse, sha
from perfwave9.panel import uid_number


def test_scarce_component_has_precedence():
    common = dict(id='a', problem='same')
    scarce = dict(id='b', problem='same')
    other = dict(id='c', problem='other')
    assert physical.choose({'many': [('1', common), ('3', other)], 'one': [('2', scarce)]}) == [scarce, other]


def test_physical_shards():
    source = parse(physical.OUT.read_bytes())
    selected = []
    for owner, shard in source['batches'].items():
        raw = physical.OUT.with_name(shard['file']).read_bytes()
        assert sha(raw) == shard['sha256']
        rows = parse(raw)
        assert shard['pairs'] == len(rows) and Counter(row['noise_cell'] for row in rows) == shard['cells']
        for row in rows:
            assert row['wire'] == 'x1' and row['stratum'] == 'X1-F'
            assert census.partition(row['logic_file'])['owner'] == owner
            assert source['files'][row['logic_file']]['d27']['flags']['11111'] > 0
            height, width, depth, batch = [row['cell'][key] for key in ('M', 'N', 'K', 'batch')]
            assert batch == 1 and 4 * ((height + width) * depth + height * width) > library.LIMITS['allocation']
            assert max(height, width) * depth <= strata.ELEMENTS
            parts = max(row['natural'], row['parts'])
            assert parts in ((2,) if row['ga'] == 2 else (2, 4, 8))
            assert height * width * 4 * parts <= strata.SPACE
            assert row['tiles'] * row['cell']['MT0'] * row['cell']['MT1'] * 4 * parts <= strata.PREFERENCE
        selected.extend(rows)
    assert source['counts']['accepted'] == len(selected) == len(source['packet_hashes'])
    assert {row['id'] for row in selected} == source['packet_hashes'].keys()
    assert len({uid_number(row['uid']) for row in selected}) == len(selected)
    for field in ('symbol', 'code', 'body', 'problem'):
        assert len({row[field] for row in selected}) == len(selected)
    assert not any(source['closure']['joint']['hits'].values())
