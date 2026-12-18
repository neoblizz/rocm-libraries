"""Usage: PYTHONPATH=tools python3 -B -m pytest -q tools/eval11/test_release.py"""

import pytest

from eval11 import audit, registry, release, score, timed


BINDING = release.sha(release.canonical({'a': 'pair-a', 'b': 'pair-b'}))


def sample():
    roles = {release.ADD: 'additions', release.COVER: 'all'}
    rows = [dict(id=case, uid='uid' + case, body='body' + case, symbol='sym' + case, problem=case,
                 cell=dict(dtype='fp8'), natural=split, parts=3 - split, ga=3)
            for case, split in [('a', 1), ('b', 2)]]
    frame = dict(cohort='L3', forecasts=roles, rows=rows)
    documents = {}
    for owner, scope in roles.items():
        methods = list(release.BASELINE) if owner == release.COVER else ['PA', 'zero']
        after = [102, 102, 103, 104] if owner == release.COVER else [105]
        vector = [100 * (value / 100 - 1) for value in after] + [0.]
        records = {row['id']: dict(row, delta_pct=dict(gsu_strict=dict(edit=vector.copy())),
                                   comparisons=dict(gsu_strict=dict(edit='ST')), packets_sha256='pair-' + row['id'],
                                   cycles={'S': [100] * len(after), 'T': after.copy()})
                   for row in rows if scope == 'all' or row['natural'] == 1}
        documents[owner] = dict(cohort='L3', plan_sha256='plan', packets_sha256='stream', methods=methods, rows=records)
    return frame, documents


def test_two_peer_projection_preserves_scopes_and_nulls():
    frame, documents = sample()
    result = release.project(frame, 'plan', 'stream', documents, BINDING)
    assert result['a']['PA'] == pytest.approx(5) and 'PA' not in result['b']
    assert result['a']['Fp'] == result['a']['F0'] == pytest.approx(2) and result['b']['zero'] == 0
    del documents[release.ADD]
    with pytest.raises(ValueError, match='incomplete'):
        release.project(frame, 'plan', 'stream', documents, BINDING)


@pytest.mark.parametrize('change', ['method', 'precision', 'stored', 'packet', 'delta', 'missing'])
def test_gf_only_accepts_two_methods_on_every_auto_incumbent(change):
    frame, examples = sample()
    frame.update(cohort='GF', forecasts={release.ADD: 'all'}, primary={'GA2': ['F0', 'zero']})
    document = examples[release.COVER]
    document.update(cohort='GF', methods=['F0', 'zero'])
    documents = {release.ADD: document}
    for row in frame['rows']:
        row.update(ga=2, stored=-1, cell=dict(arch='gfx1201', dtype='bf16'))
        item = document['rows'][row['id']]
        item.update(ga=2, cycles=dict(S=[100], T=[102]), delta_pct=dict(gsu_strict=dict(edit=[100 * (1.02 - 1), 0.])))
    result = release.project(frame, 'plan', 'stream', documents, BINDING)
    assert result['a'] == result['b'] == {'F0': pytest.approx(2.), 'zero': 0.}
    if change == 'method':
        document['methods'][0] = 'PA'
    elif change == 'precision':
        frame['rows'][1]['cell']['dtype'] = 'fp8'
    elif change == 'stored':
        frame['rows'][1]['stored'] = 1
    elif change == 'packet':
        document['rows']['b']['packets_sha256'] = 'clone'
    elif change == 'delta':
        document['rows']['b']['cycles']['T'][0] += 1
    else:
        del document['rows']['b']
    with pytest.raises(ValueError):
        release.project(frame, 'plan', 'stream', documents, BINDING)


