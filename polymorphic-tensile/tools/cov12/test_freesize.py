"""Usage: tools/cover11/cpu.sh python3 -B -m pytest -q tools/cov12/test_freesize.py."""

import pytest

from cov12 import dense, freesize, padding
from graph_origami.evidence import parse, sha


def test_no_ranked_witness_is_not_a_refusal():
    rank = parse(freesize.RANKED.read_bytes())
    next(iter(rank['files'].values()))['ranked'][0] = None
    with pytest.raises(ValueError, match='top-up'):
        freesize.decision(rank)


def test_queries_and_obstruction():
    result = parse(freesize.OUT.read_bytes())
    rank = parse(freesize.RANKED.read_bytes())
    audit = parse(padding.OUT.read_bytes())
    assert audit['supply'] == sha(freesize.OUT.read_bytes())
    assert result['inputs']['ranking'] == sha(freesize.RANKED.read_bytes())
    assert result['counts']['queries'] == result['counts']['ranked'] == 624
    assert not result['rows'] and not result['registration']
    sources = dense.inputs()[0]
    assert sources.keys() == rank['files'].keys() == audit['files'].keys() == result['files'].keys()
    for path, item in result['files'].items():
        assert item['problems'] == sources[path]['problems'] and item['selected_uid'] is None
        row = rank['files'][path]
        for shape, witness, check in zip(item['problems'], row['ranked'], audit['files'][path], strict=True):
            key = f"{row['sibling']}/{witness['index']}"
            assert witness['uid'] == audit['records'][key]['uid']
            assert len(bytes.fromhex(witness['launch'])) == 32 and witness['calls'] > 0
            assert check['padded'] >= check['logical'] >= check['minimum'] == dense.minimum(shape)
    assert audit['counts']['in_frame'] == 474 and audit['counts']['distinct_in_frame'] == 319
