"""Usage: PYTHONPATH=tools python3 -B -m pytest -q tools/perfwave9  # CPU; no private data or remote calls"""

from collections import Counter
import math
from statistics import median
import subprocess
from types import SimpleNamespace

import numpy as np
import pytest

from graph_origami.evidence import ROOT, encode, git, parse, sha, verified
from perfwave9 import inline, inline_score, nested, patterns, regions, worker
from perfwave9.cohort_c import COMMITMENT, check_transfer, commitment
from perfwave9.freeze import check_c_amendment, contract
from perfwave9.inventory import OUT
from perfwave9.noise import diagnose, estimate, uid_drifts
from perfwave9.panel import IDENTITY, compact, regime
from perfwave9.panel_c import choose
from perfwave9.panel_e import PATH as E_PLAN, exact_cell
from perfwave9.protocol import plan, uid_number
from perfwave9.queue_registry import REGISTRY
from perfwave9.repeat import sample
from perfwave9.schedule import repair
from perfwave9.score import assess, contrasts, measure, recovery
from perfwave9.trace import decode, slots, stamp, validate_gate
from perfwave9.uncertainty import bootstrap, weighted_median
from steer8.regime import structural


@pytest.mark.parametrize('lane', ['dp', 'sk', 'c', 'd', 'inline'])
def test_freeze_reproduces(lane):
    assert encode(contract(lane, historical=True)) == worker.filenames(lane)[2].read_bytes()


def test_measured_patterns_keep_primary_and_diagnostic_support_separate():
    records = patterns.records()
    for name, record in records.items():
        assert (patterns.EDITS / f'codex-perfwave9-{name}.json').read_bytes() == encode(record)
        prediction = record['predicted_delta']
        assert sha((ROOT / prediction['file']).read_bytes()) == prediction['sha256']
    negative = records['ga3-negative']['measured_delta']
    assert negative['full_panel_primary']['n'] == 512
    assert negative['full_panel_primary']['interval95'] == pytest.approx([-.07078024, .00616582])
    assert not negative['full_panel_primary']['passed']
    cut = negative['by_regime']
    assert [cut[key]['n'] for key in ('all', 'new', 'add', 'remove')] == [256, 72, 128, 128]
    for key in ('add', 'remove'):
        methods = cut[key]['methods']
        assert methods['F0']['error'] < min(methods['F1']['error'], methods['F2']['error'])
    assert cut['all']['F2_gains']['losses'] == 7 and cut['all']['F2_gains']['missed_wins'] == 3
    positive = records['ga2-magnitude']['measured_delta']
    assert positive['full_panel_primary']['n'] == 186
    assert positive['full_panel_primary']['interval95'] == pytest.approx([-.19159846, -.02925809])
    assert positive['full_panel_primary']['passed']
    assert positive['by_regime']['new'] == {'n': 0}
    matched = positive['by_regime']['all']
    assert matched['always_slower_hits'] == matched['resolved'] == 186
    assert matched['WGM']['losses'] == 77 and matched['WGM']['rescues'] == 0
    assert matched['F2_gains']['losses'] == 2 and matched['F2_gains']['wins'] == 0
    exposed = records['ga3-exposed']['measured_delta']
    assert exposed['physical_pairs'] == 3411 and 'full_panel_primary' not in exposed
    for band, count in [('one', 116), ('split', 412)]:
        curve = exposed['common248'][band]
        assert set(curve) == {'2', '4', '8'} and all(value['n'] == count for value in curve.values())
        assert curve['8']['F0_pct'] > curve['8']['observed_pct']


@pytest.mark.parametrize('group', ('C', 'D'))
def test_projected_peer_price_tampering_rejected(group):
    original = parse((patterns.EDITS / f'codex-perfwave9-{group.lower()}.json').read_bytes())
    projected = parse(nested.projection(group).read_bytes())
    next(iter(projected['rows'].values()))[4] += 1
    with pytest.raises(ValueError, match='wrong projection'):
        nested.observations(group, original, projected)


