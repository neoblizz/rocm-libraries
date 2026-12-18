"""Usage: tools/tcov11/disk.py tools/cover11/cpu.sh python3 -B -m pytest -q tools/tcov11/test_serial.py."""

import pytest
import yaml

from graph_origami.evidence import parse
from tcov11 import census, serial


def test_nonunique_logic_indices_do_not_leak_through_selectable_uid():
    raw = yaml.safe_dump(dict(DefaultSolution={}, Solutions=[dict(SolutionIndex=0, SolutionUID='0uA'),
                         dict(SolutionIndex=0, SolutionUID='0uB')], ExactLogic=[[[32, 32, 1, 256], [0, 1.]]])).encode()
    matcher = dict(predicate=dict(type='EqualityMatching'), library=dict(table=[dict(key=[32, 32, 1, 256], index=1)]))
    records = {index: dict(libraryLogicIndex=0, solutionUid=10 + index) for index in range(2)}
    _, choices = serial.bind(raw, matcher, records, 'Equality', 'TN')
    assert choices == [((32, 32, 1, 256), 1, 'ambiguous_logic_index')]
    with pytest.raises(ValueError, match='matching rule'):
        serial.bind(raw, matcher, records, 'GridBased', 'TN')
    records[1]['libraryLogicIndex'] = 1
    with pytest.raises(ValueError, match='incumbent'):
        serial.bind(raw, matcher, records, 'Equality', 'TN')


def test_mixed_cannot_be_priced_as_native_fp8_or_screened_on_yaml_mode():
    frontier = parse((census.OUT / 'frontier.json').read_bytes())['groups']['mixed']
    result = parse((census.OUT / 'mixed-serialized.json').read_bytes())
    assert len(result['files']) == 32 and frontier['possible'] == 15 < result['totals']['fresh'] == 156
    assert all(meta['inputs'] == ['Half', 'Half'] and set(meta['storage']) == {'Half', 'Float8_fnuz'}
               for meta in result['files'].values())
    assert sum(sum(meta['reasons'].values()) for meta in result['files'].values()) == 1424
    assert result['modes'] == {'GA2/1->2': 156} and result['distinct']['code'] == 64
