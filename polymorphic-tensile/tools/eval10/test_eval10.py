"""Usage: PYTHONPATH=tools python3 -B -m pytest -q tools/eval10"""

from types import SimpleNamespace

import pytest

from eval10 import gate, panel, score, strata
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


def test_pair_order_and_real_between_run_floor():
    samples = [100, 120, 120, 100, 120, 100, 100, 120] * 4
    stats = score.measure([samples, samples])
    assert stats['observed'] == pytest.approx(20)
    assert stats['sd_pp'] == stats['floor'] == 0
    with pytest.raises(ValueError, match='independent'):
        score.resolve('self', stats, None, {'self': 0.9})
    result = score.resolve('self', stats, None, {'self': 0.9, 'other': score.log_ratio(2)})
    assert result['between_pp'] == pytest.approx(2)
    assert result['floor_pp'] == pytest.approx(2.4)
    assert result['resolved'] and not result['confirmed']


def test_strict_floor_and_two_run_boundary():
    def accepted(cost, repeat=None, mirror=0):
        return score.resolve('case', dict(floor=mirror, observed=cost), repeat, {'other': 0})['resolved']

    assert accepted(3) and accepted(-3)
    assert not accepted(3, mirror=3)
    assert not accepted(-2.99)
    assert not accepted(-2.99, dict(observed=4, floor=0))
    assert not accepted(2.99, dict(observed=1.9, floor=1.9))
    assert accepted(2.99, dict(observed=1.91, floor=1.9))
    assert not accepted(2.99, dict(observed=1.91, floor=1.9), 3)


def test_precision_includes_every_gain_and_gate_is_local():
    rows = [dict(case=str(index), observed=-4 if index < 16 else 5, resolved=index < 18, between_pp=1,
                 predicted_pct={'method': -2 if index == 0 else -2.1, 'zero': 0}) for index in range(20)]
    result = score.audit_method(rows, 'method', True)
    assert result['sign_accuracy'] == 16 / 18
    assert result['gains'] == dict(calls=20, wins=16, losses=2, unresolved=2, precision=.8)
    assert result['above_two_floors']['calls'] == 19
    assert result['s94']['passed'] and result['s94']['qualified'] == [str(index) for index in range(1, 20)]
    assert not score.audit_method(rows, 'method', False)['s94']['passed']
    assert not score.audit_method(rows[:-1], 'method', True)['s94']['passed']
    assert score.audit_method(rows, 'zero', True)['gains']['precision'] is None
    assert score.audit_method(rows, 'zero', True)['hits'] == 0
    assert not score.audit_method([], 'method', True)['s94']['passed']
    rows[1]['resolved'] = False
    assert not score.audit_method(rows, 'method', True)['s94']['passed']


def test_exposed_replay_uses_plan_order_not_replicas():
    report = score.calibration()
    assert report['exposed'] and report['noise']['replicated'] == 52
    assert report['inference']['n'] == 512 and not report['inference']['upper_below_zero']
    assert report['inference']['interval95'] == pytest.approx([-.07078024019, .00616581745])
    assert not any(item['s94']['passed'] for cell in report['cells'].values() for item in cell['methods'].values())
