"""Usage: tools/cover11/cpu.sh python3 -B -m pytest -q tools/cov12b/test_census.py"""

import pytest

from cov12b import census
from graph_origami.evidence import parse
from perfwave9.panel import compact


def test_scope_and_counts():
    report = census.report()
    assert compact(report) == census.INDEX.read_bytes()
    assert len(report['classes']) == 15
    assert sum(item['keys'] for name, item in report['classes'].items() if name in census.OUTPUTS) == 549
    for item in report['classes'].values():
        assert sum(item['digits'][:8]) == item['owners'].get('codex-sweep12p', 0)
        assert sum(item['digits'][8:]) == item['owners'].get('codex-sweep12s', 0)


def test_exclusive_ownership():
    assert census.target('unreleased_any_future_reason') == 'unreleased_any_future_reason'
    for other in ('unbound_int8_dest', 'unbound_converted_mfma_type', 'allocation_bound', 'fp8_E', 'exhausted'):
        assert census.target(other) is None


def test_gradient_consumes_e_and_writes_bias():
    records = parse(census.INDEX.read_bytes())['files'].values()
    for item in records:
        contract = item['interface']
        if contract['gradient'] == 'D':
            assert 'E' in contract['inputs'] and set(contract['outputs']) == {'D', 'bias'}
        if 'E' in contract['outputs']:
            assert not contract['gradient'] and 'E' not in contract['inputs']
    assert sum('amaxD' in item['interface']['outputs'] and 'E' in item['interface']['outputs']
               for item in records) == 1


def test_changed_owner_or_hash_is_not_an_input():
    path, item = next(iter(parse(census.INDEX.read_bytes())['files'].items()))
    with pytest.raises(ValueError, match='partition'):
        census.source(path, dict(item, owner='other'))
    with pytest.raises(ValueError, match='source drift'):
        census.source(path, dict(item, source='0' * 64))
