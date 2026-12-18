#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools python3 -B -m eval11.release PANEL [--issue codex-add11=SHA [codex-cover11=SHA]]"""

import argparse
from datetime import datetime
import hashlib
import json
import math
import re

from eval10 import gate
from eval10.timed import REGISTRY, blob
from eval11 import blind
from eval11.blind import OWN, files, path
from perfwave9.worker import PTQ, ROOT, committed, digest, distinct, output, require


ADD, COVER = 'codex-add11', 'codex-cover11'
XCOV, TCOV = 'codex-xcov11', 'codex-tcov11'
BUILDERS = {ADD: 'add11', COVER: 'cover11', XCOV: 'xcov11', TCOV: TCOV, 'codex-cpu11': 'cpu11', 'codex-sk11': 'sk11'}
FOLLOWUP = {'L8': (XCOV, 'x3f', 'abi3f'), 'L9': (XCOV, 'x3s', 'abi3s'), 'L11': (TCOV, 'x4t', 'abi1'),
            'L12': (TCOV, 'x4e', 'abi4m'), 'L13': (TCOV, 'x4m', 'abi4m'), 'L14': (TCOV, 'x4p', 'abi4p')}
TARIFF = {'L12', 'L13'}
CALIBRATED = {'L11', 'L12'}
BASELINE = ('F0', 'Fp', 'F2', 'F2+GA3', 'zero')
METHODS = (*BASELINE[:-1], 'Fp-reuse', 'Fp8', 'PA', 'zero')


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False) + '\n').encode()


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def parse(raw):
    return json.loads(raw, object_pairs_hook=distinct)


def forecast_path(owner, group):
    filename = f'{group.lower()}-prices' if owner == ADD else f'held-{group.lower()}'
    return f'polymorphic-tensile/graph/{BUILDERS[owner]}/{filename}.json'


def push(branch, revision):
    from eval10.release import origin_push

    require(branch in (OWN, *['origin/pt/' + owner for owner in BUILDERS]), 'unexpected publisher')
    return origin_push(branch, revision)


def observe(owner, group, revision):
    witness = push('origin/pt/' + owner, revision)
    pin = witness['revision']
    name = forecast_path(owner, group)
    raw = blob(pin, name)
    require(raw == blob(witness['verified_tip'], name), 'forecast amended')
    name_on_push = output('git', 'diff', '--name-only', '--diff-filter=A', pin + '^', pin, '--',
                          ':(top)' + name)
    require(name_on_push == name, 'forecast not new at that push')
    return dict(witness, path=name, sha256=sha(raw))


def chronology(publication):
    events = [datetime.fromisoformat(publication[key]) for key in ('committed', 'pushed', 'verified_at')]
    require(all(stamp.tzinfo for stamp in events) and events == sorted(events), 'publication chronology')
    return events


def frozen(owner, group, witness):
    pin, name = witness['revision'], witness['path']
    require(witness['branch'] == 'origin/pt/' + owner and pin == witness['observed_tip']
            and name == forecast_path(owner, group) and re.fullmatch('[0-9a-f]{40}', pin), 'unknown source')
    output('git', 'merge-base', '--is-ancestor', pin, witness['branch'])
    require(witness['committed'] == output('git', 'log', '-1', '--no-walk', '--format=%cI', pin), 'commit time')
    chronology(witness)
    registry = parse(blob(pin, REGISTRY))
    raw = blob(pin, name)
    require(sha(raw) == registry[name]['sha256'] == witness['sha256'], 'unfrozen peer forecast')
    return parse(raw)


def packet_binding(group):
    """Reconstruct the serialized endpoints locally, without a forecast, and bind the full ID → digest map."""
    from eval11 import jobs, registry

    frame, _ = registry.plan(group)
    text = path(group, 'packets.tsv').read_text()
    if group == 'A':
        images = jobs.protocol.bind(frame, text, resolve=jobs.panel.strict)
    else:
        images = jobs.typed(frame).bind(frame, text)
    return sha(canonical({case: sha(canonical(arms)) for case, arms in images.items()}))


