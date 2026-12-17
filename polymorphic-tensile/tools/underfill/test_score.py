"""Usage: PYTHONPATH=tools python3 -B -m pytest -q tools/underfill/test_score.py. Synthetic measurements only."""

from copy import deepcopy
from math import log
from statistics import median
from types import SimpleNamespace

import numpy as np
import pytest

from graph_origami.evidence import encode
from splitcost.trace import Transcript
from underfill.arms import arm, paired_errors
from underfill.cap import PRIMARY
from underfill.design import UNCAPPED
from underfill.movement import movement
from underfill.observations import predictions, probe_ratios
from underfill.panel import eligible
from underfill.protocol import BOUNDS, PRIOR
from underfill.protocol import locked_plan, selection
from underfill.score import add_pairs, add_probe, summarize
from underfill.statistics import DRAWS, SEED, Clusters, accuracy, endpoint_summary
from underfill.test_protocol import samples
from underfill.trace import roles, verify_time


def make_summary(frame, stage):
    records = {}
    for case, rows, _, gates in selection(frame, stage, PRIMARY):
        stream = Transcript(samples(frame, rows))
        records[case] = verify_time(stream, frame, roles(rows)) | dict(device=gates[rows[0]['id']]['device'])
        stream.finish()
    return dict(arch=PRIMARY, stage=stage, passed=records, refused={})


@pytest.fixture(scope='module')
def primary():
    frame = locked_plan()
    return frame, predictions(frame, PRIMARY)['rows'], make_summary(frame, 'probe'), make_summary(frame, 'panel')


def test_same_block_ratio_not_ratio_of_medians():
    levels = [4, 4, 4, 4, 8, 8, 8]
    controls = [1, 1, 1, 4, 4, 4, 4]
    observations = [[[level, level]] * 6 + [[control, control]] for level, control in zip(levels, controls)]
    result = probe_ratios(observations, 0)
    assert result['observed_ratio'] == 2 != median(levels) / median(controls)
    assert result['noise_sd_pp'] > 0 and result['mirror_pp'] == 0
    with pytest.raises(ValueError):
        probe_ratios(observations[:-1], 0)


def test_conditional_freeze_guard():
    synthetic = dict(arch='gfx1201', data='probe only', stop=[], prior_sha256=PRIOR, bounds_sha256=BOUNDS,
                     support=dict(bodies=6, shapes=4, points=72, series=12), domain=[30., 100.], service=40.,
                     median_inverse_interval=[40., 45.], uncapped_loss=.2, held_out_loss=.1)
    assert eligible(synthetic) == 40.
    for change in (dict(stop=['no-held-out-shrinkage']), dict(arch='gfx942'), dict(data='panel'),
                   dict(held_out_loss=.2), dict(median_inverse_interval=[40., 100.]),
                   dict(service=30., median_inverse_interval=[30., 32.]), dict(service=None)):
        with pytest.raises(ValueError):
            eligible(synthetic | change)


def test_local_movement_is_a_common_service_contrast():
    def curve(fair, slope):
        return SimpleNamespace(share=1., peak=3., fair=fair, fastest=fair - 2 * slope,
                               item={'activity': {}}, price=lambda service: fair - slope * (service - 1))

    def contrast(base, split, ceiling):
        bounds = [dict(fair_cycles=arm.fair, peak_cycles=arm.fastest, activity={}) for arm in (base, split)]
        limits = dict(arms=bounds, common_max_abs_log=[0., ceiling])
        return movement([base, split], limits, [1., 3.], 2.)

    left, right = curve(100., 1.), curve(200., 2.)
    equal = contrast(left, right, 0.)
    assert equal['base_abs_log'] == pytest.approx(-log(.99))
    assert equal['pair_signed_log'] == 0.
    fixed = curve(200., 0.)
    assert contrast(left, fixed, .1)['pair_signed_log'] == pytest.approx(-log(.99))
    assert contrast(fixed, left, .1)['pair_signed_log'] == pytest.approx(log(.99))
    with pytest.raises(ValueError, match='common-service bound'):
        contrast(left, fixed, .001)


