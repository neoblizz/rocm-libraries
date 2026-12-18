"""Usage: PYTHONPATH=tools python3 -B -m pytest -q tools/eval10/test_replication.py"""

from collections import Counter
from datetime import timedelta

import numpy as np
import pytest

from eval10 import gate, library, panel, release, score, timed
from graph_origami.evidence import parse, sha
from perfwave9.panel import IDENTITY
from perfwave9.panel_d import token
from perfwave9.trace import decode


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


def test_l2_workspace_uses_each_serialized_arm_not_unpadded_output_size():
    jobs = gate.read(timed.path('L2', 'jobs.json'))['jobs']
    packets = timed.path('L2', 'packets.tsv').read_text().splitlines()
    main = {(case, arm): int(space) for case, arm, _, _, post, space, *_ in map(str.split, packets) if post == '0'}
    assert len(main) == 4000
    padded = Counter()
    sizes = []
    for row in panel.plan('L2')['rows']:
        case, arms, pairs = decode(jobs[row['id']]['command'])
        assert case == row['id'] and pairs == ['ST']
        before, after = [int(arms[arm][1]) for arm in 'ST']
        assert (before, after) == (main[case, 'S'], main[case, 'T'])
        if row['natural'] == 1:
            assert before == 0 < after
            sizes.append(after)
            if after > 8 * row['cell']['M'] * row['cell']['N']:
                padded[row['ga']] += 1
        else:
            assert before > 0 == after
    assert (len(sizes), len(set(sizes))) == (1574, 833)
    assert padded == {2: 6, 3: 958}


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


def test_l2_has_its_own_origin_cutoff_and_uses_only_the_l2_forecast():
    assert timed.forecasts('L2').keys() == {'L2'}
    deadline = timed.L_FORECAST + timedelta(minutes=5)
    assert timed.DEADLINES['L2'] == deadline
    timed.forecast_cutoff('L2', dict(pushed=deadline.isoformat()))
    with pytest.raises(ValueError, match='late L2 forecast'):
        timed.forecast_cutoff('L2', dict(pushed=(deadline + timedelta(seconds=1)).isoformat()))
    assert panel.L2_KERNELS in timed.inputs('L2')
    assert score.PRIMARY['L2'] == ('Fp', 10036) and score.METHODS['L2'] == score.METHODS['L']
    assert score.library_refills([], group='L2')['composition_secondary']['seed'] == 10036


def test_s24_resampling_reranks_ties_in_each_draw():
    triples = np.array([[4, 8, 9], [1, 1, 3], [6, 1, 6], [8, 2, 9], [4, 9, 3]])
    draws = triples[[[0, 0, 1, 2, 3], [1, 1, 2, 3, 4], [0, 0, 0, 2, 4]]]
    for sample, result in zip(draws, score.correlations(draws)):
        expected = [score.spearman(sample[:, 0], sample[:, field]) for field in (1, 2)]
        assert result == pytest.approx(expected)


def test_regularity_uses_both_modes_raw_added_time_and_only_first_pass_additions():
    rows = [dict(ga=2 if index % 2 else 3, natural=1, parts=2, workspace_bytes=[0, 1024 * index],
                 first=dict(median_us=[100 - index, 100 + index]), repeat=dict(median_us=[2, 1]))
            for index in range(1, 41)]
    result = score.regularity([*rows, dict(natural=2, parts=1)])
    assert result['n'] == 40 and result['seed'] == 10036 and result['draws'] == 10000
    assert result['confirmed'] and result['added_workspace_bytes']['interval95'] == [1, 1]
    assert result['base_us']['interval95'] == [-1, -1]
    constant = score.regularity([dict(row, workspace_bytes=[0, 256]) for row in rows])
    assert constant['confirmed'] is None and not constant['added_workspace_bytes']['defined_draws']
    with pytest.raises(ValueError, match='not an L2 addition'):
        score.regularity([dict(rows[0], parts=4), *rows])