def test_pc_selection_and_scope():
    jobs = parse(verified(inline.RUN, regions.PIN))['jobs']
    selected = regions.selection(inline.population(), jobs)
    receipt = parse(regions.RECEIPT.read_bytes())
    assert receipt['freeze'] == sha(verified(inline_score.FREEZE, regions.PIN))
    for band, row in selected.items():
        item = receipt['cases'][band]
        assert row['origin'] == 'C' and row['ga'] == 3
        assert (item['case'], item['body'], item['symbol']) == (row['id'], row['body'], row['symbol'])
        _, arms, _ = decode(jobs[row['id']]['command'])
        assert {row['natural'] if arm == 'S' else int(arm) for arm in arms} == set(receipt['parts'])
        hits = item['regions']
        assert hits['partial_write']['witnesses']['buffer_store_'] is None
        assert hits['election']['witnesses']['s_atomic_dec'] is None
        assert all(hits[name]['distinct_pcs'] > 0 for name in ('main_loop', 'sync_wait', 'read_add', 'D_epilogue'))
        for cut in hits.values():
            for pc in cut['witnesses'].values():
                if pc:
                    assert int(cut['start'], 16) <= int(pc, 16) < int(cut['stop_exclusive'], 16)


def test_pc_aliases_and_instruction_identity():
    branch = regions.canonical('s_cbranch_scc0 label_loop', 'BF84FFE7')
    assert branch == 's_cbranch_scc0 65511'
    symbol = dict(kernel_name='test.kd', code_object_id=2, kernel_object=200, kernel_code_entry_byte_offset=16,
                  kernel_address={'handle': 216})
    point = dict(code_object_id=2, code_object_offset=16)
    packet = dict(record={'pc': point}, inst_index=0)
    helper = dict(record={'pc': dict(point, code_object_id=1)}, inst_index=1)
    data = dict(kernel_symbols=[symbol], code_objects=[dict(code_object_id=2, load_delta=200, agent_id=3)],
                agents=[dict(name='gfx942', id=3)], strings=dict(pc_sample_instructions=[branch, 's_nop 0']),
                buffer_records=dict(pc_sample_stochastic=[packet, packet, helper]))
    assert regions.sites(data, 'test', {16: branch}) == {16}
    with pytest.raises(ValueError, match='instruction mismatch'):
        regions.sites(data, 'test', {16: 's_cbranch_scc0 65512'})
    point['code_object_offset'] += 1
    with pytest.raises(ValueError, match='outside incumbent'):
        regions.sites(data, 'test', {16: branch})
    symbol['kernel_code_entry_byte_offset'] += 1
    with pytest.raises(ValueError, match='wrong loaded entry'):
        regions.sites(data, 'test', {16: branch})


def test_inline_jobs_are_strict_exposed_ga3_only():
    frame = inline.population()
    registration = inline.registration(frame)
    assert compact(registration) == inline.PLAN.read_bytes()
    assert sha(inline.PLAN.read_bytes()) == worker.INLINE_BOUND
    assert sha(inline.JOBS.read_bytes()) == worker.INLINE_JOBS
    jobs = parse(inline.JOBS.read_bytes())
    prices = parse(inline.PRICES.read_bytes())
    assert jobs['price_sha256'] == sha(inline.PRICES.read_bytes())
    assert registration['cases'].keys() == jobs['jobs'].keys() == prices['rows'].keys()
    prior = {case: item for lane in ('dp', 'c')
             for case, item in parse(worker.filenames(lane)[0].read_bytes())['jobs'].items()}
    for row in frame['rows']:
        case = row['id']
        design = registration['cases'][case]
        identity, arms, pairs = decode(jobs['jobs'][case]['command'])
        assert case == identity and row['ga'] == 3 and row['origin'] == prior[case]['tranche']
        assert design['requested'] == ([2, 4, 8] if row['natural'] == 1 else [1, 2, 4, 8])
        assert arms.keys() == design['arms'].keys() == prices['rows'][case]['cycles'].keys()
        assert pairs == sorted(design['pairs'], key=lambda pair: sha(compact([case, pair])))
        assert set(pairs) == prices['rows'][case]['delta_pct'].keys()
        assert not set(map(str, design['aliases'])).intersection(''.join(pairs))
        for arm, (binding, space, launches, mask) in arms.items():
            parts = row['natural'] if arm == 'S' else int(arm)
            assert binding.split() == [arm, str(row['index']), str(uid_number(row['uid'])), row['symbol']]
            assert mask == 3 and len(launches) == 1 and int(launches[0].split()[5]) == row['tiles'] * parts
            assert int(space) <= (512 if arm == '8' else 256) << 20
            assert parts <= math.ceil(row['cell']['K'] / row['cell']['DU'])
            assert parts == 1 or row['cell']['K'] >= 32 * parts


