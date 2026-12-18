"""Usage: PYTHONPATH=tools python3 -B -m pytest -q tools/ga3_10/test_replicate.py. Frozen L2 inputs, no labels."""

from collections import Counter
import inspect

import pytest

from ga3_10 import additions, library, released, replicate, roster
from graph_origami.evidence import parse, sha, unique, verified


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


def test_l2_all_charges_and_refusals_bound_to_the_registered_packets():
    frame, held, bills = released.transfer('L2')
    jobs = parse(roster.blob('graph/eval10/l2-jobs.json', held['peer']))
    packets = roster.blob('graph/eval10/l2-packets.tsv', held['peer'])
    assert sha(packets) == held['packets_sha256']
    fields = (line.split() for line in packets.decode('ascii').splitlines())
    required = unique(((entry[0], entry[1]), int(entry[5])) for entry in fields if entry[4] == '0')
    assert len(required) == 4000
    moved, pressure, reasons = Counter(), Counter(), Counter()
    for row in frame['rows']:
        case = row['id']
        launch = released.costs(row, jobs['jobs'][case]['command'], bills[case])
        assert launch['launches'] == [1, 2 if row['ga'] == 2 else 1]
        assert launch['workspace_bytes'] == [required[case, arm] for arm in 'ST']
        price = held['rows'][case]
        delta = dict(zip(held['methods'], price['delta_pct']['gsu_strict']['edit'], strict=True))
        active = delta['F2+GA3'] != delta['F2']
        released.composition(price, bills[case], delta, active)
        if active:
            moved[library.category(row)] += 1
        if delta['F0'] != delta['Fp']:
            pressure[library.category(row)] += 1
        if price['native_fallback']:
            reasons[price['native_fallback']] += 1
    assert moved == released.L2_SUPPORT and pressure == {'GA2/g1': 2, 'GA3/g1': 664, 'GA3/g>1': 150}
    assert reasons == {'outside_profile': 2} and not held['refusals'] and not held['stock_refusals']
