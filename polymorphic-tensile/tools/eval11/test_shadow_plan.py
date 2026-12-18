"""Usage: PYTHONPATH=tools python3 -B -m pytest -q tools/eval11/test_shadow_plan.py"""

from types import SimpleNamespace

import pytest

from eval11 import shadow, shadow_plan
from graph_origami.evidence import ROOT, encode, parse, sha


@pytest.fixture
def sample(monkeypatch):
    monkeypatch.setattr(shadow, 'wire', lambda: SimpleNamespace(replay=lambda *args: None))
    device = dict(arch='gfx1201', gpu='AMD Radeon RX 9070 XT', wgp=32, driver=1, runtime=1, clock_khz=2520000)
    job = dict(id='test')
    row = dict(device, id='test', phase='gate', rc=0, start_ns=2, end_ns=3, start_free_bytes=4 << 30,
               command_sha256=sha(encode(job)), header='receipt')
    return dict(rows=[row], jobs=[job], cases={'test': {}}, proofs={'test': {}}, phase='gate', headers={},
                device=device, previous=1)


@pytest.mark.parametrize('change', [dict(id='other'), dict(phase='repeat'), dict(rc=1), dict(start_ns=1),
                                    dict(end_ns=2), dict(command_sha256='x'), dict(start_free_bytes=(4 << 30) - 1),
                                    dict(wgp=64), dict(gpu='other'), dict(driver=2)])
def test_refuse_shadow_process_drift(sample, change):
    sample['rows'][0].update(change)
    with pytest.raises(ValueError):
        shadow_plan.verify_rows(**sample)


def test_shadow_must_preserve_complete_gate_and_visit_it_once(sample):
    assert shadow_plan.verify_rows(**sample) == 3
    with pytest.raises(ValueError, match='duplicate'):
        shadow_plan.verify_rows(**sample)
    sample['phase'] = sample['rows'][0]['phase'] = 'first'
    assert shadow_plan.verify_rows(**sample) == 3
    sample['rows'][0]['header'] = 'different'
    with pytest.raises(ValueError, match='binding'):
        shadow_plan.verify_rows(**sample)
    sample['rows'].clear()
    with pytest.raises(ValueError, match='incomplete'):
        shadow_plan.verify_rows(**sample)


@pytest.mark.parametrize('change', [dict(median_abs_log=[0, .010001]), dict(median_abs_log=[0]),
                                    dict(median_block_sample_sd=[.020001, 0]), dict(median_abs_paired_gap=.020001),
                                    dict(signed_median_gap=.020001), dict(endpoint_vetoes=['G/N']),
                                    dict(numerical_gate=False)])
def test_d25_all_limits_inclusive_but_joint(change):
    rule = parse((ROOT / 'graph/eval11/w-qualification.json').read_bytes())
    boundary = dict(median_abs_log=[.01, .01], median_block_sample_sd=[.02, .02], median_abs_paired_gap=.02,
                    signed_median_gap=.02, endpoint_vetoes=[], numerical_gate=True)
    shadow_plan.clearance(boundary, rule)
    with pytest.raises(ValueError, match='D25'):
        shadow_plan.clearance(dict(boundary, **change), rule)