def test_inline_workspace_predicate_preserves_every_legal_arm():
    frame = inline.population()
    output = inline.eligible(frame, parse(inline.PLAN.read_bytes()))
    assert compact(output) == inline.RUN.read_bytes() and sha(inline.RUN.read_bytes()) == worker.INLINE_RUN
    original = parse(inline.JOBS.read_bytes())['jobs']
    assert len(output['workspace_refusals']) == 188
    assert Counter(arm for arms in output['workspace_refusals'].values() for arm in arms) == {'4': 146, '8': 146}
    above = 0
    for row in frame['rows']:
        case = row['id']
        _, prior, requested = decode(original[case]['command'])
        _, bindings, pairs = decode(output['jobs'][case]['command'])
        cells = row['cell']['M'] * row['cell']['N']
        legal = {'S', *(arm for arm in prior if arm != 'S' and 4 * cells * int(arm) <= 128 << 20)}
        assert bindings == {arm: prior[arm] for arm in legal}
        assert pairs == [pair for pair in requested if set(pair) <= legal]
        above += sum(int(item[1]) > 128 << 20 for item in bindings.values())
    assert above == 3
    boundary = dict(cell=dict(M=4096, N=1024))
    assert not inline.workspace_refused(boundary, 8)
    boundary['cell']['N'] += 1
    assert inline.workspace_refused(boundary, 8)


def test_inline_gate_refuses_command_substitution(monkeypatch, tmp_path):
    monkeypatch.setattr(worker, 'RECORDS', tmp_path)
    monkeypatch.setattr(worker, 'committed', lambda path: None)
    for path in (inline.PLAN, inline.PRICES, inline.RUN):
        (tmp_path / path.name).write_bytes(path.read_bytes())
    args = SimpleNamespace(lane='inline', mode='gate', timed=False)
    data = worker.admission(args)
    assert len(data['jobs']) == 883
    next(iter(data['jobs'].values()))['command'] = 'changed packet'
    (tmp_path / inline.RUN.name).write_bytes(compact(data))
    with pytest.raises(ValueError, match='exposed panel mismatch'):
        worker.admission(args)


def test_reverse_s1_exchanges_arms_before_median():
    events = []
    for index in range(8):
        ratio = index + 1
        events.extend([ratio, 1, 1, ratio] if index % 2 else [1, ratio, ratio, 1])
    forward = measure([events, events])
    reverse = measure([events, events], reverse=True)
    assert forward['observed'] == 350
    assert reverse['observed'] == pytest.approx(100 * ((1 / 4 + 1 / 5) / 2 - 1))
    assert reverse['floor'] == forward['floor'] == 0
    assert reverse['median_us'] == forward['median_us'][::-1]


def test_exposed_calibration_admission_and_reverse_view():
    trace = parse(inline_score.TRACE.read_bytes())
    start = trace['start']
    before, pool, after = trace['windows']['clock_bracket_s']
    assert stamp(start['committed']) < min(stamp(batch['started']) for batch in trace['batches'].values()) + before - pool
    assert stamp(trace['end']['ended']) + after - pool < worker.INLINE_DEADLINE.timestamp()
    assert start['gpus'] == list(range(8)) and trace['end']['codes'] == [0] * 8
    assert len(trace['rows']) == 883 and sum(len(row['gates']) for row in trace['rows'].values()) == 3454
    assert start['freeze'] == sha(verified(inline_score.FREEZE, start['commit']))
    report = inline_score.report()
    assert report['measured_views'] == {'from_one': 2363, 'from_natural': 2363}
    assert report['workspace_refused'] == {'4': 146, '8': 146}
    prices = parse(inline.PRICES.read_bytes())['rows']
    rows = list(map(parse, inline_score.PAIRS.read_bytes().splitlines()))
    reversed_rows = [item for item in rows if 'reverse' in item]
    assert len(reversed_rows) == 423 and all(item['pair'] == 'S1' for item in reversed_rows)
    for item in reversed_rows:
        case = item['case']
        events = np.array(trace['rows'][case]['pairs']['S1'][0]).reshape(8, 4)
        ratios = events[:, [0, 3]].sum(axis=1) / events[:, 1:3].sum(axis=1)
        ratios[1::2] = 1 / ratios[1::2]
        reverse = item['reverse']
        assert reverse['observed'] == pytest.approx(100 * (np.median(ratios) - 1))
        assert reverse['sd_pp'] == pytest.approx(100 * np.std(ratios, ddof=1))
        assert reverse['mirror_pp'] == item['mirror_pp'][::-1]
        cycles = prices[case]['cycles']
        assert reverse['prices'] == pytest.approx([100 * (new / old - 1) for old, new in zip(cycles['1'], cycles['S'])]
                                                   + [0], abs=1e-9)