def check_identity(row, item, methods, *, mixed=False):
    for key in ('uid', 'body', 'symbol', 'problem', 'ga', 'natural', 'parts'):
        require(item.get(key) == row[key], 'different launch: ' + key)
    require(item['comparisons'] == {'gsu_strict': {'edit': 'ST'}}, 'wrong arm order')
    endpoints = item.get('cycles', {})
    require(endpoints.keys() == {'S', 'T'} and methods[-1] == 'zero', 'missing endpoint proof')
    for values in endpoints.values():
        require(isinstance(values, list) and len(values) == len(methods) - 1 and all(
            type(value) in (int, float) and math.isfinite(value) and value > 0 for value in values), 'invalid endpoint')
        if mixed:
            require(item.get('native_fallback') == 'different_helper' and
                    values[methods.index('Fp')] == values[methods.index('F2')], 'D26: wrong native PostGSU service')
        elif row['cell']['dtype'] in ('fp8', 'bf8', 'i8', 'f32') and 'Fp' in methods:
            require(values[methods.index('F0')] == values[methods.index('Fp')], 'D7: pressure drift in endpoint')
    vector = item['delta_pct']['gsu_strict']['edit']
    require(isinstance(vector, list) and len(vector) == len(methods) and all(
        type(value) in (int, float) and math.isfinite(value) and value > -100 for value in vector), 'price vector')
    ratios = [100 * (after / before - 1) for before, after in zip(endpoints['S'], endpoints['T'], strict=True)]
    require(vector == [*ratios, 0.], 'delta does not reproduce exactly from transmitted endpoints')
    return vector


def price_module(group):
    if group == 'L14':
        return 'plain.py'
    return 'tariff.py' if group in TARIFF else 'price.py'


def extension_contract(frame, cases, baseline):
    group = frame['cohort']
    owner, extension, abi = FOLLOWUP[group]
    number = int(group[1:])
    method = 'Fp8' if group == 'L11' else 'Fp'
    contrast = {'GA2': ['F2+GA3', 'F0']} if group in TARIFF else {'GA3': [method, 'zero']}
    require(frame['forecasts'] == {owner: 'all'} and frame['extension'] == extension and frame['abi'] == abi
            and frame['primary'] == dict(seed=11000 + number, draws=10000, **contrast)
            and frame['seed'] == 9421100 + number and any('GA' + str(row['ga']) in contrast for row in cases.values()),
            'wrong extension design')
    require(len({row['code'] for row in cases.values()}) == len(cases) and not frame['history']['trimmed']['hits'],
            'unpadded alias in follow-up')
    if group == 'L14':
        descriptive = sum(row['ga'] == 3 for row in cases.values()) < 20
        require(frame.get('descriptive_only') is descriptive and all(any('GA2' in text and
                'F2+GA3 minus ' + reference in text for text in frame['secondary']) for reference in ('F0', 'zero')),
                'D27a: wrong primary threshold or GA2 contrasts')
    for row in cases.values():
        cell = row['cell']
        require(cell['arch'] == 'gfx942' and cell['batch'] == 1 and row['ga'] in (2, 3), 'unexpected follow-up regime')
        if group == 'L8':
            require(cell['dtype'] == cell['dtypeB'] == row['out'] == 'f32' and not row['swizzle'], 'not Float')
        elif group == 'L9':
            require(row['layout'] == 'TN' and row['swizzle'] in ('A', 'B') and cell['dtype'] == cell['dtypeB']
                    and cell['dtype'] in ('bf16', 'f16', 'fp8'), 'not a swizzled operand')
        elif group == 'L11':
            require((cell['dtype'], cell['dtypeB'], row['out'], row['layout']) == ('fp8', 'bf8', 'bf16', 'TN'),
                    'not explicit F8/B8 TN')
        elif group == 'L14':
            require(row['extension'] == extension and row['logic_file'].startswith('gfx942/Equality/')
                    and row['epilogue'] == 'plain' and not any(row[key] for key in ('scale_ab', 'scale_cd', 'bias'))
                    and cell['dtype'] == cell['dtypeB'] == row['out'] and row['out'] in ('f16', 'bf16', 'f32'),
                    'D27a: not plain storage')
        elif group in TARIFF:
            require(row['extension'] == extension and (row['ga'], row['natural'], row['parts']) == (2, 1, 2),
                    'not a GA2 addition')
            if group == 'L12':
                require(row['logic_file'].startswith('gfx942/Equality/') and cell['dtype'] == 'fp8'
                        and cell['dtypeB'] in ('fp8', 'bf8') and row['epilogue'] in ('ab', 'bias', 'full', 'plain')
                        and row['scale_ab'] in ('', 'Scalar'), 'not S17 FNUZ Equality')
            else:
                require({cell['dtype'], cell['dtypeB']} == {'f16', 'fp8'} and row['out'] == 'f16'
                        and row['epilogue'] in ('full', 'plain'), 'not D26 mixed Half MAC')
    if group in CALIBRATED:
        baseline.update(('Fp-reuse', 'Fp8'))


