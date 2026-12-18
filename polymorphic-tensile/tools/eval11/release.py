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
from eval11.blind import OWN, files, path
from perfwave9.worker import PTQ, ROOT, committed, digest, distinct, output, require


ADD, COVER = 'codex-add11', 'codex-cover11'
BUILDERS = {ADD: 'add11', COVER: 'cover11'}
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


def check_identity(owner, row, item, methods):
    require(item['uid'] == row['uid'] and item['body'] == row['body'], 'forecast incumbent')
    for key in ('symbol', 'problem', 'ga', 'natural', 'parts'):
        if key in item:
            require(item[key] == row[key], 'different launch: ' + key)
    if owner == COVER and row['cell']['dtype'] in ('fp8', 'bf8'):
        endpoints = item.get('cycles', {})
        require(endpoints.keys() == {'S', 'T'} and methods[-1] == 'zero', 'missing scalar endpoint proof')
        for values in endpoints.values():
            require(len(values) == len(methods) - 1 and all(type(value) in (int, float) and math.isfinite(value)
                    and value > 0 for value in values) and values[methods.index('F0')] == values[methods.index('Fp')],
                    'D7: pressure drift in endpoint')


def project(frame, plan_sha, packets_sha, documents):
    """Validate independently published vectors. Never complete a missing forecast or choose a kernel."""
    cases = {row['id']: row for row in frame['rows']}
    require(len(cases) == len(frame['rows']) and documents.keys() == frame['forecasts'].keys(), 'incomplete panel')
    prices = {case: {} for case in cases}
    baseline = set(BASELINE)
    if frame.get('cohort') == 'L4':
        baseline.remove('F2')
        baseline.update(('Fp-reuse', frame['primary']['GA3'][0]))
    for owner, scope in frame['forecasts'].items():
        document = documents[owner]
        require(document['plan_sha256'] == plan_sha and document['packets_sha256'] == packets_sha,
                'different forecast inputs')
        methods = document['methods']
        required = baseline.copy() if scope == 'all' else set()
        if owner == ADD:
            required.add('PA')
        require(scope in ('additions', 'all') and len(set(methods)) == len(methods)
                and required <= set(methods) <= set(METHODS) and ('PA' not in methods or owner == ADD),
                'missing or unexpected method')
        expected = {case for case, row in cases.items() if scope == 'all' or row['natural'] == 1}
        require(expected == document['rows'].keys() and not document.get('refusals'), 'forecast population')
        for case in expected:
            row, item = cases[case], document['rows'][case]
            check_identity(owner, row, item, methods)
            vector = item['delta_pct']['gsu_strict']['edit']
            require(isinstance(vector, list) and len(vector) == len(methods) and all(
                type(value) in (int, float) and math.isfinite(value) and value > -100 for value in vector), 'price vector')
            for method, value in zip(methods, vector):
                require(prices[case].setdefault(method, value) == value, 'peer comparator disagreement')
    for case, values in prices.items():
        require(baseline <= values.keys() and values['zero'] == 0, 'missing comparator or nonzero null')
        if cases[case]['cell']['dtype'] in ('fp8', 'bf8'):
            require(values['Fp'] == values['F0'], 'D7: pressure must be inactive on fp8')
    return prices


def inputs(group):
    tools = ('eval10/timed', 'eval10/score', 'eval10/audit', 'eval10/report', 'perfwave9/trace', 'perfwave9/noise',
             'perfwave9/score', 'eval11/release', 'eval11/timed', 'eval11/audit', 'eval11/score')
    return [*files(group), PTQ, ROOT / 'tools/eval11/suite.sh', *(ROOT / 'tools' / (name + '.py') for name in tools),
            *(path(group, name + '.json') for name in ('kernels', 'screen', 'disjoint', 'gate'))]


def staged(group, pin=None):
    return {file.relative_to(ROOT).as_posix(): (sha(blob(pin, file.relative_to(ROOT.parent))) if pin else digest(file))
            for file in inputs(group)}


def contract(group, peers, registration, pin=None):
    frame = gate.read(path(group, 'plan.json'))
    jobs = gate.read(path(group, 'jobs.json'))
    gate_data = gate.read(path(group, 'gate.json'))
    plan_sha, packet_sha = digest(path(group, 'plan.json')), digest(path(group, 'packets.tsv'))
    scans = gate.read(path(group, 'disjoint.json'))
    require(scans['sources'][group] == plan_sha and scans['hits'] and not any(
        any(counts.values()) for counts in scans['hits'].values()), 'invalid disjointness certificate')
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
    prices = project(frame, plan_sha, packet_sha, documents)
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
    stem = 'graph/eval11/' + group.lower() + '-'
    evidence = [stem + name for name in ('screen.json', 'disjoint.json', 'gate.json', 'packets.tsv', 'release.json')]
    if measured:
        evidence.extend(stem + name for name in ('commitment.json', 'trace.json', 'score.json'))
    return dict(schema='eval11/edit/1', architecture='gfx942', panel=stem + 'plan.json',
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


def issue(group, pairs):
    require(not path(group, 'commitment.json').exists(), 'panel already acquired')
    for source in inputs(group):
        committed(source)
    roles = distinct([pair.split('=', 1) for pair in pairs])
    require(roles.keys() == gate.read(path(group, 'plan.json'))['forecasts'].keys(), 'missing open peer')
    registration = push(OWN, gate.read(path(group, 'jobs.json'))['registration'])
    if group == 'L4':
        control = gate.read(path(group, 'plan.json'))['calibration']
        profiles = push('origin/pt/' + COVER, control['revision'])
        require(chronology(profiles)[1] <= chronology(registration)[1], 'calibration choice after registration')
        registration.update(calibration_witness=profiles)
    peers = {owner: observe(owner, group, revision) for owner, revision in roles.items()}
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