def test_replay_contracts():
    assert encode(commitment()) == COMMITMENT.read_bytes()
    for lane in ('repeat', 'repeat2'):
        assert compact(sample(same_device=lane == 'repeat2')) == worker.filenames(lane)[0].read_bytes()


@pytest.mark.parametrize('lane,arms', [('c', 3474), ('d', 1272)])
def test_blind_gate_has_no_measurements(lane, arms):
    evidence = parse((OUT / f'{lane}-gate.json').read_bytes())
    assert 'windows' not in evidence and not evidence['ledger']
    assert all(batch.keys() == {'stdout', 'sha256'} for batch in evidence['batches'].values())
    assert all(not row['failed'] and not row['pairs'] for row in evidence['rows'].values())
    assert sum(len(row['gates']) for row in evidence['rows'].values()) == arms


def test_c_admission_keeps_registration_after_digest_checks(monkeypatch, tmp_path):
    original = parse(worker.filenames('c')[2].read_bytes())
    for name in [*original['staged'], 'graph/perfwave9/c-launch.json']:
        target = tmp_path / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(subprocess.check_output(['git', 'show', f'58f70794b42:polymorphic-tensile/{name}'], cwd=ROOT))
    monkeypatch.setattr(worker, 'ROOT', tmp_path)
    monkeypatch.setattr(worker, 'RECORDS', tmp_path / 'graph/perfwave9')
    monkeypatch.setattr(worker, 'check_release', lambda mode: None)
    monkeypatch.setattr(worker, 'output', lambda *args: '')
    monkeypatch.setattr(worker, 'committed', lambda path: None)
    data = worker.admission(SimpleNamespace(lane='c', mode='C', timed=True))
    assert len(data['jobs']) == 512 and data['replicate'] == commitment()['replicate']
    changed = parse(worker.filenames('c')[2].read_bytes())
    changed['replicate'].pop()
    with pytest.raises(ValueError, match='worker digest'):
        check_c_amendment(changed)


@pytest.mark.parametrize('lane,cohort', [('dp', 'AB'), ('c', 'C'), ('d', 'D')])
def test_every_dp_launch_matches_serialized_identity_and_geometry(lane, cohort):
    frame = plan(cohort)
    jobs = parse(worker.filenames(lane)[0].read_bytes())['jobs']
    for row in frame['rows']:
        identity, arms, _ = decode(jobs[row['id']]['command'])
        assert identity == row['id']
        for arm, (binding, space, launches, _) in arms.items():
            assert binding.split() == [arm, str(row['index']), str(uid_number(row['uid'])), row['symbol']]
            split = row['parts'] if arm in 'GHTU' else row['natural']
            assert len(launches) == 1 + int(row['ga'] == 2 and split > 1)
            main = launches[0].split()
            assert int(main[5]) == row['tiles'] * split
            assert int(main[6]) == frame['kernels'][row['uid']]['threads']
            cell = row['cell']
            assert int(space) == (4 * row['tiles'] * split * cell['MT0'] * cell['MT1'] if split > 1 else 0)


@pytest.mark.parametrize('lane,tranche,expected', [('dp', 'A', 3777), ('dp', 'B', 1269), ('sk', 'A', 3841),
                                                    ('sk', 'B', 1237), ('c', 'C', 3230), ('d', 'D', 1428),
                                                    ('inline', 'I', 3411)])