def project(frame, plan_sha, packets_sha, documents, binding):
    """Validate independently published vectors. Never complete a missing forecast or choose a kernel."""
    cases = {row['id']: row for row in frame['rows']}
    require(len(cases) == len(frame['rows']) and documents.keys() == frame['forecasts'].keys(), 'incomplete panel')
    prices = {case: {} for case in cases}
    packets, endpoints = {}, {}
    local = frame['cohort'] == 'GF'
    gradient = frame['cohort'] == 'L7'
    mixed = frame['cohort'] == 'L13'
    baseline = {'F0', 'zero'} if local else set(BASELINE)
    if frame['cohort'] in FOLLOWUP:
        extension_contract(frame, cases, baseline)
    if local:
        require(frame['forecasts'] == {ADD: 'all'} and frame['primary']['GA2'] == ['F0', 'zero']
                and all(row['ga'] == 2 and row['stored'] == -1 and row['cell']['arch'] == 'gfx1201'
                        and row['cell']['dtype'] in ('f16', 'bf16') for row in cases.values()), 'wrong GF contract')
    if frame.get('cohort') == 'L4':
        require(frame['primary']['GA3'] == ['Fp8', 'F0'], 'D16: wrong L4 primary')
        baseline.update(('Fp-reuse', 'Fp8'))
    if gradient:
        require(frame['primary'] == dict(GA2=['F2+GA3', 'Fp'], seed=11017, draws=10000)
                and frame['forecasts'] == {COVER: 'all'} and frame['abi'] == 'abi2g'
                and frame['outputs'] == ['D', 'dBias(B)'] and frame['seed'] == 9421107,
                'D18: wrong L7 contract')
    for owner, scope in frame['forecasts'].items():
        document = documents[owner]
        require(document['cohort'] == frame['cohort'] and document['plan_sha256'] == plan_sha
                and document['packets_sha256'] == packets_sha,
                'different forecast inputs')
        methods = document['methods']
        if frame['cohort'] in FOLLOWUP:
            require(set(methods) == baseline, 'missing or extra extension method')
        if local:
            require(methods == ['F0', 'zero'], 'GF accepts only native F0 and zero')
        if frame['cohort'] in ('L5', 'L6', 'L7'):
            require(owner == COVER and set(methods) == set(BASELINE), 'no pressure transfer or PA on X2')
        required = baseline.copy() if scope == 'all' else set()
        if owner == ADD and not local:
            required.add('PA')
        require(scope in ('additions', 'all') and (scope != 'additions' or methods == ['PA', 'zero'])
                and len(set(methods)) == len(methods)
                and required <= set(methods) <= set(METHODS) and ('PA' not in methods or owner == ADD),
                'missing or unexpected method')
        expected = {case for case, row in cases.items() if scope == 'all' or row['natural'] == 1}
        require(expected == document['rows'].keys() and not document.get('refusals'), 'forecast population')
        for case in expected:
            row, item = cases[case], document['rows'][case]
            vector = check_identity(row, item, methods, mixed=mixed)
            if gradient:
                require((row['ga'], row['natural'], row['parts']) == (2, 1, 2) and row['gradient'] == 'B'
                        and row['cell']['dtype'] == row['cell']['dtypeB'] == row['out'] == 'bf16'
                        and item['native_fallback'] == 'different_helper' and all(
                        values[methods.index('F2')] == values[methods.index('Fp')] <= values[methods.index('F2+GA3')]
                        for values in item['cycles'].values()), 'D18: wrong BF16 protected native endpoint')
            require(packets.setdefault(case, item['packets_sha256']) == item['packets_sha256'], 'peer packet disagreement')
            for method, before, after in zip(methods[:-1], item['cycles']['S'], item['cycles']['T'], strict=True):
                require(endpoints.setdefault((case, method), (before, after)) == (before, after), 'peer endpoint disagreement')
            for method, value in zip(methods, vector):
                require(prices[case].setdefault(method, value) == value, 'peer comparator disagreement')
    require(sha(canonical(packets)) == binding, 'forecast does not bind the serialized arm pair')
    for case, values in prices.items():
        require(baseline <= values.keys() and values['zero'] == 0, 'missing comparator or nonzero null')
        if not mixed and cases[case]['cell']['dtype'] in ('fp8', 'bf8', 'i8', 'f32'):
            require(values['Fp'] == values['F0'], 'D7: pressure must be inactive outside half and bfloat')
    return prices


