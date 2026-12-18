#!/usr/bin/env python3
"""Usage: tools/cover11/cpu.sh python3 -m cover11.admit {L3,L4,L5,L6,L7} EVALUATOR_GATE_COMMIT [--write]."""

import argparse
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from math import ceil
import re

from cover11 import census, coverage, inventory, proof, wire
from detaxis.registry import expand
from eval10 import library
from eval10.panel import attach_kernels, category
from ga3_10.roster import blob
from graph_origami.evidence import git, parse, require, sha, verified
from perfwave9 import inventory as previous_inventory
from perfwave9.panel import IDENTITY, compact, save
from perfwave9.panel_d import token
from perfwave9.trace import metadata


HISTORY = 'c5ca8bf2ddae8acd1c26e46321e298862b2a8b90177fd2e36c2c689f625ef940'
FIRST = 'f702986ac7c1205d57e185281543be81524d7882e963f7a2cf0476b982a9d5c3'
EXTENSIONS = {'L3': 'x1', 'L4': 'x1', 'L5': 'x2v', 'L6': 'x2i', 'L7': 'x2g'}
DEFINITION = 'd711bbb93e656cee7690b894b5cb04f84e202727'
SECONDARY = 'e5dd3c8d66456fb98c03d527994c800cb6c139de'
WAVE = '8e5efbf466e9b4bff7621bff256de0ed9e5f4d12'
GRAD_RELEASE = 'c9ac5a9fdf8fba8ab39114cff83ca56fcefa7115'
GRADIENT = 'd90d1e612caa13cf11b6d270876f003536d1dde2'
DISCLOSURE = 'b05982c6137e70973a2b60c4a26848ababe3a61f'
FILES = ('plan.json', 'kernels.json', 'screen.json', 'packets.tsv', 'jobs.json', 'gate.json')


def replicas(rows, group):
    strata = defaultdict(list)
    for row in rows:
        rank = sha(f"pw11-{group}-replicate:{row['uid']}".encode('ascii'))
        strata[row['noise_cell']].append((rank, row['id']))
    return sorted(case for cell in strata.values() for _, case in sorted(cell)[:max(2, ceil(len(cell) / 10))])


def proof_set(group):
    if group == 'L3':
        return ('x1',)
    if group in ('L4', 'L5', 'L6'):
        return ('x1', 'x2i', 'x2v')
    require(group == 'L7', 'unknown proof wave')
    return ('x1', 'x2g', 'x2i', 'x2v')


def exclusions(frame):
    group = frame['cohort']
    target = EXTENSIONS[group]
    revision = frame['cover_revision']
    git('merge-base', '--is-ancestor', revision, 'origin/pt/codex-cover11')
    source = sha(verified(census.OUTPUT, revision))
    signatures, reports, proofs = {}, {}, {}
    for extension in proof_set(group):
        raw = verified(census.OUT / (extension + '-exclusions.json'), revision)
        if group == 'L7':
            require(raw == verified(census.OUT / (extension + '-exclusions.json'), GRAD_RELEASE),
                    'changed C39 proof release')
        report = parse(raw)
        require(report['extension'] == extension and report['source'] == source == frame['census_sha256'],
                'wrong coverage ledger')
        manifests, rows, _, checks = coverage.proofs(extension)
        require(rows == report['proofs'] and set(manifests) == set(report['releases'])
                and checks == report['proof_sha256'], 'changed proof gate or dispatch')
        if extension == target:
            require(manifests == frame['releases'], 'not the exposed release directory')
        for tag, item in checks.items():
            size = len(parse((census.OUT / (tag + '-plan.json')).read_bytes())['rows'])
            proofs[tag] = dict(rows=size, **{name: item[name] for name in ('plan', 'jobs', 'gate')})
        signatures[extension], reports[extension] = sha(raw), report
    ledger = frame['history']
    require(ledger['proof_ledger_sha256'] == signatures[target] and ledger['proofs'] == proofs
            and ledger['proof_rows'] == sum(len(report['proofs']) for report in reports.values()),
            'wrong exposure set')
    if group != 'L3':
        require(ledger['proof_ledgers'] == signatures, 'incomplete joint exclusions')
    return reports, signatures


