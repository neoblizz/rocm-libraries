"""Usage: PYTHONPATH=tools python3 -B -m pytest -q tools/ga3_10/test_library.py."""

from collections import Counter

import pytest

from ga3_10 import confirm, library, released, roster
from graph_origami.evidence import parse, sha


@pytest.mark.parametrize('rows,columns,vector,reason', [
    (512, 4, 1, 'different_helper'), (513, 4, 1, 'different_helper'), (514, 4, 2, 'different_helper'),
    (516, 4, 4, None), (4096, 8, 4, 'outside_profile')])
def test_l_post_support_uses_strided_geometry_and_keeps_native_fallback(rows, columns, vector, reason):
    row = dict(id='case', out='f16', ga=2, natural=1, cell=dict(M=rows, N=columns, batch=1))
    profile = {'f16': {'2': dict(symbol='wide', levels=[dict(elements=1024), dict(elements=4096)])}}
    helper = dict(width=256, groups=(rows * columns - 1) // (256 * vector) + 1, raw=[0] * 24 + [1, 2],
                  symbol='wide' if vector == 4 else 'other', sha='packet')
    split = dict(gsu=2, launches=[{}, helper])
    support = library.helper_support(row, split, profile)
    assert support['vector'] == vector and support['fallback'] == reason
    helper['groups'] += 1
    with pytest.raises(ValueError, match='PostGSU geometry'):
        library.helper_support(row, split, profile)


def test_l_replicas_and_primary_from_registration_only():
    raw = roster.blob(library.PLAN, library.REGISTRATION)
    assert sha(raw) == library.PLAN_SHA
    frame = parse(raw)
    jobs = parse(roster.blob('graph/eval10/l-jobs.json', library.BLIND))
    rows = frame['rows']
    assert library.replicas(rows) == jobs['replicate'] == library.replicas(reversed(rows))
    assert Counter(library.category(row) for row in rows if row['id'] in jobs['replicate']) == {
        'GA2/g1': 6, 'GA3/g1': 65, 'GA3/g>1': 30}
    assert frame['secondary'] == library.GROUPS and library.primary()['method'] == 'Fp'
    assert library.primary()['comparator'] == 'F0' and library.primary()['inference'] == dict(draws=10000, seed=10034)
    assert [(test['method'], test['comparator']) for test in library.secondaries()] == [
        (test['method'], test['comparator']) for test in confirm.secondaries()]


def test_admission_excludes_all_prior_aliases_and_keeps_fallbacks():
    proof = parse(library.PROOF.read_bytes())
    assert len(proof['mbsk']) == 943 and len(proof['post']) == 57 and proof['logic_files'] == 26
    assert not (proof['post'].keys() & proof['mbsk'].keys())
    assert proof['exclusions']['including_equality']['body'] == 7996
    assert Counter(item['vector'] for item in proof['post'].values()) == {4: 49, 2: 4, 1: 4}
    assert Counter(proof['native_fallback'].values()) == {'different_helper': 8, 'outside_profile': 4}


def test_missing_or_refused_endpoint_never_counts_as_priced():
    row = dict(id='case', ga=3, natural=1, logic_file='logic', stratum='size')
    price = dict(cycles=dict(S=[1] * 8, T=[1] * 8), native_fallback=None, delta_pct=dict(gsu_strict=dict(edit=[0] * 9)))
    admission = dict(native_fallback={}, post={})
    result = library.coverage([row], {'case': price}, admission)
    assert result['by_stratum']['logic/size/GA3/g1']['packets'] == 2
    with pytest.raises(ValueError, match='unreported refusal'):
        library.coverage([row], {'case': dict(price, stock_refusal={'S': 'refused'})}, admission)
    del price['cycles']['S']
    with pytest.raises(ValueError, match='unreported refusal'):
        library.coverage([row], {'case': price}, admission)


def test_l_strided_wire_and_composed_charges_on_both_modes():
    frame, held, bills = released.transfer()
    jobs = parse(roster.blob('graph/eval10/l-jobs.json', library.BLIND))['jobs']
    seen = Counter()
    for row in frame['rows']:
        case = row['id']
        cost = released.costs(row, jobs[case]['command'], bills[case])
        assert cost['launches'] == [1, 2 if row['ga'] == 2 else 1]
        price = held['rows'][case]
        delta = dict(zip(held['methods'], price['delta_pct']['gsu_strict']['edit'], strict=True))
        moved = delta['F2+GA3'] != delta['F2']
        released.composition(price, bills[case], delta, moved)
        if moved:
            seen[library.category(row)] += 1
    assert seen == released.L_SUPPORT and released.L_CELLS['GA2/g>1'] == 0
    fields = jobs[case]['command'].split()
    fields[4] = '2'
    with pytest.raises(ValueError, match='changed strided batch'):
        released.costs(row, ' '.join(fields), bills[case])
