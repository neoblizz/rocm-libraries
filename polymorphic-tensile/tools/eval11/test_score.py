"""Usage: PYTHONPATH=tools python3 -B -m pytest -q tools/eval11/test_score.py"""

import numpy as np
import pytest
from scipy.stats import rankdata

from eval10 import gate, panel, score as legacy, timed
from eval11 import audit, score
from graph_origami.evidence import parse


def test_rank_intervals_rerank_ties_on_the_actual_paired_indices():
    cases = [(1, 1), (2, 3), (2, 2), (4, 2)]
    labels = [dict(observed=actual, predicted_pct={'Fp': estimate, 'F0': estimate, 'zero': 0})
              for actual, estimate in cases]
    rank = score.intervals(labels, ['F0', 'Fp', 'zero'], 11003)
    indices = np.random.default_rng(11003).integers(4, size=(10000, 4))
    ranks = rankdata(np.array(cases)[indices], method='average', axis=1) - 2.5
    valid = (ranks.std(axis=1) > 0).all(axis=1)
    normalized = ranks[valid] / ranks[valid].std(axis=1, keepdims=True)
    values = (normalized[:, :, 0] * normalized[:, :, 1]).mean(axis=1)
    assert rank['Fp'] == rank['F0']
    assert rank['Fp']['interval95'] == pytest.approx(np.quantile(values, [.025, .975]))
    assert rank['Fp']['defined_draws'] == valid.sum() < 10000
    assert rank['zero'] == dict(rho=None, interval95=None, defined_draws=0)


def test_p7_labels_have_no_prices_and_replay_old_observations():
    group = 'L2'
    frame = panel.plan(group)
    jobs = gate.read(timed.path(group, 'jobs.json'))
    frame['replicate'] = jobs['replicate']
    raw = audit.labels(frame, gate.read(timed.path(group, 'trace.json')), jobs['jobs'])
    fresh = [parse(line) for line in raw.splitlines()]
    prior = [parse(line) for line in timed.path(group, 'labels.jsonl').read_bytes().splitlines()]
    assert len(fresh) == len(prior) == 2000
    for row, historical in zip(fresh, prior):
        assert 'predicted_pct' not in row
        for key in ('case', 'uid', 'body', 'observed', 'first', 'repeat', 'drift_log', 'resolved', 'between_pp'):
            assert row[key] == historical[key]


def test_paired_all_rows_even_if_unresolved():
    labels = [dict(case=str(index), ga=3, observed=observed, predicted_pct={'F0': 1., 'Fp': 2., 'zero': 0.},
                   resolved=False, floor_pp=30, between_pp=5) for index, observed in enumerate([0., 1., 5., 8.])]
    result = score.describe(labels, 11001)
    assert result['n'] == 4 and not result['resolved']
    assert result['comparisons']['Fp minus zero'] == legacy.paired(labels, ['Fp', 'zero'], 11001,
                                                                     [('Fp', 'zero')])['Fp minus zero']
    assert score.describe([], 11001)['reason'] == 'untested: no supply'