def history(revision, reports, frame, registration):
    previous = blob('graph/eval11/history.json', revision)
    first = blob('graph/eval11/a-plan.json', revision)
    require(sha(previous) == HISTORY and sha(first) == FIRST, 'earlier exposure registry changed')
    book = parse(previous)
    require(sha(compact(book['keys'])) == book['keys_sha256'], 'exposure key drift')
    blocked = defaultdict(set, {field: set(values) for field, values in book['keys'].items()})
    incumbents = parse(first)['rows']
    predecessors = frame['history']['predecessors']
    require(set(predecessors) == {f'L{index}' for index in range(3, int(frame['cohort'][1:]))},
            'wrong predecessor panels')
    for group, expected in predecessors.items():
        prefix = 'graph/eval11/' + group.lower() + '-'
        raw = blob(prefix + 'plan.json', registration)
        earlier = parse(raw)
        digests = dict(plan=sha(raw))
        if group == 'L3':
            digests['gate'] = sha(blob(prefix + 'gate.json', revision))
            audit = parse(verified(census.OUT / 'l3-admission.json', 'HEAD'))
            require(all(audit['peer_sha256'][name + '.json'] == digest for name, digest in digests.items()),
                    'changed L3 exposure')
        else:
            ledgers = {name: frame['history']['proof_ledgers'][name] for name in proof_set(group)}
            require(earlier['cover_revision'] == WAVE and earlier['history']['proof_ledgers'] == ledgers,
                    'mixed proof waves')
        if frame['cohort'] == 'L7':
            prior = parse(verified(census.OUT / (group.lower() + '-admission.json'), GRAD_RELEASE))
            for slot in ('plan.json', 'gate.json'):
                original = sha(blob(prefix + slot, DISCLOSURE))
                require(original == prior['peer_sha256'][slot] == sha(blob(prefix + slot, revision)),
                        'changed prior registration or gate')
                if slot == 'gate.json':
                    digests['gate'] = original
        require(earlier['cohort'] == group and expected == digests and raw == blob(prefix + 'plan.json', revision),
                'changed predecessor exposure')
        incumbents.extend(earlier['rows'])
    for field in (*IDENTITY, 'macro'):
        blocked[field].update(token(row, field) for row in incumbents)
    for report in reports.values():
        for field in IDENTITY:
            blocked[field].update(report['keys'][field])
    return blocked


def primary(group, calibration):
    if group == 'L7':
        require(calibration is None, 'no new pressure calibration on L7')
        return dict(seed=11017, draws=10000, GA2=['F2+GA3', 'Fp'])
    if group in ('L3', 'L5', 'L6'):
        require(calibration is None, 'no pressure calibration on ' + group)
        return dict(seed=11000 + int(group[1:]), draws=10000, GA3=['Fp', 'zero'])
    require(group == 'L4' and calibration is not None, 'missing L4 calibration decision')
    profile = calibration['profile']
    arm = 'Fp8' if profile is not None else 'Fp-reuse'
    require(profile in (None, 'graph/cover11/fp8-array-rates.json') and calibration['primary'] == arm,
            'wrong pressure arm or profile')
    return dict(seed=11004, draws=10000, GA3=[arm, 'F0'])


def disjoint(rows, blocked):
    require(rows and len(rows) == len({row['id'] for row in rows}), 'duplicate or empty identity set')
    counts = {}
    for field in IDENTITY:
        values = {token(row, field) for row in rows}
        require(len(values) == len(rows) and not values.intersection(blocked[field]), 'duplicate or exposed ' + field)
        counts[field] = len(blocked[field])
    return dict(excluded=counts, hits={field: 0 for field in IDENTITY},
                closed_sha256=sha(compact({field: sorted(blocked[field]) for field in IDENTITY})))


def identities(items):
    return [dict(recipe={key: item['recipe'][key] for key in ('uid', 'index', 'symbol_sha256')},
                 release=item['release'], macro=item['macro'], abi=dict(body=item['abi']['body']))
            for item in items.values()]


def old_tables(revision):
    manifests = parse(blob('graph/eval11/a-plan.json', revision))['releases']
    result = []
    for job in previous_inventory.tables(library.RELEASES):
        header, items, _ = library.source(job)
        require(manifests[job[0]]['tables'][job[2]] == header, 'different old release')
        result.extend(identities(items))
    return result


