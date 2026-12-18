"""Usage: PYTHONPATH=tools python3 -B -m pytest -q tools/eval10"""

from types import SimpleNamespace

import pytest

from eval10 import audit, gate, panel, release, report, score, strata, timed
from perfwave9 import worker
from perfwave9.trace import decode, validate_gate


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
    fallback = release.native_fallback(frame, text)
    assert len(fallback) == 50 and all(row['id'] in fallback for row in frame['rows'] if row['cell']['batch'] > 1)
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


@pytest.mark.parametrize('group,method,seed', [('E', 'F2+GA3', 10030), ('F', 'F2+M', 10031)])
def test_refill_secondary_only_pairs_against_f2(group, method, seed):
    rows = [dict(predicted_pct={method: -4, 'F2': 0, 'F0': -4}, observed=-4) for _ in range(5)]
    result = score.held_test(rows, group, secondary=True)
    assert result['contrast'] == method + ' minus F2' and result['seed'] == seed
    assert result['draws'] == 10000 and result['upper_below_zero']
    assert result['interval95'] == pytest.approx([score.log_ratio(-4)] * 2)
    assert score.held_test([], group, secondary=True)['upper_below_zero'] is None
    assert not score.held_test(rows, group)['upper_below_zero']
    rows[0]['observed'] = 0
    assert not score.held_test(rows[:1], group, secondary=True)['upper_below_zero']


def test_earliest_clock_bound_must_follow_publication():
    stamp = '2026-12-17T16:00:00-08:00'
    pushed = audit.stamp(stamp)
    release = {'pushed': stamp, 'verified_at': stamp}
    sample = {'clock_bracket_s': [pushed + 1, pushed - 52, pushed + 2]}
    batches = {'first': {'started': '2026-12-17T15:59:08-08:00'}}
    assert audit.chronology(release, sample, batches)
    batches['first']['started'] = '2026-12-17T15:59:07-08:00'
    with pytest.raises(ValueError, match='publication'):
        audit.chronology(release, sample, batches)


def test_cycle_projection_checks_estimator_and_refill():
    row = dict(tiles=305, natural=1, parts=2)
    cycles = dict(S=[100] * 7, T=[125] * 6 + [2225])
    prices = [25] * 6 + [2125, 0]
    release.check_cycles(row, cycles, prices, 2, 1)
    with pytest.raises(ValueError, match='after / before'):
        release.check_cycles(row, cycles, [-20, *prices[1:]], 2, 1)
    with pytest.raises(ValueError, match='refill'):
        release.check_cycles(row, cycles, prices, 3, 1)
    with pytest.raises(ValueError, match='price vector'):
        release.check_cycles(row, cycles, prices[:-1], 2, 1)
    cycles['S'][4] = 101
    with pytest.raises(ValueError, match='native post'):
        release.check_cycles(row, cycles, prices, 2, 1, native=True)


def test_publication_needs_a_push_not_just_a_local_reference(monkeypatch):
    pin = 'a' * 40

    def git(action, *args):
        if action == 'ls-remote':
            return pin + ' refs/heads/pt/codex-ga3-10'
        if action == 'reflog':
            return pin + ' refs/remotes/' + timed.PEER + '@{2026-12-17T16:00:00-08:00} fetch: fast-forward'
        return pin

    monkeypatch.setattr(release, 'git', git)
    with pytest.raises(ValueError, match='push event'):
        release.publication(timed.PEER, pin)


def test_components_bind_service_to_cycles_and_packets():
    launches = [dict(sha='main', groups=64), dict(sha='helper')]
    bill = dict(packet_sha256=['main', 'helper'], pressure=1.5, refill=dict(total=145, groups=64),
                f1=dict(original=120, old=10, new=20, total=130), f2=dict(original=130, old=10, new=20, total=140))
    values = [300, 150, 120, 130, 130, 140, 145]
    release.check_bill(bill, launches, values)
    with pytest.raises(ValueError, match='unbound ladder'):
        release.check_bill(bill, launches[:1], values)
    bill['f1']['new'] = 21
    with pytest.raises(ValueError, match='not nested'):
        release.check_bill(bill, launches, values)
    bill['f1']['old'] = 11
    with pytest.raises(ValueError, match='service changed'):
        release.check_bill(bill, launches, values)


def test_credit_may_vary_but_inline_winner_service_may_not():
    def charge(original, old):
        return dict(original=original, old=old, new=12, total=original - old + 12, epilogue=20, store_floor=0,
                    sync=1, reads=8, adds=3, final_store=3)

    launches = [dict(sha='main', groups=64)]
    bill = dict(packet_sha256=['main'], pressure=1.5, refill=dict(total=156, groups=64),
                f1=charge(120, 10), f2=charge(130, 11))
    values = [300, 150, 120, 130, 122, 131, 156]
    release.check_bill(bill, launches, values, inline=True)
    bill['f2']['sync'] = 4
    with pytest.raises(ValueError, match='inline service'):
        release.check_bill(bill, launches, values, inline=True)
    bill['f2']['reads'] = 5
    with pytest.raises(ValueError, match='service changed'):
        release.check_bill(bill, launches, values, inline=True)