@pytest.mark.parametrize('change', ['seed', 'post', 'pressure', 'outputs', 'helper'])
def test_d18_uses_bf16_pressure_but_not_replacement_post(change):
    frame, documents = sample()
    frame.update(cohort='L7', forecasts={release.COVER: 'all'}, primary=dict(GA2=['F2+GA3', 'Fp'], seed=11017, draws=10000),
                 abi='abi2g', outputs=['D', 'dBias(B)'], seed=9421107)
    del documents[release.ADD]
    document = documents[release.COVER]
    document['cohort'] = 'L7'
    for row in frame['rows']:
        row.update(ga=2, natural=1, parts=2, gradient='B', cell=dict(dtype='bf16', dtypeB='bf16'), out='bf16')
        item = document['rows'][row['id']]
        item.update(ga=2, natural=1, parts=2, native_fallback='different_helper')
        item['cycles']['T'] = [101, 102, 102, 104]
        item['delta_pct']['gsu_strict']['edit'] = [100 * (value / 100 - 1) for value in item['cycles']['T']] + [0.]
    result = release.project(frame, 'plan', 'stream', documents, BINDING)
    assert result['a']['F0'] != result['a']['Fp'] == result['a']['F2']
    if change == 'seed':
        frame['primary']['seed'] = 11007
    elif change == 'outputs':
        frame['outputs'].pop()
    elif change == 'helper':
        item['native_fallback'] = None
    else:
        index = 1 if change == 'pressure' else 2
        item['cycles']['T'][index] = 101
        item['delta_pct']['gsu_strict']['edit'][index] = 100 * (1.01 - 1)
    with pytest.raises(ValueError, match='D18'):
        release.project(frame, 'plan', 'stream', documents, BINDING)


@pytest.mark.parametrize(('group', 'dtype'), [('L5', 'fp8'), ('L6', 'i8')])
def test_x2_no_transferred_pressure(group, dtype):
    frame, documents = sample()
    frame.update(cohort=group, forecasts={release.COVER: 'all'})
    documents.pop(release.ADD)
    document = documents[release.COVER]
    document['cohort'] = group
    for row in frame['rows']:
        row['cell']['dtype'] = dtype
    assert len(release.project(frame, 'plan', 'stream', documents, BINDING)) == 2
    document['methods'].insert(-1, 'Fp-reuse')
    with pytest.raises(ValueError, match='no pressure'):
        release.project(frame, 'plan', 'stream', documents, BINDING)
    document['methods'].remove('Fp-reuse')
    document['rows']['a']['cycles']['S'][1] = 101
    with pytest.raises(ValueError, match='pressure drift'):
        release.project(frame, 'plan', 'stream', documents, BINDING)


@pytest.mark.parametrize('group,ctype', [('L8', 'f32'), ('L9', 'fp8'), ('L9', 'f16'), ('L11', 'fp8')])
def test_followup_declared_methods_precision_and_abi(group, ctype):
    frame, examples = sample()
    owner, extension, abi = release.FOLLOWUP[group]
    number = int(group[1:])
    methods = list(release.BASELINE)
    explicit = group == 'L11'
    if explicit:
        methods[-1:-1] = ['Fp8', 'Fp-reuse']
    primary = dict(seed=11000 + number, draws=10000, GA3=['Fp8' if explicit else 'Fp', 'zero'])
    frame.update(cohort=group, forecasts={owner: 'all'}, history={'trimmed': {'hits': 0}}, extension=extension,
                 primary=primary, abi=abi, seed=9421100 + number)
    document = examples[release.COVER]
    document.update(cohort=group, methods=methods)
    for row in frame['rows']:
        row.update(cell=dict(dtype=ctype, dtypeB='bf8' if explicit else ctype, arch='gfx942', batch=1),
                   out='f32' if group == 'L8' else 'bf16', swizzle='B' if group == 'L9' else '',
                   layout='TN', code=row['id'])
        item = document['rows'][row['id']]
        item['cycles']['S'] = [100] * (len(methods) - 1)
        item['cycles']['T'] = [102, 101 if ctype == 'f16' else 102] + [103] * (len(methods) - 3)
        item['delta_pct']['gsu_strict']['edit'] = [100 * (val / 100 - 1) for val in item['cycles']['T']] + [0.]
    args = (frame, 'plan', 'stream', {owner: document}, BINDING)
    assert release.project(*args)['a'].keys() == set(methods)
    if ctype == 'f32':
        item['cycles']['S'][1] += 1
        with pytest.raises(ValueError, match='pressure drift'):
            release.project(*args)
        item['cycles']['S'][1] -= 1
    frame['primary']['seed'] -= 1
    with pytest.raises(ValueError, match='design'):
        release.project(*args)
    frame['primary']['seed'] += 1
    methods.remove('F2')
    with pytest.raises(ValueError, match='extension method'):
        release.project(*args)


