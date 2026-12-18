"""Usage: tools/cover11/cpu.sh python3 -B -m pytest -q tools/cov12b/test_cov12b_handoff.py"""

from collections import Counter

import pytest

from cov12b import aux_control, census, handoff
from graph_origami.evidence import parse, sha


def test_phase13_reconciliation():
    report = parse(handoff.OUT.read_bytes())
    files = report['files']
    assert not report['registration'] and files.keys() == aux_control.screen()['files'].keys()
    assert set(census.OUTPUTS) == report['families'].keys() == handoff.CHANGES.keys()
    assert handoff.account(files) == (report['families'], report['counts'])
    assert report['counts'] == dict(files=98, keys=549, B8=3, net_B8=95, B9e=1, remaining=94)
    assert report['withdrawal'] == dict(P17=3, P19=1, P20_outside_outputs=1, covered_by_these=0)
    offered, receipts = handoff.offers()
    assert receipts == report['inputs']['offers']
    assert {path: item['case'] for path, item in files.items() if item['offer']} == {
        path: row['id'] for path, (row, stage) in offered.items()}
    for path, item in files.items():
        assert item['digit'] == sha(path.encode())[0] and bool(item['offer']) != bool(item['blocker'])
        assert item['disposition'] == ('offered_withdrawn_unrun' if item['offer'] else 'not_offered')
        assert all(set(key['registered_hits']) <= set(key['hits']) for key in item['keys'])
        if not item['offer']:
            assert handoff.classify(item['family'], item['release'], item['keys']) == item['blocker']
    assert Counter(item['blocker'] for item in files.values() if not item['offer']) == dict(
        amax_requires_GSU1=33, already_closed_at_B4=25, singleton_matches_B6=8, shared_B6_B8_problems=6,
        shared_B9_problems=7, one_wave_only_one_deep_key=3, SideFloatE_logical_cap=4, SideFloatB_logical_cap=4,
        one_Float_D_problem=4)


def test_new_clean_key_or_missing_offer_must_be_investigated():
    files = parse(handoff.OUT.read_bytes())['files']
    entry = next(item for item in files.values() if item['blocker'] == 'shared_B9_problems')
    key = next(key for key in entry['keys'] if not key['b4_hits'])
    key['hits'] = []
    with pytest.raises(ValueError, match='unexplained fresh output'):
        handoff.classify(entry['family'], entry['release'], entry['keys'])
    without_nn = {path: item for path, item in files.items() if item['offer'] != 'B9e'}
    with pytest.raises(ValueError, match='different S42 cut'):
        handoff.account(without_nn)
