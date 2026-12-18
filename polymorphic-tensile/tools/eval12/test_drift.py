"""Usage: tools/cover11/cpu.sh python3 -B -m pytest -q tools/eval12/test_drift.py"""

from copy import deepcopy
from math import log

import numpy as np
import pytest

from eval12 import drift, timed
from perfwave9.score import measure


def observation(ratio):
    slots = [ratio if (slot in (1, 2)) != bool(block % 2) else 1. for block in range(8) for slot in range(4)]
    return dict(gpu=2, batch='first', failed=[], gates={arm: [[8, 47]] * 4 for arm in 'ST'},
                pairs={'ST': [slots, [.75] * 32]})


def instrument():
    old = dict(batches={'first': dict(replicate=False), 'repeat': dict(replicate=True)}, device='A',
               gate_fingerprint_changes=[], rows={'case': observation(2)},
               replicates={'case': dict(observation(5), batch='repeat')})
    new = dict(deepcopy(old), batches={'first': dict(replicate=False)}, replicates={}, rows={'case': observation(4)})
    labels = {'case': dict(natural=2, first=measure(old['rows']['case']['pairs']['ST']))}
    return labels, old, new


def test_only_the_original_first_pass_is_paired():
    labels, old, fresh = instrument()
    assert drift.changes(labels, old, old, fresh) == [dict(case='case', direction='removals',
                                                        change=pytest.approx(log(2)))]
    fresh['rows'] = old['rows']
    assert drift.changes(labels, old, old, fresh)[0]['change'] == 0


@pytest.mark.parametrize('override', [dict(gpu=0), dict(gates={}), dict(batch='unplanned'), dict(pairs={})])
def test_assignment_gates_and_support_are_not_optional(override):
    labels, old, fresh = instrument()
    fresh['rows']['case'].update(override)
    with pytest.raises((ValueError, KeyError)):
        drift.changes(labels, old, old, fresh)


def test_no_new_or_substitute_repeats():
    labels, old, fresh = instrument()
    with pytest.raises(ValueError):
        drift.changes(labels, old, old, old)
    fresh['rows'].clear()
    with pytest.raises(ValueError):
        drift.changes(labels, old, old, fresh)
    config = dict(jobs=dict.fromkeys(range(2000)), replicate=list(range(200)), build={'hip': 'test'})
    replay = timed.config_for('DR', config)
    assert not replay['replicate'] and replay['jobs'] == config['jobs'] and len(config['replicate']) == 200
    with pytest.raises(ValueError, match='incomplete L3 instrument'):
        timed.config_for('DR', replay)


def test_batched_intervals_use_the_same_plan_order_draws():
    values = np.asarray([-.21, -.09, -.04, -.03, .02, .06, .07, .08, .12, .35])
    rows = [dict(change=value, case=str(index)) for index, value in enumerate(values)]
    summary = drift.summarize(rows)
    draws = np.random.default_rng(12007).integers(len(rows), size=(10000, len(rows)))
    for method, sample in [('signed', values), ('absolute', abs(values))]:
        assert summary[method]['median'] == np.median(sample)
        interval = np.percentile(np.median(sample[draws], axis=1), [2.5, 97.5])
        assert np.array_equal(interval, summary[method]['interval95'])