def test_reference_checks_git_blobs_not_only_manifest_fields(monkeypatch):
    inherited = release.parse(release.verified('graph/busyrate9/held-c.json', '1d39f7aea2a'))
    release.reference_files('117f0c31d76', inherited)
    blob = timed.blob
    monkeypatch.setattr(timed, 'blob', lambda pin, name: b'changed' if name.endswith('/held.py') else blob(pin, name))
    with pytest.raises(ValueError, match='reference drift: tools/busyrate9/held.py'):
        release.reference_files('117f0c31d76', inherited)


def test_ranking_filter_refusal_is_not_an_imputed_tie_or_a_dropped_body():
    assert release.stock_refusals(panel.plan('E')) == []
    assert release.stock_refusals(panel.plan('F')) == [release.CONDITIONAL]
    rows = [dict(case=case, observed=4, resolved=True, between_pp=1, floor_pp=1,
                 conditional_after_stock_refusal=bool(index), predicted_pct={'stock': -3 if index else 4})
            for index, case in enumerate(('normal', 'conditional'))]
    result = score.describe(rows, ['stock'], stock_coverage=True)
    assert result['n'] == 2 and result['methods']['stock']['gains']['losses'] == 1
    assert result['stock_only']['refused'] == ['conditional'] and result['stock_only']['n'] == 1
    assert result['stock_only']['hits'] == 1 and not result['stock_only']['gains']['calls']


def test_conditional_requires_both_refusals_and_the_same_build(monkeypatch):
    monkeypatch.setattr(timed, 'blob', lambda pin, name: b'extension')
    hashes = {'conditional.cpp': 'source', 'gemm_extensions.cpp': release.sha(b'extension'),
              'liborigami.a': 'native', 'libnanobind-static-abi3.a': 'binding', '_dispatched.so': 'a' * 64}
    refusal = dict(S='DBL_MAX', T='DBL_MAX')
    item = dict(conditional=True, stock_refusal=refusal, stock_flags={arm: ['DBL_MAX'] for arm in 'ST'},
                flags={arm: ['conditional_after_rank'] for arm in 'ST'})
    held = dict(rows={'batch': item}, strict_stock_bodies=0, stock_refusals={'batch': refusal},
                rate=dict(revision='pinned'), native=hashes, adapter=hashes)
    bills = {'batch': {arm: dict(conditional=hashes.copy(), stock_refusal='DBL_MAX') for arm in 'ST'}}
    release.check_refusals(held, bills, ['batch'])
    with pytest.raises(ValueError, match='stock coverage'):
        release.check_refusals(held, bills, [])
    bills['batch']['T']['conditional']['_dispatched.so'] = 'b' * 64
    with pytest.raises(ValueError, match='conditional binary'):
        release.check_refusals(held, bills, ['batch'])
    del bills['batch']['T']['stock_refusal']
    with pytest.raises(ValueError, match='conditional flags'):
        release.check_refusals(held, bills, ['batch'])


def test_replica_must_wait_even_for_non_replicating_gpu(tmp_path):
    def instant(number):
        return f'2026-12-17T16:00:{number:02}-08:00'

    batches, entries = {}, []
    worker.write(tmp_path / 'release.json', dict(started=instant(2)))
    for gpu in gate.GPUS:
        entries.extend(dict(gpu=str(gpu), time=instant(tick), started=instant(0)) for tick in (0, 20))
        worker.write(tmp_path / f'ready{gpu}.json', dict(ready=instant(1)))
        worker.write(tmp_path / f'primary{gpu}.json', dict(gpu=gpu, finished=instant(6 + gpu)))
        worker.write(tmp_path / f'exit{gpu}.json', dict(started=instant(3), finished=instant(19), batches=1 + (gpu == 0)))
        batches[f'gpu{gpu}-0000'] = dict(started=instant(4), finished=instant(5), replicate=False)
    batches['gpu0-0001'] = dict(started=instant(14), finished=instant(15), replicate=True)
    assert audit.barriers(tmp_path, batches, entries) == 1
    batches['gpu0-0001']['started'] = instant(12)
    with pytest.raises(ValueError, match='before all primary'):
        audit.barriers(tmp_path, batches, entries)


def test_reproducible_fingerprint_drift_quarantines_entire_panel():
    def result(batch, checksum):
        gates = {'S': [[8, 1]] * 4, 'T': [[8, 2]] * 3}
        gates['T'].append(validate_gate(f'GATE T 3 8 {checksum} 8 {checksum} 1', 'T', 3, 3))
        return dict(gates=gates, batch=batch, failed=[])

    blind = dict(rows={'case': result('blind', 7)})
    run = dict(rows={'case': result('first', 7)}, replicates={'case': result('second', 7)},
               batches=dict(first=dict(replicate=False), second=dict(replicate=True)), gate_fingerprint_changes=[])
    report.check_gates(run, blind)
    run['replicates']['case'] = result('second', 8)
    with pytest.raises(ValueError, match='replicates fingerprint'):
        report.check_gates(run, blind)
    run['rows']['case'] = result('first', 8)
    with pytest.raises(ValueError, match='rows fingerprint'):
        report.check_gates(run, blind)
