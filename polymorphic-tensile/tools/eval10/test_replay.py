"""Usage: PYTHONPATH=tools python3 -B -m pytest -q tools/eval10/test_replay.py"""

import pytest

from eval10 import gate, panel, refill, score, timed
from graph_origami.evidence import ROOT, encode, parse, sha


def test_s12_replays_from_sealed_prices_without_changing_full_panel_contrasts():
    supplement = refill.record()
    assert encode(supplement) == refill.OUTPUT.read_bytes()
    for group, counts in [('E', {'GA3/g1': 103}), ('F', {'batch/g1': 11, 'large/g1': 73})]:
        result = supplement['measured_delta'][group]
        original = gate.read(timed.path(group, 'score.json'))
        assert result['unchanged_full_panel'] == original['key_secondary']
        assert len(set(result['changed_in_plan_order'])) == result['restricted']['changed'] == sum(counts.values())
        assert result['by_cell'].keys() == original['cells'].keys()
        for cell, item in result['by_cell'].items():
            assert item['population'] == original['cells'][cell]['n']
            assert item['changed'] == counts.get(cell, 0) == item['refill']['n']
            if not item['changed']:
                assert item['refill']['upper_below_zero'] is None and item['refill']['draws'] == 0
                assert item['status'] == ('M not exercised (0 by construction)' if item['population'] else 'no observations')


def test_s12_rejects_price_change_without_a_cohort_change():
    frame = panel.plan('E')
    release = gate.read(timed.path('E', 'release.json'))
    removal = next(row for row in frame['rows'] if row['natural'] > 1)
    release['rows'][removal['id']][release['methods'].index(score.REFILL['E'])] += 1
    with pytest.raises(ValueError, match='mover not explained by cohorts'):
        refill.support('E', frame, release)


def test_graph_edits_reference_existing_ids_and_published_evidence():
    graph = gate.read(ROOT / 'graph/graph-v2.json')
    for suffix in ('e', 'f', 'g', 'l', 's12'):
        edit = gate.read(ROOT / f'graph/edits/codex-eval10-{suffix}.json')
        assert not edit['structural_changes']
        for field in ('nodes', 'edges'):
            assert set(edit[field]) <= {item['id'] for item in graph[field]}
        if suffix == 's12':
            continue
        predicted, measured = edit['predicted_delta'], edit['measured_delta']
        assert predicted['sha256'] == sha((ROOT / predicted['file']).read_bytes())
        assert measured['sha256'] == sha((ROOT / measured['files'][0]).read_bytes())
        assert measured['report_sha256'] == sha(timed.path(suffix.upper(), 'score.json').read_bytes())


def test_measured_denominators_have_one_label_per_body_and_no_replica_pooling():
    seen = {field: set() for field in ('case', 'body', 'uid', 'problem')}
    files = set()
    for group, pin in timed.ARCHIVED.items():
        frame = panel.plan(group)
        labels = [parse(line) for line in timed.path(group, 'labels.jsonl').read_bytes().splitlines()]
        result = gate.read(timed.path(group, 'score.json'))
        assert result['source']['commit'] == pin
        assert [row['case'] for row in labels] == [row['id'] for row in frame['rows']]
        assert sorted(row['case'] for row in labels if row['repeat']) == panel.replicas(frame['rows'], group)
        assert result['inference']['n'] == (500 if group == 'G' else len(labels))
        for field, previous in seen.items():
            values = {row[field] for row in labels}
            assert len(values) == len(labels) and previous.isdisjoint(values)
            previous.update(values)
        for row in frame['rows']:
            files.add((row['release'] == 'EqBias', frame['kernels'][row['uid']]['filename']))
    assert len(seen['uid']) == 2394 and len(files) == 26
