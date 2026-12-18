"""Usage: tools/cover11/cpu.sh python3 -m pytest -q tools/cover11/test_admit.py."""

from collections import defaultdict

import pytest

from cover11 import admit, census
from graph_origami.evidence import parse


@pytest.mark.parametrize('field', admit.IDENTITY)
def test_duplicate_and_historical_hits_are_distinct_refusals(field):
    rows = parse((census.OUT / 'x1a-plan.json').read_bytes())['rows']
    first = rows[0]
    other = next(row for row in rows if row['problem'] != first['problem'])
    blocked = defaultdict(set)
    assert not any(admit.disjoint([first, other], blocked)['hits'].values())
    with pytest.raises(ValueError, match='exposed ' + field):
        admit.disjoint([first, other | {field: first[field]}], blocked)
    blocked[field].add(admit.token(first, field))
    with pytest.raises(ValueError, match='exposed ' + field):
        admit.disjoint([first, other], blocked)


def test_repeat_set_is_predeclared_by_uid():
    rows = [dict(id=str(index), uid=str(index + 17), noise_cell='one' if index < 31 else 'two') for index in range(34)]
    repeats = admit.replicas(rows, 'L3')
    assert len(repeats) == 6 and repeats == admit.replicas(reversed(rows), 'L3')
