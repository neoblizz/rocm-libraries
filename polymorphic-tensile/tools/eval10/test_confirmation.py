"""Usage: PYTHONPATH=tools python3 -B -m pytest -q tools/eval10/test_confirmation.py"""

from collections import Counter

from eval10 import confirmation, gate, panel, strata, timed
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
