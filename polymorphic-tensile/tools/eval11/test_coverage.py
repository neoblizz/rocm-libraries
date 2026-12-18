"""Usage: PYTHONPATH=tools python3 -B -m pytest -q tools/eval11/test_coverage.py"""

import pytest

from detaxis.packet import uid_number
from eval11 import coverage, registry
from graph_origami.evidence import parse, verified


def test_coverage_counts_confirmed_direction_without_reclassifying_or_pooling_repeats():
    addition = dict(ga=2, natural=1, parts=2, pair='ST', resolved=True, observed=-3., repeat={'observed': 42.})
    removal = dict(addition, ga=3, natural=4, parts=1, observed=5.)
    summary = coverage.directions([addition, removal, dict(removal, natural=8, resolved=False, observed=-2.)])
    assert summary['all'] == dict(bodies=3, resolved=2, wins=1)
    assert summary['add'] == summary['GA2'] == dict(bodies=1, resolved=1, wins=1)
    assert summary['remove'] == summary['GA3'] == dict(bodies=2, resolved=1, wins=0)


@pytest.mark.parametrize('change', [dict(ga=4), dict(parts=1), dict(pair='SU'), dict(observed=0.)])
def test_coverage_refuses_non_scope_or_invalid_edits(change):
    sample = dict(ga=2, natural=1, parts=2, pair='ST', resolved=True, observed=2.)
    with pytest.raises(ValueError):
        coverage.directions([dict(sample, **change)])


def test_phase11_mi300x_coverage_excludes_l12_across_both_interventions():
    def plan(group):
        return parse(verified(registry.path(group, 'plan.json'), 'HEAD'))

    frames = [plan(group) for group in (*coverage.PANELS, 'L15')]
    rows = [row for frame in frames for row in frame['rows']]
    refused = plan('L12')['rows']
    assert len(rows) == 13270 and len(refused) == 84
    assert len({row['logic_file'] for row in rows}) == 137
    assert sum(len(frame['replicate']) for frame in frames) == 1342
    for field in ('id', 'uid', 'symbol', 'body', 'problem'):
        normalize = uid_number if field == 'uid' else str
        seen = {normalize(row[field]) for row in rows}
        assert len(seen) == len(rows)
        assert seen.isdisjoint(normalize(row[field]) for row in refused)
