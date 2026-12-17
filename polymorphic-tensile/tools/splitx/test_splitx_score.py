"""Usage: PYTHONPATH=tools python3 -B -m pytest -q tools/splitx/test_splitx_score.py (synthetic outcomes)."""

from copy import deepcopy
import math

import pytest

from graph_origami.evidence import encode, sha
from splitx.audit import ADJUSTED, DEADLINE, pending, process, timing_cases
from splitx.forecast import additions, cross_check, text
from splitx.protocol import OUT, allocation, placement, plan, read, timestamp
from splitx.register import METHODS
from splitx.score import join, paired, panel, prices, score


def fixtures():
    pairs = [('first', 10, 3, 9), ('first', -6, 3, -10), ('second', -4, 5, 0), ('third', 12, 2, -12)]
    return [dict(arch='gfx942', uid=uid, text_sha256='shared' if index < 3 else 'single', problem=str(index),
                 observed=actual, floor=floor, refusal=None,
                 prices=dict(zero=0., rounds=0., stock=0., p3_structure=actual, fixup=forecast, all=forecast))
            for index, (uid, actual, floor, forecast) in enumerate(pairs)]


def test_mirror_floor_and_ratio():
    timing = paired([[[9, 11], [22, 18]]] * 8, [.3] * 32)
    assert (timing['observed'], timing['sd_pp'], timing['floor']) == (100, 0, 20)
    assert timing['median_us'] == [10, 20]
    varied = paired([[[1, 1], [2, 2]]] * 4 + [[[100, 100], [100, 100]]] * 4, [1.1] * 32)
    assert varied['observed'] == 50 and varied['sd_pp'] > 0
    assert varied['host_at_least_event'] == 32


@pytest.mark.parametrize('bad', [0., -1., float('nan'), float('inf'), None, True])
def test_partial_or_invalid_timing(bad):
    blocks = [[[9, 11], [22, 18]]] * 8
    for invalid, host in [(blocks[:-1], [1] * 32), (blocks, [1] * 31), (blocks, [bad] * 32),
                          (blocks[:-1] + [[[1, bad], [1, 1]]], [1] * 32)]:
        with pytest.raises(ValueError):
            paired(invalid, host)


def test_b1_units_and_midrank():
    rows = fixtures()
    results = panel(rows)['units']
    assert {key: value['count'] for key, value in results.items()} == dict(uid=3, problem=4, text_sha256=2)
    expected = dict(problem=(.75, .5, 2/3, .5), uid=(2/3, .5, .5, 1/3))
    for key, (direction, size, accuracy, close) in expected.items():
        models = results[key]['models']
        primary = models['all']
        assert primary['sign']['resolved'] == pytest.approx(direction)
        assert primary['magnitude']['resolved'] == pytest.approx(size)
        assert primary['sign']['accuracy'] == pytest.approx(accuracy)
        assert primary['magnitude']['accuracy'] == pytest.approx(close)
        assert models['zero']['rank'] is None and models['zero']['sign']['accuracy'] == 0.
        assert models['p3_structure']['rank'] == pytest.approx(1.)
        assert models['p3_structure']['vs_zero']['ci'][1] < 0
        assert primary['vs_p3_structure']['gap'] == primary['loss']
        assert results[key] == score(rows[::-1], key)


def test_paired_gap_is_difference_of_medians():
    rows = fixtures()[:3]
    for row, observed, error in zip(rows, [.01, .02, .07], [.03, .11, .02]):
        row['observed'] = 100 * math.expm1(observed)
        row['prices']['all'] = 100 * math.expm1(observed + error)
    estimated = score(rows, 'problem')['models']['all']['vs_zero']
    assert estimated['gap'] == pytest.approx(.01)
    assert estimated['ci'] == pytest.approx([-.05, .09])


def test_null_and_unresolved_are_not_evidence_of_equivalence():
    rows = [row | dict(floor=abs(row['observed'])) for row in fixtures()]
    model = score(rows, 'uid')['models']['all']
    assert model['sign']['resolved'] == 0
    assert model['sign']['accuracy'] is model['magnitude']['accuracy_ci'] is None
    assert model['sign']['defined_draws'] == 0
    assert panel([row | dict(refusal='missing') for row in rows])['units'] == {}


@pytest.mark.parametrize('field,bad', [('uid', ''), ('problem', None), ('arch', 'gfx1201'), ('observed', -100.),
                                       ('observed', math.nan), ('floor', -1), ('floor', False), ('prices', {})])
def test_common_support(field, bad):
    rows = fixtures()
    with pytest.raises(ValueError):
        score(rows + rows, 'uid')
    rows[0][field] = bad
    with pytest.raises(ValueError):
        score(rows, 'uid')