def witness(args):
    job, report, picked = args
    name, _, prefix = job
    header, items, choices = inventory.load(job)
    require(all(report[key] == value for key, value in header.items()) and
            report['index'] == sha((inventory.CACHE / name / (prefix + '.mpk')).read_bytes()), 'changed index')
    selected = {(tuple(row['cell'][key] for key in ('M', 'N', 'batch', 'K')), row['index']): (row, kernel)
                for row, kernel in picked}
    matches = 0
    if selected:
        for shape, index in choices:
            pick = selected.get((tuple(shape), index))
            if pick is None:
                continue
            row, kernel = pick
            source = items[index]
            require(all(kernel[key] == value for key, value in source.items())
                    and inventory.schedule(source, None) is None, 'unbound incumbent or schedule')
            reason, original = inventory.candidate(shape, source, defaultdict(set))
            require(reason == 'eligible' and row['logic_file'] == 'gfx942/GridBased/' + header['file']
                    and all(row[key] == value for key, value in original.items()
                            if key not in ('id', 'stratum', 'novel_macro')), 'changed exact problem')
            matches += 1
    require(matches == len(selected) == len(picked), 'missing or duplicate exact key')
    return matches, identities(items)


def crosswalk(frame, reports, blocked, revision):
    selected = defaultdict(list)
    for row in frame['rows']:
        kernel = frame['kernels'][row['uid']]
        selected[row['release'], kernel['table']].append((row, kernel))
    releases = {name: item for report in reports.values() for name, item in report['releases'].items()}
    work = [(job, releases[job[0]]['tables'][job[2]], selected[job[0], job[2]])
            for job in inventory.tables(sorted(releases))]
    kernels, count = [], 0
    with ProcessPoolExecutor(max_workers=3) as pool:
        for matches, identities in pool.map(witness, work):
            count += matches
            kernels.extend(identities)
    total = sum(report['totals']['solutions'] for report in reports.values())
    require(count == len(frame['rows']) and len(kernels) == total, 'unbound directory')
    kernels.extend(old_tables(revision))
    expand(kernels, blocked)
    digest = sha(compact({field: sorted(values) for field, values in blocked.items()}))
    history = frame['history']
    require(history['alias_entries'] == len(kernels) and history['closure_sha256'] == digest
            and history['after_closure'] == {field: len(values) for field, values in blocked.items()},
            'evaluator and independent alias closures disagree')
    return dict(disjoint(frame['rows'], blocked), joint_sha256=digest)


def check_gradient(frame):
    prerequisite = frame['prerequisite']
    require(frame['extension'] == 'x2g' and frame['forecasts'] == {'codex-cover11': 'all'}
            and frame['outputs'] == ['D', 'dBias(B)'] and frame['cover_revision'] == GRAD_RELEASE
            and prerequisite['secondary_definition'] == SECONDARY and prerequisite['gradient_definition'] == GRADIENT
            and prerequisite['gradient_sha256'] == sha(verified('tools/cover11/gradient.py', GRADIENT))
            and all((row['ga'], row['natural'], row['parts']) == (2, 1, 2) for row in frame['rows']),
            'not the D18 gradient contract')


def registration(group, peer):
    require(re.fullmatch('[0-9a-f]{11,40}', peer), 'expected evaluator gate commit')
    revision = git('rev-parse', '--verify', peer + '^{commit}')
    git('merge-base', '--is-ancestor', revision, 'origin/pt/codex-eval11')
    prefix = 'graph/eval11/' + group.lower() + '-'
    data = {name: blob(prefix + name, revision) for name in FILES}
    frame = parse(data['plan.json'])
    require(frame['primary'] == primary(group, frame.get('calibration')) and frame['edit'] == 'gsu_strict'
            and frame['abi'] == wire.abi(frame) and wire.extension(frame) == EXTENSIONS[group]
            and frame['seed'] == 9421100 + int(group[1:]), 'wrong typed split contract')
    if group == 'L7':
        check_gradient(frame)
        git('merge-base', '--is-ancestor', DISCLOSURE, revision)
    elif group != 'L3':
        require(frame['extension'] == EXTENSIONS[group] and frame['forecasts'] == {'codex-cover11': 'all'}
                and frame['cover_revision'] == WAVE and frame['prerequisite']['secondary_definition'] == SECONDARY,
                'not the joint registration')
    require(0 < len(frame['rows']) <= frame['limit'] == 2000 and all(
        row['noise_cell'] == category(row) and row['id'] == 'pw11-' + sha(compact([
            frame['seed'], row['uid'], row['problem']]))[:16] for row in frame['rows']), 'changed case or stratum')
    require(frame['cohort'] == group and frame['history']['registry_sha256'] == HISTORY
            and frame['screen_sha256'] == sha(data['screen.json']) and frame['replicate'] == replicas(frame['rows'], group),
            'wrong panel, screen, registry or repeat set')
    attach_kernels(frame, data['kernels.json'])
    jobs, gate = parse(data['jobs.json']), parse(data['gate.json'])
    pin = jobs['registration']
    require(re.fullmatch('[0-9a-f]{40}', pin), 'missing registration pin')
    git('merge-base', '--is-ancestor', pin, revision)
    require(all(data[name] == blob(prefix + name, pin) for name in FILES[:4]), 'registration changed')
    require(jobs['plan_sha256'] == sha(data['plan.json']) and jobs['replicate'] == frame['replicate']
            and (jobs['blocks'], jobs['warm'], jobs['hot']) == (8, 4, 48), 'changed measurement protocol')
    coverage.check_gate(frame['rows'], gate, jobs)
    metadata([gate['run'][key] for key in ('before', 'after')])
    require(not any(gate['run']['codes']) and gate['device'].startswith('DEVICE gfx942 304 '), 'wrong blind device')
    packet_bytes = data['packets.tsv']
    require(proof.cpu_pack(frame) == packet_bytes, 'independent host serialization disagrees')
    text = packet_bytes.decode('ascii')
    build = wire.receipt(frame, text, census.DATA / ('pool-' + wire.abi(frame) + '.log'))
    require(all(jobs['build'][key] == value for key, value in build.items()), 'pool build receipt drift')
    packets = wire.bind(frame, text)
    for row in frame['rows']:
        case = row['id']
        require(jobs['jobs'][case]['command'] == wire.command(row, packets[case], ['ST'])
                and jobs['jobs'][case]['release'] == row['release'], 'wrong gate command')
    evidence = dict(peer=revision, registration=pin, plan=prefix + 'plan.json', plan_sha256=sha(data['plan.json']),
                    peer_sha256={name: sha(raw) for name, raw in data.items()}, kernels_sha256=sha(data['kernels.json']),
                    packets_sha256=sha(packet_bytes), cohort=group)
    return frame, packets, evidence