@pytest.mark.parametrize('group,storage', [('L12', 'fp8'), ('L13', 'fp8'), ('L13', 'f16')])
def test_ga2_tariff_controls_storage_service_and_method_set(group, storage):
    frame, samples = sample()
    owner, extension, abi = release.FOLLOWUP[group]
    number = int(group[1:])
    equality = group == 'L12'
    other = 'bf8' if equality else ('f16' if storage == 'fp8' else 'fp8')
    frame.update(cohort=group, forecasts={owner: 'all'}, extension=extension, abi=abi, seed=9421100 + number,
                 primary=dict(GA2=['F2+GA3', 'F0'], seed=11000 + number, draws=10000), history={'trimmed': {'hits': 0}})
    document = samples[release.COVER]
    document['cohort'] = group
    if equality:
        document['methods'][-1:-1] = ['Fp-reuse', 'Fp8']
    for row in frame['rows']:
        row.update(extension=extension, ga=2, natural=1, parts=2, code=row['id'], logic_file='gfx942/Equality/source',
                   cell=dict(arch='gfx942', batch=1, dtype=storage, dtypeB=other), epilogue='plain', scale_ab='', out='f16')
        item = document['rows'][row['id']]
        after = [102, 102, 103, 104, 105, 106] if equality else [102, 103, 103, 104]
        item.update(ga=2, natural=1, parts=2, native_fallback='different_helper', cycles={'S': [100] * len(after),
                                                                                       'T': after})
        item['delta_pct']['gsu_strict']['edit'] = [100 * (value / 100 - 1) for value in after] + [0.]
    args = frame, 'plan', 'stream', {owner: document}, BINDING
    vector = release.project(*args)['a']
    assert (vector['Fp'] == vector['F0']) == equality
    row['parts'] = 1
    with pytest.raises(ValueError, match='GA2 addition'):
        release.project(*args)
    row['parts'] = 2
    item['cycles']['T'][1] += 1
    with pytest.raises(ValueError, match='pressure drift' if equality else 'PostGSU'):
        release.project(*args)
    item['cycles']['T'][1] -= 1
    if equality:
        row['logic_file'] = 'gfx942/GridBased/source'
        with pytest.raises(ValueError, match='Equality'):
            release.project(*args)
        row['logic_file'] = 'gfx942/Equality/source'
        document['methods'].remove('Fp8')
    else:
        item['native_fallback'] = None
        with pytest.raises(ValueError, match='PostGSU'):
            release.project(*args)
        document['methods'].insert(-1, 'Fp8')
    with pytest.raises(ValueError, match='extension method'):
        release.project(*args)


@pytest.mark.parametrize('missing', [*release.BASELINE, 'Fp-reuse', 'Fp8'])
def test_l4_requires_all_seven_methods(missing):
    frame, documents = sample()
    frame.update(cohort='L4', forecasts={release.COVER: 'all'}, primary={'GA3': ['Fp8', 'F0']})
    documents.pop(release.ADD)
    document = documents[release.COVER]
    document['cohort'] = 'L4'
    document['methods'][-1:-1] = ['Fp-reuse', 'Fp8']
    for record in document['rows'].values():
        record['cycles']['S'].extend([100, 100])
        record['cycles']['T'].extend([105, 106])
        record['delta_pct']['gsu_strict']['edit'][-1:-1] = [100 * (after / 100 - 1) for after in (105, 106)]
    projection = release.project(frame, 'plan', 'stream', documents, BINDING)
    assert projection['a']['Fp-reuse'] == pytest.approx(5) and projection['a']['Fp8'] == pytest.approx(6)
    index = document['methods'].index(missing)
    document['methods'].pop(index)
    for record in document['rows'].values():
        record['delta_pct']['gsu_strict']['edit'].pop(index)
        if missing != 'zero':
            for values in record['cycles'].values():
                values.pop(index)
    with pytest.raises(ValueError, match='method'):
        release.project(frame, 'plan', 'stream', documents, BINDING)


