"""Usage: PYTHONPATH=tools python3 -B -m pytest -q tools/ga3_10/test_replicate.py. No L2 prices or observations."""

from collections import Counter
import inspect

import pytest

from ga3_10 import additions, library, replicate, roster
from graph_origami.evidence import parse, sha, verified


def test_l2_binds_both_blobs_and_disjoint_replicas():
    frame = replicate.registration()
    rows = frame['rows']
    assert len(rows) == len({row['body'] for row in rows}) == len(frame['kernels']) == 2000
    assert sha(roster.blob(replicate.PLAN, replicate.REGISTRATION)) == replicate.PLAN_SHA
    assert frame['kernels_sha256'] == replicate.KERNELS_SHA
    selected = set(replicate.replicas(rows))
    assert len(selected) == 202 and set(replicate.replicas(reversed(rows))) == selected
    assert Counter(library.category(row) for row in rows if row['id'] in selected) == {
        'GA2/g1': 2, 'GA3/g1': 157, 'GA3/g>1': 43}
    assert sum(row['natural'] == 1 and row['parts'] == 2 for row in rows) == 1574
    previous = parse(roster.blob(library.PLAN, library.REGISTRATION))['rows']
    for field in ('uid', 'symbol', 'body', 'problem', 'id'):
        assert {row[field] for row in previous}.isdisjoint(row[field] for row in rows)


def test_l2_fails_closed_on_kernel_directory_drift(monkeypatch):
    original = roster.blob

    def corrupted(path, revision):
        return original(path, revision) + (b' ' if path == replicate.KERNELS else b'')

    monkeypatch.setattr(roster, 'blob', corrupted)
    with pytest.raises(ValueError, match='kernel directory'):
        replicate.registration()


def test_l2_same_pricing_calls_and_seed_registered_before_measurement():
    expected = verified(library.TOOLS / 'library.py', replicate.PRIOR).decode()
    current = inspect.getsource(replicate.freeze)
    start = '    base, raw = forecast.priced('
    end = '    secondary, composition = secondaries()'
    assert current[current.index(start):current.index(end)] == expected[expected.index(start):expected.index(end)]
    assert replicate.SEED == additions.SEED == 10036 and additions.DRAWS == 10000
    for original, fresh in zip([library.primary(), *library.secondaries()],
                               [replicate.primary(), *replicate.secondaries()], strict=True):
        assert fresh == dict(original, inference={'draws': 10000, 'seed': 10036},
                             population='all priced L2 rows in plan order')