def gradient_supply(blocked):
    """Count all eligible keys and distinct bodies without drawing or pricing a single one."""
    job, = inventory.tables(['GradB'])
    header, items, choices = inventory.load(job)
    reasons = {index: inventory.schedule(item, blocked) for index, item in items.items()}
    strata, seen = defaultdict(Counter), defaultdict(set)
    for shape, index in choices:
        rows, cols, _, depth = shape
        tile = items[index]['recipe']['size']['macroTile']
        cell = census.prior.macro_class(*tile[:2]) + '/' + census.size_class(rows, cols, depth)
        reason = reasons[index]
        if not reason:
            reason, row = inventory.candidate(shape, items[index], blocked)
            if row is not None:
                require(reason == 'eligible' and (row['ga'], row['natural'], row['parts']) == (2, 1, 2),
                        'non-D18 candidate')
                for field in IDENTITY:
                    seen[field].add(token(row, field))
        strata[cell][reason] += 1
    require(sum(sum(count.values()) for count in strata.values()) == header['keys'] == len(choices),
            'incomplete gradient census')
    return strata, {field: len(values) for field, values in seen.items()}


def audit(group, peer):
    frame, packets, evidence = registration(group, peer)
    reports, signatures = exclusions(frame)
    require(frame['history']['a_plan_sha256'] == FIRST, 'different A panel')
    blocked = history(evidence['peer'], reports, frame, evidence['registration'])
    checks = crosswalk(frame, reports, blocked, evidence['peer'])
    rows = frame['rows']
    if group == 'L7':
        strata, support = gradient_supply(blocked)
        screen = parse(blob('graph/eval11/l7-screen.json', evidence['peer']))
        directory, = screen['files'].values()
        require(directory['by_stratum'] == strata and all(total >= len(rows) for total in support.values()),
                'gradient exposure or eligibility differs from registered census')
    if group != 'L3':
        checks.update(proof_ledgers=signatures, predecessors=frame['history']['predecessors'])
    checks.update(proofs_sha256=signatures[EXTENSIONS[group]], files=len({row['logic_file'] for row in rows}),
                  cells=Counter(f"GA{row['ga']}/{row['natural']}->{row['parts']}" for row in rows),
                  bodies=len(rows), packets=sum(len(item['launches']) for arms in packets.values() for item in arms.values()))
    return dict(schema='cover11/admission/1', **evidence, checks=checks, history=HISTORY, panel_a=FIRST)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('group', choices=EXTENSIONS)
    parser.add_argument('peer')
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    result = audit(args.group, args.peer)
    dest = census.OUT / (args.group.lower() + '-admission.json')
    save(dest, compact(result), args.write)
    print(sha(dest.read_bytes()), result['checks'])


if __name__ == '__main__':
    main()