def inputs(group):
    tools = ('eval10/timed', 'eval10/score', 'eval10/audit', 'eval10/report', 'perfwave9/trace', 'perfwave9/noise',
             'perfwave9/score', 'eval11/release', 'eval11/timed', 'eval11/audit', 'eval11/score')
    records = ('kernels', 'screen', 'disjoint', 'gate')
    if group == 'L15':
        tools += ('eval11/stream_release', 'eval11/registry')
        records = ('gate',)
    return [*files(group), PTQ, ROOT / 'tools/eval11/suite.sh', *(ROOT / 'tools' / (name + '.py') for name in tools),
            *(path(group, name + '.json') for name in records)]


def staged(group, pin=None):
    return {file.relative_to(ROOT).as_posix(): (sha(blob(pin, file.relative_to(ROOT.parent))) if pin else digest(file))
            for file in inputs(group)}


def wave_evidence(frame, document, registration):
    group = frame['cohort']
    directory = ('plan.json', 'kernels.json', 'screen.json', 'packets.tsv', 'jobs.json', 'gate.json')
    require(document['registration'] == registration['revision'] and document['peer_sha256'] ==
            {name: digest(path(group, name)) for name in directory}, 'peer admitted different gates or inputs')
    coverage, history = document['coverage'], frame['history']
    require(coverage['joint_sha256'] == history['closure_sha256'] and not any(coverage['hits'].values())
            and coverage['proof_ledgers'] == history['proof_ledgers'] and coverage['predecessors'] == history['predecessors']
            and coverage['bodies'] == len(frame['rows']), 'different independent alias closure')
    definition = price_module(group)
    require(document['wrapper'].get(definition) == frame['prerequisite']['price_sha256'] and
            all(document['primary'][key] == value for key, value in frame['primary'].items()), 'changed price or primary')
    if group in FOLLOWUP:
        require(coverage['binding'] == registration['bound_arms_sha256'] and coverage['trimmed'] == history['trimmed']
                and coverage['proofs_sha256'] == history['proof_ledger_sha256'] and
                document['wrapper'][definition] == registration['price_sha256'] and
                document['secondaries'] == frame['secondary'], 'changed proof, method, contrast or binding')
        if group in CALIBRATED:
            require(document['calibration'] == frame['calibration'] and frame['calibration']['sha256'] ==
                    '1c4fc138dbaee20dcce165438159cd087feb07fade6a2e9b477c4b2e32aa9c4b', 'different L4 clock')
        else:
            require('calibration' not in document and 'calibration' not in frame, 'no clock transfer to this extension')
    elif group == 'L4':
        require(document.get('calibration') == frame['calibration'], 'different FP8 calibration')
    else:
        require('calibration' not in document and document['wrapper']['secondary.py'] == registration['secondary_sha256'],
                'changed secondary model or transferred calibration')
    if group == 'L7':
        require(document['wrapper']['gradient.py'] == frame['prerequisite']['gradient_sha256'] ==
                registration['gradient_sha256'], 'D18: gradient definition changed')