def test_busy_identity_and_invalid_scope(primary):
    _, rows, _, pairs = primary
    item = next(row for row in rows if row['role'] == 'panel')
    sample = deepcopy(pairs['passed'][item['id']])
    direct = arm(sample, 0, item['before'])
    for block, observations in zip(sample['blocks'], sample['busy'], strict=True):
        block[1] = [25., 35.]
        observations[1][1] = dict(cycles=16000, ns=10000)
    result = arm(sample, 1, item['after'])
    assert result['identified'] and result['busy_cycles']['median'] == 36000
    assert result['busy_per_event_ns']['median'] == pytest.approx(1.44)
    assert result['busy_per_counter_ns']['median'] == pytest.approx(1.8)
    assert result['counter_over_event']['median'] == pytest.approx(.8)
    assert result['observed_us'] == 30 and len(result['parts']) == 2
    for observations in sample['busy']:
        observations[1][1]['ns'] = 40000
    invalid = arm(sample, 1, item['after'])
    assert invalid['invalid'] == ['dispatch-1-busy-per-counter-ns']
    assert invalid['models'][UNCAPPED]['pred_over_busy'] is None
    assert invalid['models'][UNCAPPED]['pred_over_event'] == result['models'][UNCAPPED]['pred_over_event']
    assert paired_errors(direct, invalid)[UNCAPPED]['busy'] is None
    sample['busy'][0][1].pop()
    with pytest.raises(ValueError):
        arm(sample, 1, item['after'])


def test_limits_use_block_medians(primary):
    _, rows, _, pairs = primary
    item = next(row for row in rows if row['role'] == 'panel')
    record = deepcopy(pairs['passed'][item['id']])
    for block in record['blocks'][:3]:
        block[0][0] = 1000.
    assert arm(record, 0, item['before'])['identified']
    for block in record['blocks'][:5]:
        block[0][0] = 1000.
    assert arm(record, 0, item['before'])['invalid'] == ['busy-per-event-ns']


def test_one_failed_helper_precludes_full_cycle_contrast(primary):
    frame, predictions, _, pairs = primary
    case = next(row['id'] for row in predictions if row['stratum'] == 'bridge2')
    evidence = deepcopy(pairs)
    for block in evidence['passed'][case]['busy']:
        block[1][1]['ns'] = 1
    complete = deepcopy(predictions)
    add_pairs(frame, complete, PRIMARY, evidence)
    result = endpoint_summary([row for row in complete if row['stratum'] == 'bridge2'])
    assert result['base_arm']['identified'] == 12 and result['split_arm']['identified'] == 11
    assert result['time']['pairs'] == 12 and result['time']['complete']
    assert result['busy']['pairs'] == 11 and not result['busy']['complete']
    assert result['busy']['models'][UNCAPPED]['larger_error'] == 'not identified'


def test_paired_bootstrap_after_aggregation():
    rows = []
    for index, (actual, forecast) in enumerate(((10, 10), (20, 5), (30, -7), (70, 12), (60, 10))):
        uid = str(min(index, 2))
        rows.append(dict(id=str(index), uid=uid, index=int(uid), body=uid, symbol=uid, arch=PRIMARY,
                         measured_delta_pct=actual, predicted_delta_pct={'stock': 0, UNCAPPED: forecast, 'zero': 0},
                         floor=1., noise_sd_pp=.2))
    result = accuracy(rows)['models'][UNCAPPED]['vs_zero']
    draws = np.random.default_rng(SEED).integers(3, size=(DRAWS, 3))
    target = np.log1p(np.array([10., 20., 30., 70., 60.]) / 100)
    prediction = np.log1p(np.array([10., 5., -7., 12., 10.]) / 100)
    def aggregate(values):
        grouped = np.r_[values[:2], np.median(values[2:])]
        return np.median(grouped), np.median(grouped[draws], axis=1)
    treated, boot = aggregate(abs(prediction - target))
    zero, control = aggregate(target)
    assert result['estimate'] == pytest.approx(treated - zero)
    assert result['ci95'] == pytest.approx(np.percentile(boot - control, [2.5, 97.5]))
    assert accuracy(rows[::-1]) == accuracy(rows)
    with pytest.raises(ValueError):
        Clusters(rows + rows[:1])


def test_primary_dry_run_and_bad_pair(primary):
    frame, predictions, probes, pairs = primary
    rows = deepcopy(predictions)
    add_probe(frame, rows, probes)
    add_pairs(frame, rows, PRIMARY, pairs)
    report = summarize(rows, PRIMARY)
    assert report['H1'] is None and report['H2'] is None
    assert report['panel']['all']['endpoints']['busy']['pairs'] == 36
    assert report['probe']['all']['identified'] == 84
    assert report['panel']['multiwave_within_slots']['accuracy']['observed'] == 17
    assert encode(report)
    with pytest.raises(ValueError):
        add_pairs(frame, deepcopy(predictions), PRIMARY, pairs | dict(passed={}))
    bad = deepcopy(predictions)
    next(row for row in bad if row['role'] == 'panel')['index'] = 999
    with pytest.raises(ValueError):
        add_pairs(frame, bad, PRIMARY, pairs)
