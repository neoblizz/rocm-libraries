"""Usage: PYTHONPATH=tools python3 -B -m pytest -q tools/eval11/test_release.py"""

import pytest

from eval11 import audit, registry, release, timed


def sample():
    roles = {release.ADD: 'additions', release.COVER: 'all'}
    rows = [dict(id=case, uid='uid' + case, body='body' + case, cell=dict(dtype='fp8'), natural=split)
            for case, split in [('a', 1), ('b', 2)]]
    frame = dict(forecasts=roles, rows=rows)
    documents = {}
    for owner, scope in roles.items():
        methods = list(release.BASELINE) if owner == release.COVER else ['PA']
        vector = [2., 2., 3., 4., 0.] if owner == release.COVER else [5.]
        records = {row['id']: dict(uid=row['uid'], body=row['body'], delta_pct=dict(gsu_strict=dict(edit=vector)))
                   for row in rows if scope == 'all' or row['natural'] == 1}
        if owner == release.COVER:
            for row in records.values():
                row['cycles'] = {'S': [100, 100, 100, 100], 'T': [102, 102, 103, 104]}
        documents[owner] = dict(plan_sha256='plan', packets_sha256='stream', methods=methods, rows=records)
    return frame, documents


def test_two_peer_projection_preserves_scopes_and_nulls():
    frame, documents = sample()
    result = release.project(frame, 'plan', 'stream', documents)
    assert result['a']['PA'] == 5 and 'PA' not in result['b']
    assert result['a']['Fp'] == result['a']['F0'] == 2 and result['b']['zero'] == 0
    del documents[release.ADD]
    with pytest.raises(ValueError, match='incomplete'):
        release.project(frame, 'plan', 'stream', documents)


def test_l4_needs_the_registered_pressure_arm_even_if_other_methods_exist():
    frame, documents = sample()
    frame.update(cohort='L4', forecasts={release.COVER: 'all'}, primary={'GA3': ['Fp8', 'F0']})
    documents.pop(release.ADD)
    document = documents[release.COVER]
    document['methods'][2] = 'Fp-reuse'
    with pytest.raises(ValueError, match='method'):
        release.project(frame, 'plan', 'stream', documents)
    frame['primary']['GA3'][0] = 'Fp-reuse'
    projection = release.project(frame, 'plan', 'stream', documents)
    assert projection['a']['Fp-reuse'] == 3 and 'Fp8' not in projection['a']


@pytest.mark.parametrize('change', ['wrong_body', 'extra', 'different_pressure', 'same_delta', 'nonzero_null', 'nan', 'minus100'])
def test_reject_missing_or_untrusted_prices(change):
    frame, documents = sample()
    record = documents[release.COVER]['rows']['a']
    vector = record['delta_pct']['gsu_strict']['edit']
    if change == 'wrong_body':
        record['body'] = 'other'
    elif change == 'extra':
        documents[release.ADD]['rows']['b'] = record
    elif change == 'different_pressure':
        vector[1] += 1e-12
    elif change == 'same_delta':
        for arm in 'ST':
            record['cycles'][arm][0] *= 2
    elif change == 'nonzero_null':
        vector[-1] = 1e-12
    else:
        vector[2] = float('nan') if change == 'nan' else -100
    with pytest.raises(ValueError):
        release.project(frame, 'plan', 'stream', documents)


def test_any_open_registration_blocks_all_reveals(monkeypatch, tmp_path):
    monkeypatch.setattr(registry, 'OUT', tmp_path)
    monkeypatch.setattr(audit, 'path', registry.path)
    monkeypatch.setattr(audit, 'verified', lambda file, revision: file.read_bytes())
    monkeypatch.setattr(audit, 'published_plans', lambda: {registry.path('L3', 'plan.json')})
    with pytest.raises(ValueError, match='plan set'):
        audit.witness_all()
    registry.path('L3', 'plan.json').write_bytes(release.canonical(dict(cohort='L3')))
    with pytest.raises(ValueError, match='open peer on L3'):
        audit.witness_all()


def test_receipt_must_postdate_the_last_verified_peer():
    def at(second):
        stamp = f'2026-12-17T21:35:{second:02d}-08:00'
        return dict(branch=release.OWN, committed=stamp, pushed=stamp, verified_at=stamp)

    receipt = dict(peers={'first': at(5), 'second': at(15)})
    timed.order(receipt, at(16))
    with pytest.raises(ValueError, match='follow'):
        timed.order(receipt, at(14))


def test_json_identity_is_not_last_write_wins():
    with pytest.raises(ValueError, match='duplicate'):
        release.parse(b'{"a":0, "a":1}')
