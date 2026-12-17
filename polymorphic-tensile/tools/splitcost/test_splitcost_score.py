"""Usage: PYTHONPATH=tools python3 -B -m pytest -q tools/splitcost/test_splitcost_score.py."""

import pytest

from graph_origami.evidence import sha
from splitcost.protocol import OUT, PLAN, gates, read, stage_frame
from splitcost.report import cell, cuts
from splitcost.score import host_pacing, join


@pytest.fixture
def inputs():
    freeze = read(OUT / 'test-freeze.json')
    artificial = {case: dict(blocks=[[[10., 10.], [12., 12.]]] * 8, host_slots=[1.] * 32,
                             attempt_sha256=sha(case.encode())) for case in freeze['forecasts']}
    receipts = dict(stage='test', role='test', plan_sha256=PLAN, passed=artificial, refused={})
    return stage_frame('test'), gates('test'), freeze, receipts


def test_exhaustive_decisions(inputs):
    frame, gate, freeze, receipts = inputs
    case, _ = receipts['passed'].popitem()
    with pytest.raises(ValueError, match='timed decision'):
        join(*inputs)
    receipts['refused'][case] = 'post-dispatch-interference'
    result = join(*inputs)
    assert [row['id'] for row in result] == [row['id'] for row in frame['rows']]
    for row in result:
        key = row['id']
        if key in receipts['refused']:
            assert row['refused_at'] == 'timing' and 'observed' not in row and row['prices'] is not None
        elif key in freeze['refused']:
            assert row['refused_at'] == ('gate' if key in gate['refused'] else 'forecast')
            assert 'observed' not in row and row['prices'] is None
        else:
            assert row['observed'] == pytest.approx(20.) and row['floor'] == 0
    receipts['refused'][case] = 'unexpected'
    with pytest.raises(ValueError, match='timed decision'):
        join(*inputs)


def test_duplicate_attempt_or_wrong_path(inputs):
    *_, receipts = inputs
    first, second, *_ = receipts['passed'].values()
    first['attempt_sha256'] = second['attempt_sha256']
    with pytest.raises(ValueError, match='reused observation'):
        join(*inputs)
    receipts['stage'] = 'probe'
    with pytest.raises(ValueError, match='timed decision'):
        join(*inputs)


def test_incomplete_blocks(inputs):
    *_, receipts = inputs
    next(iter(receipts['passed'].values()))['blocks'].pop()
    with pytest.raises(ValueError):
        join(*inputs)


def test_probe_slot_pairing():
    probe = read(OUT / 'probe.json')
    for arch, count, peak in [('gfx942', 720, .998532), ('gfx1201', 576, .291381)]:
        sample = host_pacing(arch, probe)
        assert sample['slots'] == count and sample['maximum'] == pytest.approx(peak, abs=1.e-6)


def test_report_groups():
    row = dict(exact=False, stratum='long4', layout='NN', extrapolated=True)
    assert cuts(row) == ('transfer', 'long4', 'NN', 'extrapolated')
    assert cuts(row | dict(exact=True, stratum='exact')) == ('exact',)
    assert cell(dict(estimate=None, ci95=None)) == '—'
    assert cell(dict(estimate=0., ci95=[-.81, .013])) == '0.000 [-0.810, 0.013]'
