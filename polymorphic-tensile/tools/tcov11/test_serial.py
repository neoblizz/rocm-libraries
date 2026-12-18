"""Usage: tools/tcov11/disk.py tools/cover11/cpu.sh python3 -B -m pytest -q tools/tcov11/test_serial.py."""

import pytest
import yaml

from graph_origami.evidence import parse
from tcov11 import census, equality, serial


@pytest.mark.parametrize('family', ['GridBased', 'Equality'])
def test_dense_source_key_is_dc_ab_even_when_selector_ignores_leading_dimensions(family):
    shape = [96, 64, 1, 512]
    source = dict(DefaultSolution={}, Solutions=[dict(SolutionIndex=0, SolutionUID='0uA')])
    matcher = dict(predicate=dict(type=family + 'Matching'), library=dict(table=[dict(key=shape, index=1)]))
    records = {1: dict(libraryLogicIndex=0, solutionUid=10)}
    for suffix, reason in [([], None), ([96, 96, 512, 64], None), ([512, 64, 96, 96], 'non_dense_stride')]:
        raw = yaml.safe_dump(dict(source, ExactLogic=[[shape + suffix, [0, 1.]]])).encode()
        assert serial.bind(raw, matcher, records, family, 'TT')[1] == [(tuple(shape), 1, reason)]


def test_selector_only_control_preserves_input_solution_and_exact_choice():
    table = [dict(key=[32, 32, 1, 2048], index=1)]
    row = dict(predicate=dict(type='GridBasedMatching'), library=dict(type='Matching', distance='GridBased', table=table))
    original = dict(library=dict(rows=[row]), solutions=[dict(index=1, solutionUid=10)])
    control = equality.change_selector(original, 'GridBased', 'Equality')
    assert control['library']['rows'][0]['library']['table'] == table
    assert control['solutions'] == original['solutions']
    assert equality.change_selector(control, 'Equality', 'GridBased') == original
    with pytest.raises(ValueError, match='mismatch'):
        equality.change_selector(control, 'GridBased', 'Equality')
    with pytest.raises(ValueError, match='unknown'):
        equality.change_selector(control, 'Equality', 'Range')


def test_source_selector_wins_over_folder_but_cannot_disagree_with_serialization():
    shape = [32, 64, 1, 256]
    raw = yaml.safe_dump(dict(LibraryType='GridBased', DefaultSolution={}, Solutions=[dict(SolutionIndex=0,
                         SolutionUID='0uA')], ExactLogic=[[shape, [0, 1.]]])).encode()
    matcher = dict(predicate=dict(type='GridBasedMatching'),
                   library=dict(distance='GridBased', table=[dict(key=shape, index=1)]))
    records = {1: dict(libraryLogicIndex=0, solutionUid=10)}
    assert serial.bind(raw, matcher, records, 'Equality', 'TT')[1] == [(tuple(shape), 1, None)]
    matcher['library']['distance'] = 'Equality'
    with pytest.raises(ValueError, match='matching rule'):
        serial.bind(raw, matcher, records, 'Equality', 'TT')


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


def test_serialized_multiple_guard_covers_each_free_and_bound_axis_before_any_split():
    from tcov11 import predicates

    state = dict(AssertSummationElementMultiple=32, AssertFree0ElementMultiple=4, AssertFree1ElementMultiple=8)
    checks = [dict(type='Free0SizeMultiple', index=0, value=4), dict(type='Free1SizeMultiple', index=0, value=8),
              dict(type='BoundSizeMultiple', index=-1, value=32)]
    rules = predicates.multiples(checks, state)
    assert not predicates.violations([2048, 2048, 1, 5568], rules)
    for rows, cols, depth in ((2048, 2048, 5560), (1024, 4096, 2872)):
        assert predicates.violations([rows, cols, 1, depth], rules) == {
            'BoundSizeMultiple': dict(value=depth, multiple=32, remainder=24)}
    assert set(predicates.violations([2, 4, 1, 4096], rules)) == {'Free0SizeMultiple', 'Free1SizeMultiple'}
    with pytest.raises(ValueError, match='different source'):
        predicates.multiples(checks[:-1], state)
    with pytest.raises(ValueError, match='unknown dimension'):
        predicates.multiples(checks + [checks[-1]], state)
    with pytest.raises(ValueError, match='unknown dimension'):
        predicates.multiples([dict(checks[-1], index=0)], state)
