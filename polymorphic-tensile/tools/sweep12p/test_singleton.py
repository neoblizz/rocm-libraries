"""Usage: tools/cover11/cpu.sh python3 -B -m pytest -q tools/sweep12p/test_singleton.py."""

from unittest.mock import patch

import pytest

from eval10 import score as original
from eval12 import audit, coverage, pool, score
from graph_origami.evidence import parse, sha
from perfwave9.panel import compact


def fixture():
    source = parse(pool.path('P15', 'plan.json').read_bytes())
    row = source['rows'][0]
    return dict(source, cohort='P16', contract={'singleton': True}, rows=[row], replicate=[row['id']],
                primary=dict(source['primary'], seed=12116))


def test_lanes():
    frame = fixture()
    with patch.object(pool.gate, 'read', return_value=frame):
        assert pool.lanes('P16') == pool.timed_lanes('P16') == [0]
        assert pool.lanes('P15') == pool.timed_lanes('P15') == list(range(8))
        frame['replicate'] = []
        with pytest.raises(ValueError):
            pool.timed_lanes('P16')


def test_no_independent_sign_floor():
    frame = fixture()
    case, = frame['replicate']
    sample = parse(pool.path('P15', 'trace.json').read_bytes())['rows'][case]
    trace = {'rows': {case: sample}, 'replicates': {case: sample}}
    label, = original.measurements(frame, trace, [case], {case: 'ST'})
    assert label['between_pp'] is None and not label['resolved']
    row, = frame['rows']
    label.update(symbol=row['symbol'], problem=row['problem'], logic_file=row['logic_file'],
                 predicted_pct={'P1': -1.0, 'F0': -1.0, 'zero': 0.0})
    data = score.evaluate(frame, [label])
    primary = data['primary']
    assert primary['interval95'] is primary['passed'] is None
    assert data['overall']['rank'] is data['overall']['resolved'] is None
    with pytest.raises(ValueError):
        original.measurements(dict(frame, cohort='P15'), trace, [case], {case: 'ST'})


@pytest.mark.parametrize('panel', ['P16', 'P19', 'P20'])
def test_singleton_receipt_chain(tmp_path, monkeypatch, panel):
    frame = fixture()
    frame['cohort'] = panel
    frame['primary']['seed'] = 12100 + int(panel[1:])
    case, = frame['replicate']
    evidence = parse(pool.path('P15', 'trace.json').read_bytes())
    raw_jobs = pool.path('P15', 'jobs.json').read_bytes()
    sample = dict(evidence['rows'][case], gpu=0)
    evidence.update(rows={case: sample}, replicates={case: sample})
    evidence['start'].update(gpus=[0], initial=[0])
    evidence['end']['codes'] = [0]
    receipt = {'rows': {case: {'P1': 7 if panel == 'P19' else 5, 'F0': 5, 'zero': 0}}}
    revision = 'fixture'
    gate = dict(commitment={'revision': revision}, all_registered={
        panel: dict(release={'revision': revision}, sha256=sha(compact(receipt)))})
    target = tmp_path / 'graph'
    target.mkdir()
    for module in (audit, score, coverage):
        monkeypatch.setattr(module, 'path', lambda panel, name: target / name)
        monkeypatch.setattr(module, 'verified', lambda file, revision: file.read_bytes())
    for module in (audit, coverage):
        monkeypatch.setattr(module, 'ROOT', tmp_path)
    (target / 'plan.json').write_bytes(compact(frame))
    (target / 'release.json').write_bytes(compact(receipt))
    (target / 'jobs.json').write_bytes(raw_jobs)
    monkeypatch.setattr(audit, 'collect', lambda *args: evidence)
    monkeypatch.setattr(audit, 'permission', lambda *args: gate)
    monkeypatch.setattr(audit, 'validate', lambda *args: receipt)
    monkeypatch.setattr(score, 'git', lambda *args: None)
    monkeypatch.setattr(pool, 'timed_lanes', lambda panel: [0])
    audit.disclose(panel, tmp_path, False)
    assert not (target / 'labels.jsonl').exists()
    audit.disclose(panel, tmp_path, True)
    plan, labels, source, _, meta = score.load(panel)
    assert labels[0]['resolved'] is None and labels[0]['between_pp'] is None
    assert all('floor' in labels[0][name] for name in ('first', 'repeat'))
    report = compact(dict(score.evaluate(plan, labels), source=source, **meta))
    (target / 'score.json').write_bytes(report)
    event = dict(arch='gfx942', bodies=1, sha256=sha(report), **source)
    edit = target / 'edit.json'
    monkeypatch.setattr(coverage.release, 'edit_file', lambda panel: edit)
    edit.write_bytes(compact(dict(measured_delta=dict(bodies=1, sha256=source['labels_sha256'], report_sha256=sha(report)))))
    admitted = list(map(parse, coverage.measured(panel, event)[1].splitlines()))
    assert coverage.resolution_count(panel, admitted) is None
    assert parse(report)['primary']['passed'] is None and parse(report)['draws'] == 0
    if panel == 'P19':
        assert parse(report)['primary']['difference'] != parse(report)['secondary']['difference']
    assert coverage.resolution_count('P15', [{'resolved': False}, {'resolved': True}]) == 1
    with pytest.raises(ValueError):
        coverage.resolution_count(panel, [dict(admitted[0], resolved=False)])
    evidence['end']['codes'] = [1]
    (target / 'trace.json').write_bytes(compact(evidence))
    with pytest.raises(ValueError):
        coverage.measured(panel, event)