def test_prices_slots_and_floors_independently(lane, tranche, expected):
    path = OUT / (lane + '-' + tranche)
    rows = parse(path.with_suffix('.json').read_bytes())['rows']
    prices = parse(worker.filenames(lane)[1].read_bytes())['rows']
    physical = list(map(parse, path.with_name(path.name + '-pairs.jsonl').read_bytes().splitlines()))
    assert len(physical) == len({(row['case'], row['pair']) for row in physical}) == expected
    slots = np.array([rows[row['case']]['pairs'][row['pair']][0] for row in physical]).reshape(-1, 8, 4)
    slots[:, 1::2] = slots[:, 1::2, [1, 0, 3, 2]]
    ratios = slots[:, :, 1:3].sum(axis=2) / slots[:, :, [0, 3]].sum(axis=2)
    observed = np.median(ratios, axis=1)
    mirrors = [np.median(200 * abs(slots[:, :, left] - slots[:, :, right])
                         / (slots[:, :, left] + slots[:, :, right]), axis=1) for left, right in ((0, 3), (1, 2))]
    assert 100 * (observed - 1) == pytest.approx([row['observed'] for row in physical], abs=1.e-10)
    assert np.maximum(*mirrors) == pytest.approx([row['floor'] for row in physical], abs=1.e-10)
    for row, ratio in zip(physical, observed):
        before, after = [prices[row['case']]['cycles'][arm] for arm in row['pair']]
        expected_delta = [100 * (end / start - 1) for start, end in zip(before, after)]
        assert row['prices'] == pytest.approx([*expected_delta, 0], abs=1.e-9)
        assert row['r'] == pytest.approx(math.log(ratio * before[1] / after[1]), abs=1.e-12)


@pytest.mark.parametrize('group,revision,repeated', [('C', '8f992552be3', 359), ('D', '1f30bd53335', 144)])
def test_published_chronology_and_replica_barrier(group, revision, repeated):
    lane = group.lower()
    run = parse((OUT / f'{lane}-{group}.json').read_bytes())
    receipt = verified(OUT / f'release-{lane}.json', revision)
    release = parse(receipt)
    before, pool, after = run['windows']['clock_bracket_s']
    assert before < after
    primary = [batch for batch in run['batches'].values() if not batch['replicate']]
    repeats = [batch for batch in run['batches'].values() if batch['replicate']]
    assert max(stamp(batch['finished']) for batch in primary) <= min(stamp(batch['started']) for batch in repeats)
    first = min(stamp(batch['started']) for batch in primary)
    release_time = stamp(git('log', '-1', '--format=%cI', revision))
    assert (stamp(release['peer_committed']) <= stamp(release['first_observed']) <= stamp(release['verified_at'])
            <= release_time <= stamp(run['start']['committed']) < first + before - pool)
    assert first + after - pool < worker.COHORTS[group][2].timestamp()
    assert run['start']['release_sha256'] == sha(receipt)
    assert run['start']['freeze'] == sha(verified(worker.filenames(lane)[2], run['start']['commit']))
    assert run['replicates'].keys() == set(commitment(group)['replicate'])
    assert sum(len(row['pairs']) for row in run['replicates'].values()) == repeated
    for case, replica in run['replicates'].items():
        original = run['rows'][case]
        assert replica['gpu'] == original['gpu'] and not replica['failed'] and not original['failed']
        assert replica['pairs'].keys() == original['pairs'].keys()


@pytest.mark.parametrize('defect', ('extra', 'missing', 'body', 'uid', 'empty', 'digest', 'duplicate'))
def test_peer_forecast_rejects_malformed_even_if_rehashed(defect):
    frame = plan('C')
    rows = {row['id']: {'uid': row['uid'], 'body': row['body'], 'delta_pct': {'gsu': [0.]}} for row in frame['rows']}
    case = next(iter(rows))
    if defect in ('uid', 'body'):
        rows[case][defect] = 'alien'
    elif defect == 'missing':
        del rows[case]
    elif defect == 'extra':
        rows['pw9-0000000000000000'] = rows[case]
    elif defect == 'empty':
        rows[case] = {}
    raw = compact(dict(rows=rows, plan=worker.C_PIN, tranche='C', methods=['stock', 'ext', 'F0', 'F1', 'F2', 'zero']))
    if defect == 'duplicate':
        raw = raw.replace(b'"rows":', b'"rows":{},"rows":')
    release = dict(forecast_sha256=sha(raw) if defect != 'digest' else sha(b''))
    with pytest.raises(ValueError):
        worker.validate_peer('C', release, raw, frame)


