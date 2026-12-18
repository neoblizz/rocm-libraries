"""Usage: PYTHONPATH=tools python3 -B -m pytest -q tools/burst11/test_panel.py (offline)."""

import base64
import json

import pytest

from receipts import sha
from w_images import WIDTH, digest, overlay
from w_panel import barrier, chunks
from w_register import idle_refusal


def test_idle_refusal_only_before_dispatch(tmp_path):
    plan = dict(worker_sha256=sha(b'worker'), binding=dict(node_sha256=sha(b'fixed')))
    record = dict(id='812', node_sha256=plan['binding']['node_sha256'], worker=plan['worker_sha256'],
                  idle=False, cpu_only=False, device='gfx1201')
    for name in ('use', 'pids', 'tools', 'batch.sh', 'freeze.json', 'prior.json', 'orchestration/bin/ptq'):
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.touch()
    for name, text in [('node', 'fixed\n'), ('worker.py', 'worker'), ('id', '812'), ('started', '812'),
                       ('result', '1\n'), ('job.log', 'busy, missing telemetry or wrong device\n')]:
        (tmp_path / name).write_text(text)
    receipt = tmp_path / 'receipt.json'
    for change in [dict(command_sha256='probe'), dict(returncode=1), dict(id='813'), dict(idle=True), dict(binding={})]:
        receipt.write_text(json.dumps(dict(record, **change)))
        with pytest.raises(ValueError, match='pre-payload'):
            idle_refusal(tmp_path, plan)
    receipt.write_text(json.dumps(record))
    assert idle_refusal(tmp_path, plan) == '812'
    (tmp_path / 'preflight.json').touch()
    with pytest.raises(ValueError, match='possible dispatch'):
        idle_refusal(tmp_path, plan)


def test_reconstruct():
    raw = bytes(WIDTH * 2 + 1)
    window = b'w' * WIDTH
    replacement = base64.b64encode(window).decode()
    desired = window + b'\0' + window
    sites = [[0, replacement], [WIDTH + 1, replacement]]
    item = dict(bytes=len(raw), sites=2, native=digest(raw), shadow=digest(desired), patches=sites)
    assert overlay(raw, item) == desired
    for change in (dict(native=digest(desired)), dict(shadow=digest(raw)), dict(patches=sites[:1]),
                   dict(patches=[sites[0], sites[0]]), dict(patches=[sites[0], [WIDTH + 2, replacement]]),
                   dict(patches=[[0, ''], sites[1]])):
        with pytest.raises(ValueError):
            overlay(raw, dict(item, **change))


def test_waves():
    cases = [f'w11-{index:016x}' for index in range(96)]
    for kind, waves in [('gate', ['gate']), ('timed', ['first', 'repeat'])]:
        batches = list(chunks(cases, kind))
        assert len(batches) == 4 * len(waves)
        assert [(argv[-2], case) for _, argv, group in batches for case in group] == [
            (phase, case) for phase in waves for case in cases]
        assert all(tag == 'wh-' + '-'.join(argv[-2:]) for tag, argv, group in batches)
    for wrong in [cases[1:], [*cases[1:], cases[1]], [*cases[1:], '../escape']]:
        with pytest.raises(ValueError):
            list(chunks(wrong, 'gate'))


def test_prior_wave(tmp_path):
    job = tmp_path / 'wh-first-04'
    job.mkdir()
    frozen = b'fixed'
    (job / 'freeze.json').write_bytes(frozen)
    (job / 'receipt.json').write_text('{"returncode": 0}')
    (job / 'result').write_text('0\n')
    barrier(tmp_path, [job.name], digest(frozen))
    with pytest.raises(ValueError):
        barrier(tmp_path, [job.name], digest(b'new'))
    (job / 'result').write_text('124\n')
    with pytest.raises(ValueError):
        barrier(tmp_path, [job.name], digest(frozen))
