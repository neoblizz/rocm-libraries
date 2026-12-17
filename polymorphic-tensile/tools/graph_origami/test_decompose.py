"""Usage: PYTHONPATH=tools python3 -m pytest tools/graph_origami/test_decompose.py. Frozen CPU evidence."""

import numpy as np
import pytest

from graph_origami import decompose, extended_score, score
from graph_origami.evidence import parse


def test_observed_prices_and_trace_differences():
    ledger = parse(decompose.TERMS.read_bytes())['rows']
    cases = parse(extended_score.SCORES.read_bytes())['rows']
    assert len(ledger) == len(cases) == 339
    for case, row in zip(cases, ledger, strict=True):
        assert case['id'] == row['id']
        for method in ('stock', 'traffic', 'all'):
            price = case['prices'][method]
            if price is None:
                assert row['delta'] is None or row['delta'][method] is None
                continue
            left, right, delta = [row[field][method] for field in ('before', 'after', 'delta')]
            assert all(value == right[name] - left[name] for name, value in delta.items())
            assert 100 * delta['cycles'] / left['cycles'] == price
            for end in (left, right):
                assert max(end['l2'], end['mall'], end['dram']) == end[end['memory_max'].split('+')[0]]
                if method != 'stock':
                    assert end['l2_resident'] == (end['l2_miss_bytes'] == 0)


def test_concentration_is_not_a_direct_price():
    rows = parse(decompose.TERMS.read_bytes())['rows']
    fresh = [row for row in rows if row['cohort'] == 'F']
    resident = [row for row in fresh if all(row[side]['traffic']['l2_resident'] for side in ('before', 'after'))]
    assert len(resident) == 4 and sum(row['family'] == 'active' for row in resident) == 3
    assert all(row['delta']['traffic']['L_mainloop'] == 0 for row in fresh)
    local = [row for row in rows if row['cohort'] == 'E' and row['arch'] == 'gfx1201' and row['delta']]
    hidden = [row for row in local if row['delta']['traffic']['concentration'] and not row['delta']['traffic']['cycles']]
    assert len(hidden) == 67
    assert all(row[side]['traffic']['memory_max'] == 'l2' for row in hidden for side in ('before', 'after'))


def test_posthoc_split_unit_sensitivity():
    rows = [row for row in parse(extended_score.SCORES.read_bytes())['rows']
            if row['cohort'] == 'STRUCT' and row['family'] != 'cap']
    for key, reference, interval in [('problem', 'zero', [-.558018, -.030805]),
                                     ('problem', 'p3_structure', [-.064590, .132631]),
                                     ('uid', 'zero', [-.585045, .006910])]:
        groups = sorted({row[key] for row in rows})
        draws = np.random.default_rng(5105).integers(len(groups), size=(10000, len(groups)))
        paired = []
        for method in ('all', reference):
            costs = np.array([np.median([abs(np.log1p(row['prices'][method] / 100) - np.log1p(row['observed'] / 100))
                                        for row in rows if row[key] == group]) for group in groups])
            paired.append(np.median(costs[draws], axis=1))
        assert score.bounds(paired[0] - paired[1]) == pytest.approx(interval, abs=1.e-6)