@pytest.mark.parametrize('decision,observed', [('fallback', '2026-12-17T16:02:00-08:00'),
                                               ('released', '2026-12-17T17:00:01-08:00')])
def test_no_c_fallback_or_late_release(tmp_path, monkeypatch, decision, observed):
    monkeypatch.setattr(worker, 'RECORDS', tmp_path)
    monkeypatch.setattr(worker, 'committed', lambda path: None)
    monkeypatch.setattr(worker, 'output', lambda *args: '2026-12-17T17:00:03-08:00')
    (tmp_path / 'c-plan.json').write_bytes((OUT / 'c-plan.json').read_bytes())
    receipt = dict(decision=decision, first_observed=observed, registration=worker.C_PIN, plan_sha256=worker.C_BOUND)
    (tmp_path / 'release-c.json').write_bytes(encode(receipt))
    with pytest.raises(ValueError, match='C embargo'):
        worker.check_release('C')


def test_ga2_continuation_disjoint_and_complete():
    frame = plan('D')
    assert Counter(row['natural'] > 1 for row in frame['rows']) == {True: 81, False: 105}
    assert all(row['ga'] == 2 and not row['novel_macro'] for row in frame['rows'])
    assert all(entry['remaining_bodies'] == 0 for entry in frame['supply'].values())
    exposure = plan()['rows'] + plan('C')['rows']
    for field in ('id', 'uid', 'body', 'symbol', 'problem'):
        keys = {row[field] for row in frame['rows']}
        assert len(keys) == 186 and keys.isdisjoint(row[field] for row in exposure)
    record = commitment('D')
    assert encode(record) == (OUT / 'd-commitment.json').read_bytes()
    assert (record['primary_pairs'], len(record['replicate']), record['replica_pairs']) == (1428, 20, 144)


def test_ga3_registration_is_disjoint_and_not_launchable():
    raw = E_PLAN.read_bytes()
    assert sha(raw) == 'c70dd922bd589a06d4fa94303a17cffb2283715837ce602fe11ebce1cbe15cdc'
    frame = parse(raw)
    rows = frame['rows']
    assert frame['cohort'] == 'E' and len(frame['kernels']) == len(rows) == 506
    assert frame['selection_order'] == ['GA3/g8', 'GA3/g4', 'GA3/g2', 'GA3/g1']
    assert Counter(row['natural'] for row in rows) == {1: 128, 2: 128, 4: 128, 8: 122}
    assert sum(row['novel_macro'] for row in rows) == 63 and not frame['supply']['GA3/g8']['remaining_bodies']
    earlier = plan()['rows'] + plan('C')['rows'] + plan('D')['rows']
    queue = [arm for item in parse(REGISTRY.read_bytes())['rows'].values() for arm in item['arms'].values()]
    for field in (*IDENTITY, 'id'):
        values = {row[field] for row in rows}
        assert len(values) == len(rows) and values.isdisjoint(row.get(field) for row in earlier + queue)
    for row in rows:
        kernel = frame['kernels'][row['uid']]
        cell = row['cell']
        actual = structural(regime(kernel), cell['M'], cell['N'], cell['K'])
        assert row['ga'] == kernel['recipe']['size']['globalAccumulation'] == 3
        assert row['natural'] == actual['gsu'] == cell['GSU'] and row['starts'] == actual['starts']
        assert row['parts'] == (2 if row['natural'] == 1 else 1)
    assert 'e' not in worker.MODES and 'E' not in worker.COHORTS
    with pytest.raises(ValueError, match='unknown panel'):
        plan('E')


def test_exact_split_prefix_counts_do_not_leak_between_cells():
    def candidate(key, band, split):
        return dict.fromkeys(IDENTITY, key) | dict(id=key, ga=3, natural=split, band=band, macro='macro',
                                                size_class='bucket', novel_macro=False)

    cells = {'GA3/g2': [candidate('a', 'first', 2), candidate('b', 'second', 2)]}
    prefix = [candidate('prior', 'first', 2), candidate('other', 'second', 4)]
    assert [row['id'] for row in choose(cells, prefix, classify=exact_cell)] == ['b', 'a']


def test_empty_new_geometry_is_not_zero_error():
    metrics = assess([], 'gsu')['primary']
    assert not metrics['n'] and metrics['ext']['error'] is None and metrics['ext']['sign'] is None
    assert bootstrap([], {}, metrics) is None and estimate([]) is None
    with pytest.raises(ValueError, match='mix registration'):
        contrasts('d', 'C')