def test_frozen_endpoint_identity_and_denominator():
    frame = plan()
    row = frame['rows'][0]
    case = row['id']
    identity = {key: row[key] for key in ('uid', 'index', 'symbol')}
    capture = identity | dict(workspace=allocation(row), lane=placement(frame)[case], packets=['one', 'two', 'three'],
                              device={}, receipt_sha256='gate')
    prediction = identity | dict(capture_sha256=sha(encode(capture)), packets=capture['packets'],
                                 lane=capture['lane'], text_sha256=text(frame, row), ratio=dict.fromkeys(METHODS, 1.),
                                 before=dict(cycles=dict.fromkeys(METHODS, 5.)), after=dict(cycles=dict.fromkeys(METHODS, 5.)),
                                 delta_cycles=dict.fromkeys(METHODS, 0.), delta_pct=dict.fromkeys(METHODS, 0.))
    gate = dict(track='P', pending=[], passed={case: capture}, refused={item['id']: 'support' for item in frame['rows'][1:]})
    freeze = dict(track='P', pending=[], timing_arch='gfx942', forecasts={case: prediction}, refused=gate['refused'])
    measured = dict(track='P', passed={}, refused={case: 'interrupted'})
    joined = join(frame, gate, freeze, measured)
    assert len(joined) == 25 and all(item['observed'] is None and item['arch'] == 'gfx942' for item in joined)
    assert joined[0]['refusal'] == 'measure:interrupted'
    with pytest.raises(ValueError):
        join(frame, gate, freeze, measured | dict(refused={}))
    with pytest.raises(ValueError):
        join(frame, gate, freeze, measured | dict(track='L'))
    for field in ('uid', 'index', 'symbol', 'text_sha256', 'capture_sha256', 'lane', 'packets'):
        with pytest.raises(ValueError):
            prices(frame, row, prediction | {field: None}, capture)
    for value in (-100, math.nan, None, True, 1.):
        changed = deepcopy(prediction)
        changed['delta_pct']['all'] = value
        with pytest.raises(ValueError):
            prices(frame, row, changed, capture)


def test_demand_problem_is_a_hard_exclusion():
    frame = plan()
    assert cross_check(frame)['aliases'] == 191
    frame['rows'][0]['problem'] = 'gfx942|512|2048|1959|1'
    with pytest.raises(ValueError, match='peer problem'):
        cross_check(frame)


def test_local_freeze_cannot_authorize_primary_or_hide_missing_cases():
    frame = plan()
    gate = read(OUT / 'gate.json')
    freeze = dict(track='L', pending=gate['pending'], timing_arch='gfx1201', forecasts=gate['passed'], refused=gate['refused'])
    assert set(gate['pending']) == pending(frame)
    assert len(additions(frame, gate)) == 50
    allowed = timing_cases(frame, gate, freeze, 'L')
    assert len(allowed) == 33 and all(gate['passed'][case]['lane'] == 'local' for case in allowed)
    with pytest.raises(ValueError):
        timing_cases(frame, gate, freeze, 'P')
    for changed in (dict(timing_arch='gfx942'), dict(pending=[]), dict(forecasts={}), dict(refused={})):
        with pytest.raises(ValueError):
            timing_cases(frame, gate, freeze | changed, 'L')


@pytest.mark.parametrize('passed_count', [0, 2, 4])
def test_primary_can_add_only_original_pending_cases(passed_count):
    frame = plan()
    gate = read(OUT / 'gate.json')
    deferred = gate['pending']
    gate.update(track='P', pending=[])
    for case in deferred[:passed_count]:
        gate['passed'][case] = dict(lane='scheduled')
    for case in deferred[passed_count:]:
        gate['refused'][case] = 'not-acquired-scheduler-resources'
    freeze = dict(track='P', pending=[], timing_arch='gfx942', forecasts=gate['passed'], refused=gate['refused'])
    assert additions(frame, gate) == set(deferred[:passed_count])
    assert len(timing_cases(frame, gate, freeze, 'P')) == 17 + passed_count
    gate['refused'].pop(next(iter(gate['refused'])))
    with pytest.raises(ValueError):
        timing_cases(frame, gate, freeze, 'P')


def test_no_scheduler_timeout_before_deadline_or_late_primary_additions():
    frame = plan()
    with pytest.raises(ValueError, match='premature'):
        process(frame, ADJUSTED, timestamp(DEADLINE), [], track='P', unavailable=True)
    late = [{'begin': dict(started_utc='2026-12-17T09:30:00.000001+00:00')}]
    with pytest.raises(ValueError, match='late tranche'):
        process(frame, ADJUSTED, timestamp(DEADLINE) + 1, late, track='P')
