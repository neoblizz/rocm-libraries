"""Usage: tools/cover11/cpu.sh python3 -B -m pytest -q tools/cov12/test_unkeyed.py."""

from collections import Counter

import pytest

from cov12 import census, dense, problems, unkeyed
from graph_origami.evidence import ROOT, parse, sha


def test_rule_precedes_all_queries():
    frame = parse(problems.OUTPUT.read_bytes())
    assert problems.frame() == frame
    assert frame['problem']['requested'] == 1 and not frame['problem']['experimental']
    for ordinal, (path, item) in enumerate(sorted(frame['files'].items())):
        assert item['ordinal'] == ordinal and item['problems'] == problems.problems(ordinal)
        assert item['problems'][-1] == [1024, 1024, 1, 1024]
        assert item.items() >= census.partition(path).items()
    with pytest.raises(ValueError):
        problems.problems(311)


@pytest.mark.parametrize('group,size', [('streamk', 100), ('experimental', 16), ('grouped', 39)])
def test_no_production_pair(group, size):
    raw = (census.OUT / f'supply-{group}.json').read_bytes()
    source = parse(raw)
    edit = parse((ROOT / 'graph/edits' / f'codex-cov12-{group}.json').read_bytes())
    assert sha(raw) == edit['evidence']['sha256'] and edit['predicted_delta'] is None
    assert not source['rows'] and not source['registration'] and len(source['files']) == size
    expected = parse(problems.OUTPUT.read_bytes())['files']
    counts = Counter()
    for path, item in source['files'].items():
        assert item.items() >= expected[path].items()
        assert not item['bindable_now'] and item['serialized_launch'] is None and item['selected_uid'] is None
        assert item['refusal'] == unkeyed.REFUSAL[group] and item['p1_method'] is None
        if group == 'grouped':
            assert item['mode'] == 'grouped'
        else:
            assert item['source_policy'] == {'StreamK/StaticGrid': item['solutions']}
            assert sum(item['static_screen'].values()) == item['solutions']
            counts.update(item['static_screen'])
    assert counts == source['counts']['static_screen']


def test_dense_refusal_and_exact_unkeyed_partition():
    frame = parse(problems.OUTPUT.read_bytes())
    seen = Counter()
    for group in ('streamk', 'experimental', 'grouped', 'freesize'):
        record = parse((census.OUT / f'supply-{group}.json').read_bytes())
        seen.update(record['files'].keys())
    assert seen == Counter(frame['files'].keys())
    for item in record['files'].values():
        assert item['workspace_bytes'] == 0 < min(item['split_minimum_bytes'])
        assert [dense.minimum(shape) for shape in item['problems']] == item['split_minimum_bytes']
    assert dense.extended() == parse(dense.RULE.read_bytes())
    with pytest.raises(ValueError):
        dense.minimum([0, 1, 1, 4])