def test_d_confirmatory_forecast_cannot_change_constants_or_predictor():
    source = 'tools/busyrate9/forecast_c.py'
    reference = {field: 'fixed' for field in ('methods', 'arms', 'graph_sha256', 'constants_sha256', 'profiles',
                                             'reference_ghz', 'graph_paths', 'rate', 'native', 'ext', 'stock')}
    reference.update(sources={source: 'before'}, primary=dict(edit='gsu_strict', contrast='edit', arms='ST',
                     metric='log', method='F2', comparator='F0', inference=dict(seed=9315, draws=10000)))
    candidate = dict(reference, primary=dict(reference['primary'], inference=dict(seed=9327, draws=10000)))
    assert check_transfer(reference, candidate) == [source]
    for damage in (dict(profiles='changed'), dict(sources={source: 'new'}), dict(primary=reference['primary'])):
        with pytest.raises(ValueError):
            check_transfer(reference, {**candidate, **damage})


@pytest.mark.parametrize('column,damage', [(1, '1'), (2, '1'), (3, '1'), (4, '47'), (5, '60'), (6, '61'),
                                          (7, 'nan'), (8, '-1')])
def test_corrupt_first_slot_rejected(column, damage):
    slot = 'SLOT 0 0 0 48 61 0 2.0 1.2'.split()
    slot[column] = damage
    with pytest.raises(ValueError):
        slots(iter([' '.join(slot)]), 'AG', Counter(A=8, G=8), {'G'})


def test_bitwise_and_protected_gate():
    assert validate_gate('GATE S 1 8 27 8 27 1', 'S', 1, 3) == [8, 27]
    assert validate_gate('GATE A 1 10 27 10 27 1', 'A', 1, 2) == [10, 27]
    for mutation in ('GATE S 1 8 27 8 26 1', 'GATE S 1 10 27 10 27 1', 'GATE C 1 8 27 8 27 1'):
        with pytest.raises(ValueError):
            validate_gate(mutation, 'S', 1, 3)


def test_repair_threshold_hits_and_rescues():
    assert repair(dict(edit=[0, 1.83, 0], repaired=[0, 0, 0])) == 'no_recovery_needed'
    assert repair(dict(edit=[0, 2, 0])) == 'no_distinct_band'
    assert repair(dict(edit=[0, 2, 0], repaired=[0, 2, 0])) == 'propose'
    repairs = recovery([dict(action=action, edit=dict(observed=cost, floor=1.), repaired=dict(observed=1., floor=1.))
                        for action, cost in [('no_recovery_needed', 7.), ('propose', 1.), ('propose', 3.)]])
    assert (repairs['proposals'], repairs['hits'], repairs['losses'], repairs['rescues']) == (2, 2, 1, 1)


def test_repeat_floor_is_uid_weighted_and_never_self_trained():
    units = uid_drifts([dict(case=case, dp_pct=0., repeat_pct=gap)
                        for case, gap in [('first', 40), ('first', 20), ('second', 1), ('third', 2)]])
    assert units['first'] == pytest.approx(median([math.log(1.4), math.log(1.2)]))
    row = dict(case='first', pair='AG', prices=[0, 2, 0], labels=['gsu.edit'], novel_macro=True, observed=2., floor=1.)
    repeat = dict(case='first', pair='AG', dp_pct=2., dp_floor=1., repeat_pct=2., repeat_floor=1.)
    result = diagnose(row, repeat, units)
    assert result['floor'] == pytest.approx(102 * (math.sqrt(1.01 * 1.02) - 1))
    assert result['sensitivity'] and not diagnose(row, None, units)['sensitivity']
    assert not diagnose(row, {**repeat, 'repeat_pct': -2.}, units)['sensitivity']
    with pytest.raises(ValueError):
        diagnose(row, repeat, {'first': 0.})


def test_cluster_resampling_equals_case_expansion():
    values = np.array([.8, 3., .1, .25, .4])
    weights = np.array([[2, 0, 1, 1, 1], [1, 2, 0, 1, 2], [0, 0, 0, 2, 0]])
    assert weighted_median(values, weights) == pytest.approx([np.median(np.repeat(values, counts)) for counts in weights])
