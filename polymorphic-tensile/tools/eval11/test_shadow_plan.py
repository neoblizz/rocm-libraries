"""Usage: PYTHONPATH=tools python3 -B -m pytest -q tools/eval11/test_shadow_plan.py"""

from types import SimpleNamespace

import pytest

from eval11 import shadow, shadow_plan
from graph_origami.evidence import encode, sha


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
