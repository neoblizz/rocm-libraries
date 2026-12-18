"""Usage: tools/cover11/cpu.sh python3 -B -m pytest -q tools/cov12/test_summary.py."""

from collections import Counter

import pytest

from cov12 import census, d18, summary
from graph_origami.evidence import parse, sha


@pytest.fixture
def published():
    report = parse(summary.OUT.read_bytes())
    documents = {}
    for tag, entry in report['sources'].items():
        if tag != 'peer':
            raw = (census.OUT / entry['file']).read_bytes()
            assert sha(raw) == entry['sha256']
            documents[tag] = parse(raw)
    peer = {path: documents['residual']['files'][path] for path, item in report['files'].items()
            if item['builder'] == d18.PEER}
    return report, documents, peer


def test_one_final_disposition_per_t0_path(published):
    report, documents, peer = published
    assert not report['registration'] and report['measured_delta'] is None
    assert parse(summary.EDIT.read_bytes()) == summary.edit(report)
    files = summary.classify(documents, peer)
    assert files == report['files'] and len(files) == 716
    assert Counter(item['disposition'] for item in files.values()) == report['counts'] == {
        'supplied': 14, 'refused': 557, 'delegated': 145}
    assert Counter(files[path]['group'] for path in peer) == {'outputs': 98, 'unreleased': 47}
    assert Counter(item['group'] for item in files.values() if item['cases']) == {
        'x4e': 6, 'x4p': 1, 'eqf': 1, 'eqs': 6}
    assert Counter(item['owner'] for item in files.values() for case in item['cases']) == {
        'codex-sweep12p': 27, 'codex-sweep12s': 14}
    assert sum(item['group'] == 'indexed' for item in files.values()) == 18
    assert sum(item['group'] in ('grouped', 'freesize') for item in files.values()) == 195
    assert all(not item['cases'] for item in files.values() if item['builder'] == d18.PEER)


def test_cross_release_and_post_b1ab_are_distinct_checks(published):
    report, _, _ = published
    identity = report['identities']
    assert (identity['residual_pairs'], identity['continuity_pairs'], identity['exposed']) == (41, 4011, 7)
    assert identity['distinct_problems'] == identity['distinct_components'] == 4059
    post = identity['post_release']
    assert post['tips'] == summary.CUT and post['closed'].startswith('dbaa916b9191')
    assert post['C20']['components'] == 28 and not any(post['C20']['hits'].values())
    assert post['plans']['polymorphic-tensile/graph/codex-cov12b/b1ab-plan.json']['rows'] == 1
    assert post['plans']['polymorphic-tensile/graph/codex-sweep12s/s04-plan.json']['rows'] == 1200


@pytest.mark.parametrize('drift, error', [
    ('partition', 'source or partition'), ('duplicate', 'duplicate disposition'), ('missing', 'incomplete disposition'),
    ('nested', 'C4-W query drift'), ('cases', 'different released cases'), ('indexed', 'different C3 crosswalk')])
def test_reject_inconsistent_views(published, drift, error):
    _, documents, peer = published
    if drift == 'partition':
        next(iter(documents['streamk']['files'].values()))['digit'] = 'invalid'
    elif drift == 'duplicate':
        path = next(iter(documents['complex']['files']))
        peer[path] = documents['residual']['files'][path]
    elif drift == 'missing':
        peer.popitem()
    elif drift == 'nested':
        next(iter(documents['freesize-w']['files'].values()))['problems'].pop()
    elif drift == 'cases':
        next(iter(documents['eqs']['files'].values()))['fresh'].pop()
    else:
        documents['indexed']['previously_released'].pop()
    with pytest.raises(ValueError, match=error):
        summary.classify(documents, peer)
