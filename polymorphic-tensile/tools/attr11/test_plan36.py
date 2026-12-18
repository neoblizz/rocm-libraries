"""Usage: tools/attr11/cpu.sh python3 -B -m pytest -q tools/attr11/test_plan36.py."""

from copy import deepcopy
from datetime import timedelta
from math import log

import numpy as np
import pytest

from attr11 import budget34, plan36, run36


def samples(ratio):
    events = [ratio if (slot in (1, 2)) != bool(block % 2) else 1. for block in range(8) for slot in range(4)]
    gates = {arm: [[8, 123]] * 4 for arm in 'ST'}
    return dict(gpu=0, batch='first', gates=gates, failed=[], pairs={'ST': [events, [.5] * 32]})


def windows():
    original = dict(batches={'first': dict(replicate=False), 'repeat': dict(replicate=True)}, device='device',
                    gate_fingerprint_changes=[], rows={'a': samples(2.)}, replicates={'a': dict(samples(3.), batch='repeat')})
    fresh = deepcopy(original)
    fresh['rows']['a'] = samples(4.)
    fresh['replicates']['a'] = dict(samples(.25), batch='repeat')
    return {'a': dict(kind='parallel', first=dict(observed=100.))}, original, fresh


def test_first_only_not_the_replicate_or_difference_in_percentage_points():
    labels, original, fresh = windows()
    rows = plan36.changes(labels, original, fresh, original)
    assert len(rows) == 1 and rows[0]['change'] == pytest.approx(log(2.))
    assert plan36.changes(labels, original, original, original)[0]['change'] == 0


def test_drift_refuses_changed_support_batch_lane_and_fingerprints():
    for run in ('rows', 'replicates'):
        for mutation in ({'gpu': 1}, {'batch': 'repeat' if run == 'rows' else 'first'}, {'gates': {}}, None):
            labels, original, fresh = windows()
            if mutation:
                fresh[run]['a'].update(mutation)
            else:
                del fresh[run]['a']
            with pytest.raises(ValueError):
                plan36.changes(labels, original, fresh, original)


def test_paired_medians_recomputed_on_the_same_seeded_body_indices():
    values = np.array([-7., -3., -1., 1., 3., 4., 5., 8., 12., 20.])
    rows = [dict(case=str(index), change=value) for index, value in enumerate(values)]
    result = plan36.summarize(rows)
    draws = np.random.default_rng(11114).integers(10, size=(10000, 10))
    for name, series in (('signed', values), ('absolute', abs(values))):
        samples = np.median(series[draws], axis=1)
        assert result[name] == dict(median=np.median(series), draws=10000,
                                    interval95=np.quantile(samples, [.025, .975]).tolist())
    for changed in [[], rows[::-1], rows + rows[-1:], [dict(case='bad', change=np.inf)]]:
        with pytest.raises(ValueError):
            plan36.summarize(changed)


def test_window_requires_prior_publication_and_conservative_clock_margin():
    now = budget34.CUTOFF - timedelta(seconds=55)
    publication = dict(committed=(now - timedelta(seconds=60)).isoformat(), verified_at=now.isoformat())
    clock = [now.timestamp() + 51, now.timestamp() - 1, now.timestamp() + 53]
    start = dict(publication=publication, clock=clock, prior_s=0, started=now.isoformat())
    end = dict(ended=(now + timedelta(seconds=43)).isoformat())
    assert run36.elapsed(start, end) == 43
    with pytest.raises(ValueError, match='last start'):
        run36.reserve(publication, clock, now + timedelta(seconds=1))
    with pytest.raises(ValueError, match='publication'):
        run36.reserve(dict(publication, verified_at=budget34.CUTOFF.isoformat()), clock, now)
    with pytest.raises(ValueError, match='prior'):
        run36.elapsed(dict(start, prior_s=1), end)
    for duration in (0, -1, 300, 307):
        with pytest.raises(ValueError):
            run36.elapsed(start, dict(ended=(now + timedelta(seconds=duration)).isoformat()))
