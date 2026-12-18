"""Usage: PYTHONPATH=tools python3 -B -m pytest -q tools/eval11/test_local_run.py"""

import subprocess
from types import SimpleNamespace

import pytest

from eval11 import final_repeat, g1, local_run, recovery
from graph_origami.evidence import parse, sha
from perfwave9.panel import compact


def test_gf_repeats_all_and_only_after_first_pass():
    config = dict(jobs={'beta': {}, 'alpha': {}}, replicate=['alpha', 'beta'])
    order = [('first', 'alpha'), ('first', 'beta'), ('repeat', 'alpha'), ('repeat', 'beta')]
    assert local_run.order(config, 'measure') == order
    assert local_run.order(config, 'gate') == [('gate', 'alpha'), ('gate', 'beta')]
    records = [dict(phase='first', case='alpha')]
    chunk = dict(phase='first', count=1, offset=0, receipts_sha256=sha(compact(records[0])))
    assert local_run.prefix(config, 'measure', records, [chunk]) == order[1:]
    with pytest.raises(ValueError, match='unlogged'):
        local_run.prefix(config, 'measure', records, [])
    with pytest.raises(ValueError, match='non-prefix'):
        local_run.prefix(config, 'measure', records + [dict(phase='repeat', case='alpha')], [chunk])
    with pytest.raises(ValueError, match='unsealed'):
        local_run.prefix(config, 'measure', records, [dict(chunk, receipts_sha256='wrong')])
    with pytest.raises(ValueError, match='every replica'):
        local_run.order(dict(config, replicate=['alpha']), 'measure')


def test_gf_clone_and_exact_must_match_even_if_individual_gates_pass(monkeypatch):
    gates = {arm: [[8, number] for number in range(4)] for arm in 'STU'}
    result = dict(gates=gates, failed=[], pairs={})
    monkeypatch.setattr(g1.trace, 'validate', lambda *args: result)
    raw = ('DEVICE ' + ' '.join(g1.DEVICE) + '\nSTDERR\n').encode()
    gates['T'][3][1] += 1
    assert g1.receive({}, raw, False)['gates'] == gates
    for arm, slot in [('T', 0), ('U', 3)]:
        gates[arm][slot][1] += 1
        with pytest.raises(ValueError, match='invalid exact'):
            g1.receive({}, raw, False)
        gates[arm][slot][1] -= 1
    with pytest.raises(ValueError, match='workstation'):
        g1.receive({}, raw.replace(b' 32 ', b' 64 '), False)
    with pytest.raises(ValueError, match='invalid exact'):
        g1.receive({}, raw, True)


def test_gf_stop_marker_blocks_before_lock_or_gpu(tmp_path, monkeypatch):
    monkeypatch.setattr(local_run, 'STOP', tmp_path)
    with pytest.raises(ValueError, match='stopped'):
        local_run.main('measure')


def test_gf_no_dispatch_without_lock(monkeypatch):
    monkeypatch.setattr(local_run.Path, 'iterdir', lambda directory: [])
    with pytest.raises(ValueError, match='GPU lock'):
        local_run.locked('gate', local_run.steering())


@pytest.mark.parametrize('reason', ('marker', 'disk'))
def test_gf_stops_in_flight_and_keeps_the_attempt(tmp_path, monkeypatch, reason):
    marker = tmp_path / 'stop'
    monkeypatch.setattr(local_run, 'STOP', marker)
    monkeypatch.setattr(local_run, 'folder', lambda mode: tmp_path)
    (tmp_path / 'raw').mkdir()

    class Probe:
        returncode = None

        def __enter__(self):
            return self

        def __exit__(self, *args):
            assert self.returncode == -9

        def communicate(self, payload=None, timeout=None):
            if timeout:
                if reason == 'marker':
                    marker.touch()
                else:
                    monkeypatch.setattr(local_run.shutil, 'disk_usage', lambda path: SimpleNamespace(free=2**30 - 1))
                raise subprocess.TimeoutExpired('probe', timeout)
            return b'interrupted', b''

        def kill(self):
            self.returncode = -9

    monkeypatch.setattr(subprocess, 'Popen', lambda *args, **kwargs: Probe())
    with pytest.raises(ValueError, match='no replacement'):
        local_run.dispatch('gate', 'gate', 'case', {'command': 'sample'}, None, None)
    assert (tmp_path / 'raw/gate-case').read_bytes().startswith(b'interrupted')
    assert parse((tmp_path / 'nonzero.json').read_bytes())['rc'] == -9


def test_final_prefix_never_reads_unsealed_tail(tmp_path):
    file = tmp_path / 'receipts'
    file.write_bytes(b'one\ntwo\nquarantine')
    assert final_repeat.prefix_bytes(file, 2) == b'one\ntwo\n'
    with pytest.raises(ValueError, match='truncated'):
        final_repeat.prefix_bytes(file, 3)


def test_final_continuation_is_one_use_and_outside_quarantine(tmp_path, monkeypatch):
    assert local_run.folder('measure') != final_repeat.OLD
    monkeypatch.setattr(final_repeat, 'RESUME', tmp_path / 'resolution.json')
    with pytest.raises(ValueError, match='already consumed'):
        final_repeat.prepare({}, {})


@pytest.mark.parametrize('tag', ['PACK', 'GATE', 'PAIR', 'SLOT', 'CALLS', 'END'])
def test_s15_never_quarantines_a_completed_gate_or_timing_even_with_matching_hashes(tag):
    first = f"DEVICE {' '.join(g1.DEVICE)}\nCASE test\n" + 'ARM\nPICK\nBIND\nSPACE\n' * 3
    stderr = b'No space left on device'
    data = first.encode() + b'\nSTDERR\n' + stderr
    pause = dict(case='test', failed_raw_sha256=sha(data), stderr_sha256=sha(stderr),
                 stdout_counts=dict(DEVICE=1, CASE=1, ARM=3, PICK=3, BIND=3, SPACE=3, SLOT=0))
    recovery.interrupted(data, pause)
    other = data.replace(b'\nSTDERR', tag.encode() + b'\n\nSTDERR')
    pause.update(failed_raw_sha256=sha(other))
    pause['stdout_counts'][tag] = 1
    with pytest.raises(ValueError, match='pre-timing'):
        recovery.interrupted(other, pause)


def test_d22_exact_bytes_not_rounded_gibibytes(monkeypatch):
    free = SimpleNamespace(free=4 * 2**30)
    monkeypatch.setattr(recovery.shutil, 'disk_usage', lambda path: free)
    recovery.headroom()
    free.free -= 1
    with pytest.raises(ValueError, match='D22'):
        recovery.headroom()
