#!/usr/bin/env python3
"""Usage: tools/cover11/cpu.sh python3 -m cover11.admit {L3,L4} EVALUATOR_GATE_COMMIT [--write]."""

import argparse
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from math import ceil
import re

from cover11 import census, coverage, inventory, proof, wire
from detaxis.registry import expand
from eval10 import library
from eval10.panel import attach_kernels
from ga3_10.roster import blob
from graph_origami.evidence import git, parse, require, sha, verified
from perfwave9 import inventory as previous_inventory
from perfwave9.panel import IDENTITY, compact, save
from perfwave9.panel_d import token
from perfwave9.trace import metadata


HISTORY = 'c5ca8bf2ddae8acd1c26e46321e298862b2a8b90177fd2e36c2c689f625ef940'
FIRST = 'f702986ac7c1205d57e185281543be81524d7882e963f7a2cf0476b982a9d5c3'
EXTENSIONS = {'L3': 'x1', 'L4': 'x1'}
DEFINITION = 'd711bbb93e656cee7690b894b5cb04f84e202727'
FILES = ('plan.json', 'kernels.json', 'screen.json', 'packets.tsv', 'jobs.json', 'gate.json')


def replicas(rows, group):
    strata = defaultdict(list)
    for row in rows:
        rank = sha(f"pw11-{group}-replicate:{row['uid']}".encode('ascii'))
        strata[row['noise_cell']].append((rank, row['id']))
    return sorted(case for cell in strata.values() for _, case in sorted(cell)[:max(2, ceil(len(cell) / 10))])


def history(revision, exclusion, frame):
    previous = blob('graph/eval11/history.json', revision)
    first = blob('graph/eval11/a-plan.json', revision)
    require(sha(previous) == HISTORY and sha(first) == FIRST, 'earlier exposure registry changed')
    book = parse(previous)
    require(sha(compact(book['keys'])) == book['keys_sha256'], 'exposure key drift')
    blocked = defaultdict(set, {field: set(values) for field, values in book['keys'].items()})
    incumbents = parse(first)['rows']
    predecessors = frame['history']['predecessors']
    require(set(predecessors) == ({'L3'} if frame['cohort'] == 'L4' else set()), 'wrong predecessor panels')
    for group, expected in predecessors.items():
        audit = parse(verified(census.OUT / (group.lower() + '-admission.json'), 'HEAD'))
        artifact = {name: blob(f'graph/eval11/{group.lower()}-{name}.json', revision) for name in ('plan', 'gate')}
        require(expected == {name: sha(raw) for name, raw in artifact.items()}
                and all(audit['peer_sha256'][name + '.json'] == digest for name, digest in expected.items()),
                'changed predecessor exposure')
        incumbents.extend(parse(artifact['plan'])['rows'])
    for field in (*IDENTITY, 'macro'):
        blocked[field].update(token(row, field) for row in incumbents)
    for field in IDENTITY:
        blocked[field].update(exclusion['keys'][field])
    return blocked


def primary(group, calibration):
    if group == 'L3':
        require(calibration is None, 'no calibration on L3')
        return dict(seed=11003, draws=10000, GA3=['Fp', 'zero'])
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


def crosswalk(frame, exclusion, blocked, revision):
    selected = defaultdict(list)
    for row in frame['rows']:
        kernel = frame['kernels'][row['uid']]
        selected[row['release'], kernel['table']].append((row, kernel))
    releases = exclusion['releases']
    work = [(job, releases[job[0]]['tables'][job[2]], selected[job[0], job[2]])
            for job in inventory.tables(sorted(releases))]
    kernels, count = [], 0
    with ProcessPoolExecutor(max_workers=3) as pool:
        for matches, identities in pool.map(witness, work):
            count += matches
            kernels.extend(identities)
    require(count == len(frame['rows']) and len(kernels) == exclusion['totals']['solutions'], 'unbound directory')
    kernels.extend(old_tables(revision))
    expand(kernels, blocked)
    digest = sha(compact({field: sorted(values) for field, values in blocked.items()}))
    history = frame['history']
    require(history['alias_entries'] == len(kernels) and history['closure_sha256'] == digest
            and history['after_closure'] == {field: len(values) for field, values in blocked.items()},
            'evaluator and independent alias closures disagree')
    return dict(disjoint(frame['rows'], blocked), joint_sha256=digest)


def registration(group, peer):
    require(re.fullmatch('[0-9a-f]{11,40}', peer), 'expected evaluator gate commit')
    revision = git('rev-parse', '--verify', peer + '^{commit}')
    git('merge-base', '--is-ancestor', revision, 'origin/pt/codex-eval11')
    prefix = 'graph/eval11/' + group.lower() + '-'
    data = {name: blob(prefix + name, revision) for name in FILES}
    frame = parse(data['plan.json'])
    require(frame['primary'] == primary(group, frame.get('calibration')) and frame['edit'] == 'gsu_strict'
            and frame['abi'] == 'abi1' and frame['seed'] == {'L3': 9421103, 'L4': 9421104}[group],
            'not the registered scalar FNUZ contract')
    require(frame['cohort'] == group and frame['history']['registry_sha256'] == HISTORY
            and frame['screen_sha256'] == sha(data['screen.json']) and frame['replicate'] == replicas(frame['rows'], group),
            'wrong panel, screen, registry or repeat set')
    attach_kernels(frame, data['kernels.json'])
    jobs, gate = parse(data['jobs.json']), parse(data['gate.json'])
    pin = jobs['registration']
    require(re.fullmatch('[0-9a-f]{40}', pin), 'missing registration pin')
    git('merge-base', '--is-ancestor', pin, revision)
    require(all(data[name] == blob(prefix + name, pin) for name in FILES[:3]), 'registration changed')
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


def audit(group, peer):
    frame, packets, evidence = registration(group, peer)
    path = census.OUT / (EXTENSIONS[group] + '-exclusions.json')
    exclusion = parse(verified(path, 'HEAD'))
    require(frame['history']['proof_ledger_sha256'] == sha(path.read_bytes())
            and frame['history']['a_plan_sha256'] == FIRST and frame['census_sha256'] == exclusion['source'],
            'wrong exposure or source ledger')
    blocked = history(evidence['peer'], exclusion, frame)
    checks = crosswalk(frame, exclusion, blocked, evidence['peer'])
    rows = frame['rows']
    checks.update(proofs_sha256=sha(path.read_bytes()), files=len({row['logic_file'] for row in rows}),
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
