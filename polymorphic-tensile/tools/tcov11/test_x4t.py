"""Usage: tools/cover11/cpu.sh python3 -B -m pytest -q tools/tcov11/test_x4t.py."""

from collections import defaultdict

import pytest

from cover11 import coverage as typed
from graph_origami.evidence import parse, sha
from tcov11 import census, closure, coverage, inventory, releases, wire


def artifact(suffix):
    return parse((census.OUT / ('x4ta-' + suffix + '.json')).read_bytes())


def test_explicit_is_not_conversion_or_implicit_activation():
    table = releases.groups()['TypeTNExplicit']['TN']
    problem, _, _ = census.sections((census.prior.BASE / table['path']).read_bytes())
    assert releases.explicit(problem)
    for field, value in [('DataTypeA', 13), ('MacDataTypeA', 4), ('MacDataTypeB', 11), ('UseE', True),
                         ('UseScaleAB', 'Vector'), ('SwizzleTensorB', True), ('OutputAmaxD', True)]:
        assert not releases.explicit(dict(problem, **{field: value}))


def test_close_padding_uid_then_second_padding_alias():
    pool = [dict(recipe=dict(index=index, uid=uid, symbol_sha256=symbol), abi=dict(body=body),
                 release='Type', macro='macro') for index, (uid, symbol, body) in enumerate([
                     ('0uA', 'one', 'padded'), ('0uB', 'two', 'bare'), ('0uB', 'three', 'next'),
                     ('0uC', 'four', 'short'), ('0uD', 'four', 'last'), ('0uE', 'five', 'fresh')])]
    codes = dict(padded='same', bare='same', next='more', short='more', last='last', fresh='other')
    blocked = defaultdict(set, body={'padded'}, problem={'prior'})
    before, after = closure.close(pool, codes, blocked)
    assert before['counts']['uid'] == 1 and after['counts']['uid'] == 4
    assert blocked['body'] == codes.keys() - {'fresh'}
    assert blocked['code'] == {'same', 'more', 'last'} and blocked['problem'] == {'prior'}
    pool[-1]['abi']['code'] = codes['fresh']
    assert inventory.schedule(pool[-1], {'code': {'other'}}) == 'exposed'


def test_strict_wire_and_unpadded_identity():
    frame = artifact('plan')
    row, = frame['rows']
    raw = (census.OUT / 'x4ta-packets.tsv').read_text()
    assert set(wire.bind(frame, raw)[row['id']]) == {'S', 'T'}
    with pytest.raises(ValueError, match='allocation'):
        wire.bind(frame, raw.replace(' 8192 ', ' 4096 '))
    row['code'] = row['body']
    with pytest.raises(ValueError, match='non-X4t'):
        wire.bind(frame, raw)


def test_proof_requires_all_arms_no_labels():
    coverage.verified_gate()
    plan, jobs, gate = map(artifact, ('plan', 'jobs', 'gate'))
    assert jobs['plan_sha256'] == sha((census.OUT / 'x4ta-plan.json').read_bytes())
    typed.check_gate(plan['rows'], gate, jobs)
    case, = gate['rows'].values()
    case['gates']['T'].pop()
    with pytest.raises(ValueError, match='incomplete proof'):
        typed.check_gate(plan['rows'], gate, jobs)