def contract(group, peers, registration, pin=None):
    if group == 'L15':
        from eval11 import stream_release

        return stream_release.contract(peers, registration, staged(group, pin))
    frame = gate.read(path(group, 'plan.json'))
    jobs = gate.read(path(group, 'jobs.json'))
    gate_data = gate.read(path(group, 'gate.json'))
    plan_sha, packet_sha = digest(path(group, 'plan.json')), digest(path(group, 'packets.tsv'))
    scans = gate.read(path(group, 'disjoint.json'))
    require(scans['sources'][group] == plan_sha and scans['hits'] and not any(
        any(counts.values()) for counts in scans['hits'].values()), 'invalid disjointness certificate')
    if scans.get('schema') == 'eval11/disjoint/2':
        target = group + ' vs '
        require({key for key in scans['hits'] if key.startswith(target)} ==
                {target + name for name in scans['cardinality'] if name != group} and
                not any(group in key.split(' vs ') for key in scans['post_disclosure']), 'missing prospective comparison')
    require(frame['cohort'] == group and registration['branch'] == OWN and jobs['registration'] == registration['revision']
            and frame['kernels_sha256'] == digest(path(group, 'kernels.json'))
            and frame['screen_sha256'] == digest(path(group, 'screen.json'))
            and jobs['plan_sha256'] == plan_sha and jobs['build']['packets_sha256'] == packet_sha
            and jobs['replicate'] == frame['replicate'] and gate_data['run']['jobs_sha256'] == digest(path(group, 'jobs.json'))
            and gate_data['rows'].keys() == jobs['jobs'].keys() == {row['id'] for row in frame['rows']}, 'gate inputs')
    require(all(not item['pairs'] and not item['failed'] and item['gates'].keys() == {'S', 'T'} and
                all(len(values) == 4 and all(code == 8 for code, bits in values) for values in item['gates'].values())
                for item in gate_data['rows'].values()) and not gate_data['replicates'], 'blind admission required')
    registered = chronology(registration)[1]
    require(peers and all(registered <= chronology(peer)[1] for peer in peers.values()), 'forecast before registration')
    documents = {owner: frozen(owner, group, peer) for owner, peer in peers.items()}
    if group in ('L4', 'L5', 'L6', 'L7'):
        wave_evidence(frame, documents[COVER], registration)
    if group in FOLLOWUP:
        wave_evidence(frame, documents[FOLLOWUP[group][0]], registration)
    prices = project(frame, plan_sha, packet_sha, documents, registration['bound_arms_sha256'])
    methods = [name for name in METHODS if any(name in values for values in prices.values())]
    return dict(schema='eval11/release/1', panel=group, decision='released', registration=registration, peers=peers,
                plan_sha256=plan_sha, packets_sha256=packet_sha, staged=staged(group, pin), replicate=jobs['replicate'],
                primary=frame['primary'], secondary=frame['secondary'], methods=methods, rows=prices)


