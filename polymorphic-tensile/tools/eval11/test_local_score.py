"""Usage: PYTHONPATH=tools python3 -B -m pytest -q tools/eval11/test_local_score.py"""

import math

import pytest

from eval11 import local_score as local
from graph_origami.evidence import parse


def observation(edit, clone=0, mirror=0, clone_mirror=0):
    return dict(ST=dict(observed=edit, floor=mirror), SU=dict(observed=clone, floor=clone_mirror))


def test_gf_floor_uses_other_bodies_and_the_log_direction():
    drifts = dict(self=1, other=.01, third=.025)
    loss = local.resolution('self', observation(3.5), observation(10), drifts)
    gain = local.resolution('self', observation(-3.5), observation(10), drifts)
    assert loss['between_log'] == gain['between_log'] == .035
    assert not loss['resolved'] and gain['resolved'] and not gain['confirmed']
    assert loss['floor_pp'] == pytest.approx(100 * math.expm1(.035))
    assert gain['floor_pp'] == pytest.approx(-100 * math.expm1(-.035))
    drifts['other'] = .15
    assert local.resolution('self', observation(6), observation(6), drifts)['between_log'] == pytest.approx(.0875)
    with pytest.raises(ValueError, match='independent'):
        local.resolution('self', observation(40), observation(40), {'self': .5})


@pytest.mark.parametrize('blocked', [observation(8, clone=-8), observation(8, mirror=8),
                                     observation(8, clone_mirror=9), observation(2.9)])
def test_gf_requires_both_mirrors_and_the_same_pass_clone(blocked):
    good = observation(12)
    drifts = {'other': 0}
    assert not local.resolution('self', blocked, good, drifts)['resolved']
    assert not local.resolution('self', good, blocked, drifts)['confirmed']
    assert local.resolution('self', good, good, drifts)['confirmed']


def test_gf_small_confirmation_requires_same_sign_and_independent_repeat(monkeypatch):
    monkeypatch.setattr(local, 'MIN_LOG_FLOOR', .01)
    first = observation(-2)
    for second in (observation(2), observation(-3, clone=-4), observation(-3, mirror=4)):
        assert not local.resolution('case', first, second, {'other': 0})['resolved']
    assert local.resolution('case', first, observation(-3), {'other': 0})['resolved']


def test_gf_labels_price_free_and_each_body_counted_once():
    from eval11 import gf

    jobs = parse(gf.path('jobs.json').read_bytes())
    frame = parse(gf.path('plan.json').read_bytes())
    frame['rows'] = frame['rows'][:3]
    cases = frame['replicate'] = [item['id'] for item in frame['rows']]
    mirror = [[1., 2., 2., 1., 2., 1., 1., 2.] * 4, [3.] * 32]
    clone = [[1.] * 32, [3.] * 32]
    records = [dict(case=case, phase=phase, pairs=dict(ST=mirror, SU=clone))
               for phase in ('first', 'repeat') for case in cases]
    values = [parse(line) for line in local.labels(frame, dict(records=records), jobs).splitlines()]
    assert [item['case'] for item in values] == cases
    assert all(item['resolved'] and item['confirmed'] and item['observed'] == 100
               and item['clone']['observed'] == 0 and 'predicted_pct' not in item for item in values)
    with pytest.raises(ValueError, match='independent repeats'):
        local.labels(frame, dict(records=records[:-1]), jobs)
