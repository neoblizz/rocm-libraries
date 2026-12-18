"""Usage: PYTHONPATH=tools python3 -B -m pytest -q tools/ga3_10/test_additions.py."""

import numpy as np
import pytest

from ga3_10 import additions
from graph_origami.score import spearman


def test_reranking_duplicate_draws_uses_average_ranks():
    target = np.array([[3, 1, 1, 1, 2], [3, 2, 2, 3, 1]])
    proxy = np.array([[8, 5, 5, 5, 4], [8, 4, 4, 8, 5]])
    result = np.sum(additions.rerank(target) * additions.rerank(proxy), axis=1)
    assert result == pytest.approx([spearman(left, right) for left, right in zip(target, proxy, strict=True)])
    with pytest.raises(ValueError, match='undefined'):
        additions.rerank(np.ones((1, 5)))


def test_workspace_check_uses_arms_not_percent_and_keeps_unresolved():
    rows = [dict(natural=1, parts=2, body=case, median_us=[10, 10 + case], workspace_bytes=[0, 10 * case],
                 resolved=False, observed=-case) for case in range(1, 5)]
    summary = additions.describe([*rows, dict(natural=1, parts=4), dict(natural=2, parts=1)])
    assert summary['n'] == 4 and summary['median_added_us'] == 2.5 and summary['rho_added_workspace'] == 1
    assert summary['rho_added_base'] is None
    with pytest.raises(ValueError, match='disjoint'):
        additions.describe([*rows, rows[1]])


def test_workspace_and_base_correlations_are_distinct_paired_diagnostics():
    rows = [dict(natural=1, parts=2, body=index, median_us=[128 - index, 128], workspace_bytes=[0, 256 * index],
                 observed=100 * index / (128 - index)) for index in range(1, 100)]
    result = additions.replicate(rows)
    assert result['lower_above_half']
    assert result['interval95']['workspace'] == pytest.approx([1, 1])
    assert result['interval95']['base'] == pytest.approx([-1, -1])