def check(group, pin=None):
    file = path(group, 'release.json')
    raw = file.read_bytes()
    if pin:
        require(raw == blob(pin, file.relative_to(ROOT.parent)) and
                parse(blob(pin, REGISTRY))[file.relative_to(ROOT.parent).as_posix()]['sha256'] == sha(raw),
                'changed historical receipt')
        for source in inputs(group):
            if source.suffix in ('.json', '.tsv'):
                require(source.read_bytes() == blob(pin, source.relative_to(ROOT.parent)), 'changed registered input')
    else:
        output(PTQ, 'check-frozen', file)
        for source in inputs(group):
            committed(source)
    record = parse(raw)
    require(raw == canonical(contract(group, record['peers'], record['registration'], pin)), 'forecast projection changed')
    expected = canonical(edit(record))
    graph = edit_file(group)
    require((blob(pin, graph.relative_to(ROOT.parent)) if pin else graph.read_bytes()) == expected, 'graph projection drift')
    if not pin:
        committed(graph)
    return record


def edit_file(group):
    return ROOT / f'graph/edits/codex-eval11-{group.lower()}.json'


def edit(receipt, measured=None):
    group = receipt['panel']
    if group == 'L15':
        from eval11 import stream_release

        return stream_release.edit(receipt, measured)
    stem = 'graph/eval11/' + group.lower() + '-'
    evidence = [stem + name for name in ('screen.json', 'disjoint.json', 'gate.json', 'packets.tsv', 'release.json')]
    if measured:
        evidence.extend(stem + name for name in ('commitment.json', 'trace.json', 'score.json'))
    record = dict(schema='eval11/edit/1', architecture='gfx942', panel=stem + 'plan.json',
                regime=f'{group}: static incumbent, 304 CUs, 750 W, strict USO1 on both arms; GA2 post or GA3 inline',
                nodes=['USO', 'GlobalSplitU', 'SummationSplit', 'WORKSPACE', 'GRID_FILL', 'REDUCTION_TRAFFIC',
                       'EXTRA_LAUNCH', 'TIME'], structural_changes=[],
                edges=['req:SummationSplit->WORKSPACE', 'perf:SummationSplit->GRID_FILL', 'perf:GRID_FILL->TIME',
                       'perf:SummationSplit->REDUCTION_TRAFFIC', 'perf:REDUCTION_TRAFFIC->TIME',
                       'perf:SummationSplit->EXTRA_LAUNCH', 'perf:EXTRA_LAUNCH->TIME'],
                ops=dict(gsu_strict='Set GlobalSplitU=2 if S auto=1 else 1. No body, tile, layout or problem change.'),
                predicted_delta=dict(file=stem + 'release.json', sha256=sha(canonical(receipt)),
                                     key='rows[case][method]', units='100 * (T / S - 1)', methods=receipt['methods'],
                                     path='GlobalSplitU -> SummationSplit -> GRID_FILL, REDUCTION_TRAFFIC, EXTRA_LAUNCH -> TIME',
                                     original={name: item['revision'] for name, item in receipt['peers'].items()},
                                     backend='Peer Origami endpoint deltas; zero is the null, not a kernel choice.'),
                measured_delta=measured, evidence=evidence + ['notes/codex-eval11.md'],
                recovery=dict(cost='S/T workspace and helper launches in serialized packets',
                              decision='Report S9.4 only. No substitution, tuning or dispatch change.'))
    if group == 'L7':
        record.update(regime='L7: gfx942 BF16 NT GA2 gradient from B, 304 CUs, 750 W, batch 1, both outputs checked',
                      ops=dict(gsu_strict='Force GSU 1 to 2 on the same USO1 incumbent including native PostGSU.'))
        record['nodes'].append('BIAS_GRADIENT_B')
        record['edges'].append('req:BIAS_GRADIENT_B->WORKSPACE')
        record['recovery']['cost'] = 'Two padded FP32 tile planes + 8*N bias scratch bytes. Bias cost not separately priced.'
    if group in FOLLOWUP:
        record['regime'] += '; ' + {'L8': 'native Float 16x16x4, not XF32',
                                   'L9': 'TN swizzled input; packing excluded from both endpoints',
                                   'L11': 'TN explicit FNUZ F8/B8 to BF16; unchanged L4 clock',
                                   'L12': 'FNUZ Equality, GA2 additions; unchanged L4 clock',
                                   'L13': 'mixed F8/Half storage, Half MAC, GA2 additions; no FNUZ clock',
                                   'L14': 'plain Equality Half, BF16 or XF32 MAC; no XF32 pressure clock'}[group]
    if group in TARIFF:
        record['ops']['gsu_strict'] = 'Force GSU 1 to 2 on the same USO1 incumbent with native PostGSU.'
    return record


