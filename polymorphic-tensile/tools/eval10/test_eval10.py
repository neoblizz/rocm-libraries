"""Usage: PYTHONPATH=tools python3 -B -m pytest -q tools/eval10"""

from types import SimpleNamespace

import pytest

from eval10 import gate, panel
from perfwave9 import worker
from perfwave9.trace import decode


def test_frame_and_replicas():
    frame = panel.plan()
    data = gate.read(gate.JOBS)
    selected = data['replicate']
    assert gate.digest(gate.JOBS) == gate.HASH
    assert panel.replicas(frame['rows'][::-1]) == selected
    assert len(set(selected)) == 52
    assert {row['id'] for row in frame['rows']} == data['jobs'].keys()
    assert set(data['build']['releases']) == {job['release'] for job in data['jobs'].values()}
    assert panel.sha(panel.PACKETS.read_bytes()) == data['build']['packets_sha256']
    assert panel.sha(panel.pack_input(frame)) == data['build']['input_sha256']
    bound = panel.bind(frame, panel.PACKETS.read_text(), resolve=panel.strict)
    for row in frame['rows']:
        case = row['id']
        command = data['jobs'][case]['command']
        assert panel.command(row, bound[case], ['ST']) == command
        label, arms, pairs = decode(command)
        assert label == case and set(arms) == {'S', 'T'} and pairs == ['ST']
        assert all(mask == 3 for *_, mask in arms.values())


def test_packet_mutation_refused():
    raw = panel.PACKETS.read_text()
    header, rest = raw.split('\n', 1)
    broken = header[:-2] + 'ff\n' + rest
    with pytest.raises(ValueError, match='wrong launch'):
        panel.bind(panel.plan(), broken, resolve=panel.strict)


def test_blind_batch_never_times(monkeypatch, tmp_path):
    def run(argv, **kwargs):
        assert argv == ['probe', 'gate']
        assert 'PT_PERFWAVE_FROZEN' not in kwargs['env']
        return SimpleNamespace(stdout=b'CASE x\nEND x\n', stderr=b'', returncode=0)

    monkeypatch.setattr(worker.subprocess, 'run', run)
    monkeypatch.setattr(worker, 'utc', lambda: pytest.fail('blind batch read clock'))
    args = SimpleNamespace(timed=False, lane='e', folder=tmp_path)
    params = (args, {}, 'probe', {'x': {'command': 'gate test'}}, 0, 'release', ['x'], 0)
    assert not worker.batch(*params, blind=True)
    assert not {'started', 'finished'} & gate.read(tmp_path / 'gpu0-0000.json').keys()
    args.timed = True
    with pytest.raises(ValueError, match='cannot time'):
        worker.batch(*params, blind=True)


def test_all_locks_before_any_dispatch(tmp_path, monkeypatch):
    for gpu in range(1, 7):
        (tmp_path / f'ready{gpu}').touch()
    monkeypatch.setattr(gate.time, 'sleep', lambda delay: (tmp_path / 'abort').touch())
    with pytest.raises(ValueError, match='not all eight'):
        gate.barrier(tmp_path, 0)
