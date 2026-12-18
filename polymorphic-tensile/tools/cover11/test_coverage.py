"""Usage: tools/cover11/cpu.sh python3 -m pytest -q tools/cover11/test_coverage.py."""

import pytest

from cover11 import census, coverage
from graph_origami.evidence import parse


def test_transitive_alias_across_releases():
    rows = {'case': dict(uid='0uA', symbol='first', body='alpha', problem='gfx942|32|32|512|1')}
    fixtures = [('0uD', 'end', 'delta'), ('0uC', 'last', 'delta'), ('0uC', 'bridge', 'gamma'),
                ('0uB', 'bridge', 'alpha'), ('0uA', 'first', 'alpha'), ('0uE', 'other', 'epsilon')]
    kernels = [dict(recipe=dict(uid=uid, index=index, symbol_sha256=symbol), abi=dict(body=body),
                    release='release' + str(index), macro='tile') for index, (uid, symbol, body) in enumerate(fixtures)]
    keys, aliases = coverage.close(rows, kernels)
    assert set(keys['body']) == aliases.keys() == {'alpha', 'gamma', 'delta'}
    assert keys['uid'] == ['10', '11', '12', '13']
    assert keys['symbol'] == ['bridge', 'end', 'first', 'last']
    assert keys['problem'] == ['gfx942|32|32|512|1']


def test_blind_proof_no_missing_patterns_or_timing():
    rows, gate, jobs = [parse((census.OUT / ('x1a-' + suffix + '.json')).read_bytes())
                        for suffix in ('plan', 'gate', 'jobs')]
    coverage.check_gate(rows['rows'], gate, jobs)
    case = next(iter(gate['rows'].values()))
    case['pairs']['ST'] = []
    with pytest.raises(ValueError, match='incomplete proof'):
        coverage.check_gate(rows['rows'], gate, jobs)
    case['pairs'].clear()
    case['gates']['S'].pop()
    with pytest.raises(ValueError, match='incomplete proof'):
        coverage.check_gate(rows['rows'], gate, jobs)
