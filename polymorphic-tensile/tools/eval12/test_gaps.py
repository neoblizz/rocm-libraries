"""Usage: tools/cover11/cpu.sh python3 -B -m pytest -q tools/eval12/test_gaps.py"""

from collections import Counter

import pytest

from eval12 import coverage, gaps
from graph_origami.evidence import parse


def test_file_reason_is_the_first_zero_remaining_gate_not_the_largest_bucket():
    counts = dict(matrix_or_workgroup=100, batch=15, exact_pattern_or_split_depth=1)
    assert gaps.indexed_reason(counts, 0, 0, True) == ('structural', 'exact_pattern_or_split_depth')
    counts.update(structural=3)
    assert gaps.indexed_reason(counts, 0, 0, True) == ('history', 'exhausted')
    assert gaps.indexed_reason(counts, 2, 0, True) == ('cpu_predicate', 'D27_refusal')
    assert gaps.indexed_reason(counts, 2, 1, False) == ('wire', 'no_P1_binding')
    assert gaps.indexed_reason(counts, 2, 1, True) == ('survivor', None)


def test_refuse_unsupported_screen_changes():
    with pytest.raises(ValueError):
        gaps.indexed_reason({'unknown': 1}, 0, 0, False)
    with pytest.raises(ValueError):
        gaps.indexed_reason({'structural': 1}, 1, 2, True)
    with pytest.raises(ValueError):
        gaps.preproof({'eligible': 1}, 1)
    with pytest.raises(ValueError):
        gaps.preproof({'batch': 1}, 2)


def test_cpu_survivor_is_not_a_supported_price_or_a_measured_file():
    result = parse(gaps.OUTPUT.read_bytes())
    files, totals = result['files'], result['totals']
    covered = parse(coverage.INDEX.read_bytes())['files']
    population = parse(coverage.census.OUTPUT.read_bytes())['files']
    assert files.keys() == population.keys() - covered.keys() and len(files) == totals['files'] == 716
    assert Counter(row['first_reason'] for row in files.values()) == totals['by_first_reason']
    assert Counter(row['stage'] for row in files.values()) == totals['by_stage']
    assert all(not row['any_fresh_admissible'] and not row['fresh_admissible_by_cell'] for row in files.values())
    survivor, = [row for row in files.values() if row['cpu_d27_by_cell']]
    assert survivor['cpu_d27_by_cell'] == {'GA2/g1': 1}
    assert survivor['extension'] == 'x4e' and not survivor['p1_binding']
    assert survivor['extension'] not in result['policy']['wires']
    for row in files.values():
        for field in ['historical_first_by_key', 'ga_keys', 'first_by_key', 'ignoring_history']:
            if field in row:
                assert sum(row[field].values()) == row['keys']