def issue(group, pairs):
    require(not path(group, 'commitment.json').exists(), 'panel already acquired')
    for source in inputs(group):
        committed(source)
    roles = distinct([pair.split('=', 1) for pair in pairs])
    require(roles.keys() == gate.read(path(group, 'plan.json'))['forecasts'].keys(), 'missing open peer')
    registration = push(OWN, blind.registration(group, gate.read(path(group, 'jobs.json'))))
    if group != 'L15':
        registration['bound_arms_sha256'] = packet_binding(group)
    if group == 'L4':
        from eval11 import calibration

        control = gate.read(path(group, 'plan.json'))['calibration']
        registration['calibration_witness'] = calibration.check_at_issue(control, registration)
    peers = {owner: observe(owner, group, revision) for owner, revision in roles.items()}
    if group == 'L15':
        from eval11 import stream_release

        registration.update(stream_release.witness(peers))
    if group in FOLLOWUP:
        owner = FOLLOWUP[group][0]
        frame = gate.read(path(group, 'plan.json'))
        definition = f'polymorphic-tensile/tools/{owner.removeprefix("codex-")}/{price_module(group)}'
        pin = frame['prerequisite']['price_definition']
        output('git', 'merge-base', '--is-ancestor', pin, peers[owner]['revision'])
        require(pin == frame['cover_revision'] and blob(pin, definition) == blob(peers[owner]['revision'], definition),
                'changed price after registration')
        registration['price_sha256'] = sha(blob(pin, definition))
    if group in ('L5', 'L6', 'L7'):
        from eval11.extensions import SECONDARY

        definition = 'polymorphic-tensile/tools/cover11/secondary.py'
        expected = blob(SECONDARY, definition)
        require(blob(peers[COVER]['revision'], definition) == expected, 'X2 implementation changed')
        registration['secondary_sha256'] = sha(expected)
    if group == 'L7':
        from eval11.extensions import GRADIENT_PRICE

        definition = 'polymorphic-tensile/tools/cover11/gradient.py'
        expected = blob(GRADIENT_PRICE, definition)
        require(blob(peers[COVER]['revision'], definition) == expected, 'D18 gradient implementation changed')
        registration['gradient_sha256'] = sha(expected)
    if group == 'L3':
        from eval11 import calibration

        registration['pressure_definition'] = calibration.definition(peers[COVER])
        anchor = gate.read(path('A', 'release.json'))['peers'][ADD]
        parent = frozen(ADD, 'A', anchor)
        transfer = frozen(ADD, group, peers[ADD])
        require(transfer['anchor'] == anchor['revision'] and transfer['anchor_sha256'] == anchor['sha256']
                and transfer['build'] == parent['build'] and transfer['rates'] == parent['rates'], 'different PA model')
        registration['pa_anchor'] = anchor['revision']
    receipt = contract(group, peers, registration)
    file = path(group, 'release.json')
    with file.open('xb') as stream:
        stream.write(canonical(receipt))
    with edit_file(group).open('xb') as stream:
        stream.write(canonical(edit(receipt)))
    output(PTQ, 'freeze', file)
    return receipt


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('group')
    parser.add_argument('--issue', nargs='+')
    args = parser.parse_args()
    receipt = issue(args.group, args.issue) if args.issue else check(args.group)
    print(receipt['panel'], len(receipt['rows']), receipt['methods'], sha(canonical(receipt)))
