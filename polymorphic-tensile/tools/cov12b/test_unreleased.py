"""Usage: tools/cover11/cpu.sh python3 -B -m pytest -q tools/cov12b/test_unreleased.py"""

from collections import Counter
from copy import deepcopy

import pytest

from cov12b import checks, fnuz, unreleased
from graph_origami.evidence import parse


def test_cross_extent_bridge_without_shared_uid():
    original = [['2', 'p', 'aa', 'bb'], ['3', 'q', 'cc', 'dd']]
    renamed = [['1', 'r', 'dd', 'ee']]
    assert not checks.bridges(original, renamed)['bridges']
    result = checks.bridges(original, renamed + [['4', 'p', 'ff', 'ee']])
    assert result['bridges'] == {'1': ['2', '3']} and result['shared_tokens'] == 2


def test_complete_negative_supplies():
    report = parse(unreleased.OUT.read_bytes())
    files = report['files']
    assert report['counts']['keys'] == 311 and report['counts']['files'] == 47
    assert not report['registration'] and report['counts']['pairs'] == 0
    assert not report['closure']['joint_catalog']['bridges']
    assert report['closure']['reservations']['e4'] == 5021 and report['closure']['reservations']['e8'] == 1000
    assert report['preflight']['d27']['flags'] == {'11111': 12}
    combined = Counter()
    for item in files.values():
        assert len(item['decisions']) == item['header']['keys']
        for audit in item['decisions']:
            if audit['reason'] == 'four_block_mixed_MAC':
                assert audit['per_unroll']['origami_dim3'] == 4 * audit['per_unroll']['serialized']
            if audit['reason'] == 'bias_type':
                assert audit['dest'] not in audit['allowed_bias'] and audit['physical'] not in ('L', 'F')
        combined.update(item['reasons'])
    assert report['counts']['reasons'] == combined
    assert combined['four_block_mixed_MAC'] == 128


def test_fail_closed_on_selector_and_packet_changes():
    report = parse(unreleased.OUT.read_bytes())
    frame = report['diagnostic']
    assert unreleased.packet_check(frame) == report['preflight']
    for original in frame['rows']:
        kernel = frame['kernels'][original['uid']]
        fnuz.identity(original, kernel)
        for bad in (dict(original, parts=1), dict(original, index=original['index'] + 1),
                    dict(original, scale_cd=True), dict(original, code='0' * 64)):
            with pytest.raises(ValueError):
                fnuz.identity(bad, kernel)
        different = deepcopy(kernel)
        different['recipe']['size']['workGroupMappingXCCGroup'] = 1
        with pytest.raises(ValueError):
            fnuz.identity(original, different)
        if fnuz.kind(kernel) in (fnuz.BARE, fnuz.ZERO_GROUP):
            with pytest.raises(ValueError, match='B1 GA2-other'):
                fnuz.bind(dict(frame, rows=[original]), '')
