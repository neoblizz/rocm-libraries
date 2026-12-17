"""Usage: PYTHONPATH=tools python3 -B -m pytest -q tools/splitx/test_aliases.py (no images required)."""

import pytest

from splitx.aliases import ALIASES, LOCAL, PRIMARY, clusters, collision
from splitx.forecast import text
from splitx.protocol import plan, read
from splitx.sensitivity import sensitivity


def test_aliases_cover_registration_including_refusals():
    frame = plan()
    data = read(ALIASES)
    for arch, counts in [(LOCAL, (41, 34, 28)), (PRIMARY, (32, 26, 25))]:
        groups = data['panels'][arch]['groups']
        aliases = [alias for group in groups.values() for alias in group['aliases']]
        assert len(aliases) == len({item['index'] for item in aliases}) == len({item['uid'] for item in aliases})
        assert (len(aliases), len({item['symbol'] for item in aliases}), len(groups)) == counts
        rows = [row for row in frame['rows'] if row['arch'] == arch]
        assert sorted(case for group in groups.values() for case in group['cases']) == sorted(row['id'] for row in rows)
        for row in rows:
            group = groups[text(frame, row)]
            assert row['macro'] == group['macro'] and row['id'] in group['cases']
            assert {key: row[key] for key in ('uid', 'symbol', 'index')} in group['aliases']
    assert data['panels'][PRIMARY]['collisions'] == []
    old, = data['panels'][LOCAL]['collisions']
    assert old['index'] == 4034
    for key, indices in [('body', [4119, 4119]), ('macro', [4027, 4116, 4119, 4119])]:
        affected = set(data['proxy']['affected'][key])
        assert sorted(row['index'] for row in frame['rows'] if row['id'] in affected) == indices


def test_index_only_exposure_reaches_distinct_uid_and_symbol():
    first = dict(index=9, uid='0uA', symbol='main', body='text', macro='tile')
    alias = first | dict(index=10, uid='0uB', symbol='other')
    row = first | dict(id='held', problem='problem', cell=dict(M=1, N=2, batch=1, K=3))
    shapes = {(1, 2, 1, 3): 9}
    identities = {9: first, 10: alias}
    groups = clusters([row], shapes, identities)
    assert len(groups['text']['aliases']) == 2
    keys = {name: set() for name in (*first, 'problem')}
    assert collision(PRIMARY, [row], identities, keys)['collisions'] == []
    keys['index'].add('gfx942|10')
    with pytest.raises(ValueError, match='historical hit'):
        collision(PRIMARY, [row], identities, keys)
    with pytest.raises(ValueError, match='inconsistent alias'):
        clusters([row], shapes, {9: first, 10: alias | dict(macro='other')})
    for invalid in ([row, row], [row | dict(uid=None)], [row | dict(body='other')], [row | dict(index=10)]):
        with pytest.raises(ValueError, match='unbound'):
            clusters(invalid, shapes, identities)


def test_sensitivity_refuses_missing_repeated_unmeasured_or_primary_ids():
    rows = [dict(id=case, arch=LOCAL, refusal=None) for case in ('first', 'second')]
    rows.append(dict(id='gate', arch=LOCAL, refusal='failed'))
    for invalid in ([], ['missing'], ['first', 'first'], ['gate'], ['first', 'second']):
        with pytest.raises(ValueError, match='omission'):
            sensitivity(rows, invalid, None)
    with pytest.raises(ValueError, match='omission'):
        sensitivity(rows + [rows[0]], ['first'], None)
    rows[1]['arch'] = PRIMARY
    with pytest.raises(ValueError, match='omission'):
        sensitivity(rows, ['first'], None)
