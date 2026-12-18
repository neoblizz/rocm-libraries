"""Usage: PYTHONPATH=tools python3 -B -m pytest -q tools/eval10/test_confirmation.py"""

from collections import Counter

import pytest

from eval10 import confirmation, gate, panel, release, score, strata, timed
from graph_origami.evidence import parse


def test_interventions_need_incremental_cohorts_and_workspace():
    row = dict(ga=3, natural=1, tiles=512, parts=4,
               cell=dict(M=2048, N=2048, K=256, DU=32, MT0=64, MT1=128))
    size = dict(CUOccupancy=2)
    assert confirmation.intervention(row, size, 8)
    assert not confirmation.intervention(dict(row, tiles=76), size, 8)
    assert not confirmation.intervention(dict(row, tiles=1025), size, 8)
    row['cell']['K'] = 128
    assert confirmation.intervention(row, size, 4)
    assert not confirmation.intervention(row, size, 8)
    row['cell'].update(K=256, N=2049)
    assert not confirmation.intervention(row, size, 8)


def test_forced_cells_are_not_pooled_with_primary_additions_or_removals():
    additions = [dict(ga=3, natural=1, parts=parts) for parts in (2, 4, 8)]
    removals = [dict(ga=3, natural=parts, parts=1) for parts in (2, 4, 8)]
    assert tuple(map(confirmation.category, additions[1:])) == confirmation.FORCED
    assert tuple(map(confirmation.category, additions[:1] + removals)) == confirmation.PRIMARY


def test_registered_g_is_disjoint_and_forced_rows_activate_refills():
    frame = parse(confirmation.REGISTRATION.read_bytes())
    rows = frame['rows']
    previous = panel.plan('E')['rows'] + panel.plan('F')['rows']
    for cohort in ('plan', 'c-plan', 'd-plan'):
        previous.extend(parse(panel.PATH.with_name(cohort + '.json').read_bytes())['rows'])
    for field in (*strata.IDENTITY, 'id'):
        keys = {strata.token(row, field) for row in rows}
        assert len(keys) == 756 and keys.isdisjoint(strata.token(row, field) for row in previous)
    counts = Counter(confirmation.category(row) for row in rows)
    assert counts == {cell: 116 if cell == 'GA3/g8' else 128 for cell in confirmation.PRIMARY + confirmation.FORCED}
    assert sum(counts[cell] for cell in frame['primary']['cells']) == 500
    for row in rows:
        size = frame['kernels'][row['uid']]['recipe']['size']
        if row['stratum'] == 'primary':
            assert row['parts'] == (2 if row['natural'] == 1 else 1)
        else:
            assert row['natural'] == 1 and row['parts'] in (4, 8)
            assert confirmation.intervention(row, size, row['parts'])


def test_g_packet_binding_and_repeats():
    frame = panel.plan('G')
    packets = timed.path('G', 'packets.tsv').read_text()
    jobs = panel.jobs(frame, packets)
    assert panel.sha(panel.compact(jobs)) == gate.PANELS['G'][0]
    assert jobs == gate.read(timed.path('G', 'jobs.json'))
    repeats = jobs['replicate']
    assert len(repeats) == 77 and repeats == panel.replicas(frame['rows'][::-1], 'G')
    assert all(confirmation.category(row) == panel.category(row) for row in frame['rows'])
    assert sum(row['stratum'] == 'primary' and row['id'] in repeats for row in frame['rows']) == 51


def test_prior_staged_files_are_replayed_from_the_measurement_commits():
    for group, revision in timed.ARCHIVED.items():
        assert timed.staged(group, revision) == gate.read(timed.path(group, 'release.json'))['staged']


def test_primary_never_counts_forced_rows_or_excludes_unchanged_predictions():
    addition = dict(cell='GA3/g1', natural=1, parts=2, predicted_pct={'Fp': 0, 'F0': 2}, observed=0)
    forced = dict(addition, cell='GA3/forced8', parts=8, observed=2)
    removal = dict(addition, cell='GA3/g4', natural=4, parts=1)
    mixed = [addition, forced, forced, removal, forced]
    rows = score.confirmation_population(mixed)
    assert rows == [addition, removal]
    result = score.held_test(rows, 'G')
    assert result['contrast'] == 'Fp minus F0' and result['seed'] == 10032 and result['upper_below_zero']
    assert not score.held_test(mixed, 'G')['upper_below_zero']
    with pytest.raises(ValueError, match='confirmation cell'):
        score.confirmation_population([dict(forced, cell='GA3/g1')])


def test_movers_are_prediction_only_and_test_both_compositions():
    fixed = dict(natural=2, observed=5, predicted_pct={'Fp': 1, 'Fp+M': 1, 'F2': 2, 'F2+GA3': 2})
    moved = dict(natural=1, observed=4, predicted_pct={'Fp': 4, 'Fp+M': 6, 'F2': 2, 'F2+GA3': 4})
    result = score.restricted('G', [fixed, moved])
    assert result['changed'] == 1 and result['refill']['upper_below_zero']
    assert result['composition']['n'] == 1 and not result['composition']['upper_below_zero']
    unchanged = score.restricted('G', [fixed])
    assert unchanged['refill']['upper_below_zero'] is None and unchanged['composition']['draws'] == 0
    assert score.restricted('G', [fixed, dict(moved, observed=0)])['changed'] == 1
    with pytest.raises(ValueError, match='refill direction'):
        score.restricted('G', [dict(moved, natural=4)])
    moved['predicted_pct']['Fp+M'] = 4
    with pytest.raises(ValueError, match='composition support'):
        score.restricted('G', [moved])


def test_same_increment_required_even_for_a_self_consistent_percentage():
    row = dict(natural=1, parts=4, tiles=152)
    cycles = dict(S=[100] * 8, T=[100, 110, 120, 130, 140, 150, 2250, 2230])
    deltas = [value - 100 for value in cycles['T']] + [0]
    release.check_cycles(row, cycles, deltas, 1, 1, compose=True)
    cycles['T'][7] = 2250
    deltas[7] = 2150
    with pytest.raises(ValueError, match='same Fp and F2 refill'):
        release.check_cycles(row, cycles, deltas, 1, 1, compose=True)


def test_g_is_a_separate_freeze_and_measured_panels_are_not_launchable(tmp_path):
    assert timed.forecasts('G').keys() == {'G'}
    assert timed.forecasts('E') == timed.forecasts('F')
    assert timed.forecasts('E').keys() == {'E', 'F'}
    assert timed.ARCHIVED.keys() == {'E', 'F', 'G', 'L'} and timed.GATES.keys() == gate.PANELS.keys()
    assert gate.PANELS.keys() - timed.ARCHIVED.keys() == {'L2'}
    for group in timed.ARCHIVED:
        with pytest.raises(ValueError, match='already measured'):
            timed.stage(group, tmp_path / group)
        with pytest.raises(ValueError, match='already measured'):
            release.issue(group, '00000000000')