@pytest.mark.parametrize('field', ['binding', 'trimmed', 'proofs_sha256', 'secondaries', 'price_sha256'])
def test_extension_admission_requires_independent_closure_and_endpoint_binding(field, monkeypatch):
    monkeypatch.setattr(release, 'digest', lambda filename: filename.name[3:])
    names = ['plan.json', 'kernels.json', 'screen.json', 'packets.tsv', 'jobs.json', 'gate.json']
    registration = dict(revision='registered', bound_arms_sha256='wire', price_sha256='price')
    shared = dict(proof_ledgers={'x3f': 'ledger'}, predecessors={'L7': 'plan'}, trimmed={'hits': 0})
    frame = dict(cohort='L8', history=dict(closure_sha256='joint', proof_ledger_sha256='ledger', **shared),
                 rows=[{}], primary={'seed': 11008}, secondary=['GA2'], prerequisite=dict(price_sha256='price'))
    checks = dict(joint_sha256='joint', hits={'uid': 0}, bodies=1, proofs_sha256='ledger', binding='wire', **shared)
    document = dict(registration='registered', peer_sha256={name: name for name in names}, coverage=checks,
                    primary=frame['primary'], secondaries=['GA2'], wrapper={'price.py': 'price'})
    release.wave_evidence(frame, document, registration)
    target = registration if field in registration else document if field in document else checks
    target[field] = 'drift'
    with pytest.raises(ValueError, match='changed proof'):
        release.wave_evidence(frame, document, registration)


@pytest.mark.parametrize('group', ['L4', 'L5', 'L6'])
def test_wave_peer_must_share_calibration_and_exposure(group, monkeypatch):
    monkeypatch.setattr(release, 'digest', lambda filename: filename.name[3:])
    names = ['plan.json', 'kernels.json', 'screen.json', 'packets.tsv', 'jobs.json', 'gate.json']
    registration = dict(revision='registration', secondary_sha256='secondary')
    shared = dict(proof_ledgers={'x1': 'original'}, predecessors={'L3': 'plan'})
    frame = dict(cohort=group, history=dict(closure_sha256='joint', **shared), rows=[{}, {}], primary={'seed': 7},
                 prerequisite=dict(price_sha256='price'))
    document = dict(registration='registration', peer_sha256={name: name for name in names},
                    coverage=dict(joint_sha256='joint', hits={'uid': 0}, bodies=2, **shared), primary={'seed': 7},
                    wrapper={'price.py': 'price', 'secondary.py': 'secondary'})
    if group == 'L4':
        frame['calibration'] = document['calibration'] = dict(sha256='profile')
    release.wave_evidence(frame, document, registration)
    with pytest.raises(ValueError, match='calibration'):
        release.wave_evidence(frame, dict(document, calibration={'sha256': 'foreign'}), registration)
    with pytest.raises(ValueError, match='alias closure'):
        release.wave_evidence(frame, dict(document, coverage=dict(document['coverage'], proof_ledgers={})), registration)
    del document['peer_sha256']['gate.json']
    with pytest.raises(ValueError, match='different gates'):
        release.wave_evidence(frame, document, registration)


@pytest.mark.parametrize('change', ['wrong_body', 'extra', 'different_pressure', 'same_delta', 'nonzero_null', 'nan', 'minus100'])
def test_reject_missing_or_untrusted_prices(change):
    frame, documents = sample()
    record = documents[release.COVER]['rows']['a']
    vector = record['delta_pct']['gsu_strict']['edit']
    if change == 'wrong_body':
        record['body'] = 'other'
    elif change == 'extra':
        documents[release.ADD]['rows']['b'] = record
    elif change == 'different_pressure':
        vector[1] += 1e-12
    elif change == 'same_delta':
        for arm in 'ST':
            record['cycles'][arm][0] *= 2
    elif change == 'nonzero_null':
        vector[-1] = 1e-12
    else:
        vector[2] = float('nan') if change == 'nan' else -100
    with pytest.raises(ValueError):
        release.project(frame, 'plan', 'stream', documents, BINDING)


