"""Usage: PYTHONPATH=tools python3 -B -m pytest -q tools/eval10"""

from types import SimpleNamespace

import pytest

from eval10 import gate, panel, strata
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
    with pytest.raises(ValueError, match='not all GPUs'):
        gate.barrier(tmp_path, 0)


def test_strata_disjoint_and_exact():
    frame = gate.read(strata.REGISTRATION)
    rows = frame['rows']
    previous = panel.plan()['rows'] + [row for group in ('AB', 'C', 'D')
                                       for row in gate.read(panel.PATH.with_name(
                                           ('plan' if group == 'AB' else group.lower() + '-plan') + '.json'))['rows']]
    for field in strata.IDENTITY:
        keys = {strata.token(row, field) for row in rows}
        assert len(keys) == 132 and keys.isdisjoint(strata.token(row, field) for row in previous)
    assert [frame['supply'][group]['selected'] for group in ('batch/g1', 'batch/g>1', 'large/g1', 'large/g>1')] == [
        20, 0, 91, 21]
    for row in rows:
        shape = [row['cell'][key] for key in ('M', 'N', 'batch', 'K')]
        assert strata.stratum(shape) == row['stratum']
        blocked = {'problem': set(), 'macro': set() if row['novel_macro'] else {row['macro']}}
        assert strata.candidate(shape, frame['kernels'][row['uid']], blocked) == ('eligible', row)


def test_match_finds_augmenting_path_before_tiebreaks():
    def edge(body, problem, suffix):
        return dict(body=body, uid='0u' + body, symbol=body, problem=problem, id=suffix,
                    stratum='large', natural=1)

    options = [edge('A', 'a', 'ffff'), edge('A', 'b', '0002'), edge('B', 'a', '0001')]
    assert strata.match(options) == strata.match(options[::-1]) == options[:0:-1]
    with pytest.raises(ValueError, match='ambiguous symbol'):
        strata.match([*options, dict(options[2], symbol='A')])


def test_strided_packet_chain():
    frame = panel.plan('F')
    text = (panel.OUT / 'f-packets.tsv').read_text()
    manifest = gate.files('F')[0]
    data = gate.read(manifest)
    assert gate.digest(manifest) == gate.PANELS['F'][0]
    assert panel.replicas(frame['rows'][::-1], 'F') == data['replicate']
    assert len(data['replicate']) == 15
    assert panel.sha(text.encode()) == data['build']['packets_sha256']
    assert panel.sha(panel.pack_input(frame)) == data['build']['input_sha256']
    packets = panel.bind(frame, text, resolve=panel.strict)
    for row in frame['rows']:
        case = row['id']
        raw = data['jobs'][case]['command']
        assert panel.command(row, packets[case], ['ST'], strided=True) == raw
        assert int(raw.split()[4]) == row['cell']['batch']
        identity, arms, pairs = decode(raw)
        assert identity == case and set(arms) == {'S', 'T'} and pairs == ['ST']
        assert sorted(len(value[2]) for value in arms.values()) == [1, 2]
    with pytest.raises(ValueError, match='batch count'):
        list(panel.inputs(frame, resolve=panel.strict))
    frame['rows'][0]['cell']['batch'] -= 1
    with pytest.raises(ValueError, match='wrong launch'):
        panel.bind(frame, text, resolve=panel.strict)
