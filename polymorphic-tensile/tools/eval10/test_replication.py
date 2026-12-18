"""Usage: PYTHONPATH=tools python3 -B -m pytest -q tools/eval10/test_replication.py"""

from collections import Counter

import pytest

from eval10 import gate, library, panel, release
from graph_origami.evidence import parse, sha
from perfwave9.panel import IDENTITY
from perfwave9.panel_d import token


def test_l2_registration_is_bound_to_the_kernel_directory_and_disjoint_through_l():
    raw = (panel.OUT / 'l2-plan.json').read_bytes()
    frame = parse(raw)
    kernels = panel.L2_KERNELS.read_bytes()
    with pytest.raises(ValueError, match='kernel directory drift'):
        panel.attach_kernels(frame, kernels + b' ')
    panel.attach_kernels(frame, kernels)
    assert panel.plan_digest(frame) == sha(raw) == panel.L2_PLAN
    assert panel.plan('L2') == frame
    assert frame['history']['sha256']['graph/eval10/l-plan.json'] == panel.L_PLAN
    previous = [row for group in ('E', 'F', 'G', 'L') for row in panel.plan(group)['rows']]
    rows = frame['rows']
    for field in (*IDENTITY, 'id'):
        identifiers = {token(row, field) for row in rows}
        assert len(identifiers) == 2000 and identifiers.isdisjoint(token(row, field) for row in previous)
    assert Counter(map(panel.category, rows)) == {'GA2/g1': 13, 'GA3/g1': 1561, 'GA3/g>1': 426}
    assert len(panel.replicas(rows, 'L2')) == 202
    assert frame['regularity']['seed'] == frame['primary']['seed'] == 10036
    assert all(row['parts'] == (2 if row['natural'] == 1 else 1) and row['cell']['batch'] == 1 for row in rows)
    packets = (panel.OUT / 'l2-packets.tsv').read_text()
    assert len(packets.splitlines()) == 4013
    assert len(panel.bind(frame, packets, resolve=panel.strict)) == len(rows)
    assert not release.stock_refusals(frame)
    assert Counter(release.fallback_reasons(frame, packets).values()) == {'outside_profile': 2}


def test_l2_manifest_matches_all_strided_jobs_and_replica_cells():
    frame = panel.plan('L2')
    registered = gate.read(gate.files('L2')[0])
    assert gate.digest(gate.files('L2')[0]) == gate.PANELS['L2'][0]
    assert registered == panel.jobs(frame, (panel.OUT / 'l2-packets.tsv').read_text())
    assert registered['build']['probe_inputs'] and registered['registration'] == panel.L2_PIN
    assert registered['replicate'] == panel.replicas(frame['rows'][::-1], 'L2')
    assert Counter(panel.category(row) for row in frame['rows'] if row['id'] in registered['replicate']) == {
        'GA2/g1': 2, 'GA3/g1': 157, 'GA3/g>1': 43}


def test_l2_screen_delta_partitions_the_same_keys_with_only_exposure_changes():
    original = parse(library.SCREEN.read_bytes())
    raw = (panel.OUT / 'l2-screen.json').read_bytes()
    frame = parse((panel.OUT / 'l2-plan.json').read_bytes())
    screen = parse(raw)
    assert frame['screen_sha256'] == sha(raw) and frame['census_sha256'] == screen['census_sha256'] == library.CENSUS
    delta = screen['delta_from_l']
    assert not delta['source_files'] and not delta['source_keys'] and sum(delta['reasons'].values()) == 0
    assert delta['reasons']['eligible'] == -182570 and screen['reasons']['eligible'] == 211882
    assert (screen['selected_files'], screen['selected_cells'], screen['eligible_cells']) == (24, 240, 245)
    counts = Counter((row['logic_file'], row['stratum']) for row in frame['rows'])
    for name, info in screen['files'].items():
        old = original['files'][name]
        assert info['selected_l'] == old['selected']
        for cell, reasons in info['by_stratum'].items():
            before = old['by_stratum'][cell]
            assert sum(reasons.values()) == sum(before.values())
            assert reasons.get('eligible', 0) - before.get('eligible', 0) == info['eligible_delta'][cell] <= 0
            assert counts[name, cell] == info['selected'][cell] <= reasons.get('eligible', 0)


def test_priority_tracks_both_axes_and_refuses_same_problem():
    rows = parse((panel.OUT / 'l2-plan.json').read_bytes())['rows']
    rare, common = [next(row for row in rows if panel.category(row) == cell) for cell in ('GA2/g1', 'GA3/g1')]
    another = next(row for row in rows if row['ga'] == 3 and row['natural'] == 1 and row != common)
    duplicate = dict(rows[-1], problem=rare['problem'], ga=3, natural=1)
    options = {('file', 'rare'): [rare, duplicate], ('file', 'seen'): [common], ('file', 'new'): [another]}
    prior = [dict(common, logic_file='file', stratum='seen')]
    assert library.next_incumbents(options, prior) == [rare, another, common]
    assert library.next_incumbents(options, prior, limit=2) == [rare, another]