@pytest.mark.parametrize('owner', [release.COVER, release.ADD])
@pytest.mark.parametrize('change', ['ratio', 'pair', 'nan', 'boolean', 'missing', 'zero', 'order'])
def test_exact_serialized_endpoint_proof_on_both_publishers(owner, change):
    frame, documents = sample()
    item = documents[owner]['rows']['a']
    if change == 'ratio':
        item['delta_pct']['gsu_strict']['edit'][-2] += 1e-13
    elif change == 'pair':
        for document in documents.values():
            document['rows']['a']['packets_sha256'] = 'some-other-pair'
    elif change == 'missing':
        item['cycles']['T'].pop()
    elif change == 'order':
        item['comparisons']['gsu_strict']['edit'] = 'TS'
    else:
        item['cycles']['S'][-1] = {'boolean': True, 'nan': float('nan'), 'zero': 0}[change]
    with pytest.raises(ValueError):
        release.project(frame, 'plan', 'stream', documents, BINDING)


def test_any_open_registration_blocks_all_reveals(monkeypatch, tmp_path):
    monkeypatch.setattr(registry, 'OUT', tmp_path)
    monkeypatch.setattr(audit, 'path', registry.path)
    monkeypatch.setattr(audit, 'verified', lambda file, revision: file.read_bytes())
    monkeypatch.setattr(audit, 'published_plans', lambda: {registry.path('L3', 'plan.json')})
    with pytest.raises(ValueError, match='plan set'):
        audit.witness_all()
    registry.path('L3', 'plan.json').write_bytes(release.canonical(dict(cohort='L3')))
    with pytest.raises(ValueError, match='open peer on L3'):
        audit.witness_all()


def test_d27_does_not_waive_a_different_panel_or_change_the_refusal(monkeypatch):
    with pytest.raises(ValueError, match='no steering'):
        registry.withdrawal('L13', 'unpriced')
    monkeypatch.setattr(registry, 'verified', lambda *args: release.canonical(dict(
        panel='L12', plan_sha256=registry.REFUSED['L12']['plan'], timed_slots=1, rejections=['bad'])))
    with pytest.raises(ValueError, match='different refusal'):
        registry.withdrawal('L12', registry.REFUSED['L12']['plan'])


def test_score_distinguishes_the_exact_terminal_witness_from_other_forecasts(monkeypatch):
    monkeypatch.setattr(registry, 'plan', lambda panel: (None, 'plan'))
    monkeypatch.setattr(registry, 'withdrawal', lambda panel, plan: {'terminal_sha256': 'locked'})
    stamp = '2026-12-18T00:49:10-08:00'
    witness = dict(committed=stamp, pushed=stamp, verified_at=stamp)
    records = {'L12': {'terminal_sha256': 'locked'}, 'L13': {'codex-tcov11': witness}}
    score.check_witnesses(records)
    with pytest.raises(ValueError, match='terminal'):
        score.check_witnesses(dict(records, L12={'terminal_sha256': 'new'}))
    with pytest.raises(ValueError, match='missing disclosure'):
        score.check_witnesses(dict(records, L13={}))
    witness['pushed'] = '2026-12-17T00:49:10-08:00'
    with pytest.raises(ValueError, match='chronology'):
        score.check_witnesses(records)


def test_receipt_must_postdate_the_last_verified_peer():
    def at(second):
        stamp = f'2026-12-17T21:35:{second:02d}-08:00'
        return dict(branch=release.OWN, committed=stamp, pushed=stamp, verified_at=stamp)

    receipt = dict(peers={'first': at(5), 'second': at(15)})
    timed.order(receipt, at(16))
    with pytest.raises(ValueError, match='follow'):
        timed.order(receipt, at(14))


def test_json_identity_is_not_last_write_wins():
    with pytest.raises(ValueError, match='duplicate'):
        release.parse(b'{"a":0, "a":1}')
