#!/usr/bin/env python3
"""Usage: tools/tcov11/disk.py tools/cover11/cpu.sh python3 -B -m tcov11.admit EVAL11_GATE_REV [--write]."""

import argparse
from collections import Counter
import re
from unittest.mock import patch

from cover11 import admit as prior, coverage as typed
from eval10.panel import attach_kernels, category
from ga3_10.roster import blob
from graph_origami.evidence import git, parse, require, sha, verified
from perfwave9.panel import compact, save
from perfwave9.trace import metadata
from tcov11 import census, closure, coverage, fresh, inventory, price, proof, wire


RELEASE = 'cb2a40d867c'
TARGET = census.OUT / 'l11-admission.json'
PRIMARY = dict(seed=11011, draws=10000, GA3=['Fp8', 'zero'])


def registration(peer):
    require(re.fullmatch('[0-9a-f]{11,40}', peer), 'pin evaluator gate commit')
    revision = git('rev-parse', peer + '^{commit}')
    git('merge-base', '--is-ancestor', revision, 'origin/pt/codex-eval11')
    prefix = 'graph/eval11/l11-'
    data = {name: blob(prefix + name, revision) for name in prior.FILES}
    frame = parse(data['plan.json'])
    release = git('rev-parse', RELEASE)
    require(frame['cohort'] == 'L11' and frame['primary'] == PRIMARY and frame['seed'] == 9421111
            and frame['edit'] == 'gsu_strict' and frame['extension'] == wire.extension(frame) == 'x4t'
            and frame['abi'] == wire.abi(frame) == 'abi1' and frame['forecasts'] == {'codex-tcov11': 'all'}
            and frame['cover_revision'] == release, 'different L11 protocol')
    contract = frame['prerequisite']
    require(contract['price_definition'] == release and contract['price_sha256'] ==
            sha(verified('tools/tcov11/price.py', release)), 'unbound X4t price')
    calibration = parse(verified('graph/cover11/held-l4.json', price.L4))['calibration']
    require(frame['calibration'] == calibration, 'changed calibration')
    require(frame['census_sha256'] == sha(verified(census.OUTPUT, release))
            and frame['screen_sha256'] == sha(data['screen.json']), 'different source population')
    rows = frame['rows']
    require(0 < len(rows) <= frame['limit'] == 2000 and frame['replicate'] == prior.replicas(rows, 'L11')
            and all(row['noise_cell'] == category(row) and row['id'] == 'pw11-' + sha(compact([
                frame['seed'], row['uid'], row['problem']]))[:16] for row in rows), 'wrong ID, stratum or repeat')
    attach_kernels(frame, data['kernels.json'])
    jobs, gate = parse(data['jobs.json']), parse(data['gate.json'])
    pin = jobs['registration']
    require(re.fullmatch('[a-f0-9]{40}', pin), 'missing registration')
    git('merge-base', '--is-ancestor', pin, revision)
    require(all(data[name] == blob(prefix + name, pin) for name in prior.FILES[:4])
            and jobs['plan_sha256'] == sha(data['plan.json']) and jobs['replicate'] == frame['replicate']
            and (jobs['blocks'], jobs['warm'], jobs['hot']) == (8, 4, 48), 'registration drift')
    typed.check_gate(rows, gate, jobs)
    metadata([gate['run'][name] for name in ('before', 'after')])
    require(not any(gate['run']['codes']) and gate['device'].startswith('DEVICE gfx942 304 ')
            and gate['run']['jobs_sha256'] == sha(data['jobs.json']), 'wrong proof device or jobs')
    raw = data['packets.tsv']
    require(proof.cpu_pack(frame) == raw, 'independent serialization disagrees')
    text = raw.decode('ascii')
    receipt = wire.receipt(frame, text, census.DATA / 'pool-abi1.log')
    require(all(jobs['build'][key] == value for key, value in receipt.items()), 'incorrect pool binary or helpers')
    packets = wire.bind(frame, text)
    for row in rows:
        case = row['id']
        require(jobs['jobs'][case]['command'] == wire.command(row, packets[case], ['ST'])
                and jobs['jobs'][case]['release'] == row['release'], 'unbound probe command')
    binding = dict(peer=revision, registration=pin, plan=prefix + 'plan.json', plan_sha256=sha(data['plan.json']),
                   peer_sha256={name: sha(raw) for name, raw in data.items()}, kernels_sha256=sha(data['kernels.json']),
                   packets_sha256=sha(raw), cohort='L11', calibration=calibration)
    return frame, packets, binding, parse(data['screen.json'])


def check_history(history, pin):
    require(history['registry_sha256'] == prior.HISTORY and history['a_plan_sha256'] == prior.FIRST,
            'changed prior history')
    previous = history['predecessors']
    plans = {name.split('-')[0].upper() for name in fresh.sources(pin, 'eval11') if re.fullmatch(r'l\d+-plan.json', name)}
    require(plans == set(previous) | {'L11'} and set(prior.EXTENSIONS) | {'L8'} <= previous.keys(),
            'missing earlier registration')
    peers = {}
    for name, hashes in previous.items():
        raw = blob('graph/eval11/' + name.lower() + '-plan.json', pin)
        gate = blob('graph/eval11/' + name.lower() + '-gate.json', pin)
        require(hashes == dict(plan=sha(raw), gate=sha(gate)), 'changed exposure')
        if name not in prior.EXTENSIONS:
            peers[name] = raw
    sources = history['proof_sources']
    ledgers = closure.reports({name: source['revision'] for name, source in sources.items() if name.startswith('x3')})
    hashes = {name: sha(compact(report)) for name, report in ledgers.items()}
    require(sources.keys() == ledgers.keys() and hashes == history['proof_ledgers']
            and history['proof_ledger_sha256'] == hashes['x4t'] == sha(verified(coverage.TARGET, RELEASE)),
            'different coverage cut')
    for name, source in sources.items():
        require(sha(blob(source['path'].removeprefix('polymorphic-tensile/'), source['revision'])) == hashes[name],
                'mismatched ledger source')
    pending = {}
    for tag, item in history['extra_proofs'].items():
        raw = blob(item['path'].removeprefix('polymorphic-tensile/'), item['revision'])
        require(sha(raw) == item['sha256'] and len(parse(raw)['rows']) == item['rows'], 'changed extra proof')
        pending[tag] = raw
    require(sum(len(report['proofs']) for report in ledgers.values()) + sum(len(parse(raw)['rows']) for raw in
            pending.values()) == history['proof_rows'], 'wrong proof denominator')
    return ledgers, peers, pending


def joint(history, pin):
    ledgers, predecessors, pending = check_history(history, pin)
    pool, codes = closure.universe(ledgers)
    blocked, _ = closure.closure(ledgers, predecessors, catalog=(pool, codes))
    del blocked['code']
    fresh.extra_plans(blocked, codes, pending)
    closure.close(pool, codes, blocked)
    known = blocked.pop('code')
    require(history['after_closure'] == {key: len(values) for key, values in blocked.items()}
            and history['alias_entries'] == len(pool) and history['closure_sha256'] == closure.signature(blocked)['sha256'],
            'joint exposure disagreement')
    trimmed = history['trimmed']
    require(trimmed['mapping_sha256'] == sha(compact(codes)) and trimmed['count'] == len(known)
            and trimmed['sha256'] == sha(compact(sorted(known))), 'unpadded alias disagreement')
    blocked['code'] = known
    return blocked


def audit(peer):
    frame, packets, binding, screen = registration(peer)
    history, rows = frame['history'], frame['rows']
    require(coverage.coverage() == parse(verified(coverage.TARGET, RELEASE)), 'exposed evidence drift')
    with proof.interface(typed):
        manifests, _, _, _ = typed.proofs('x4t')
    require(manifests == frame['releases'], 'non-proof release')
    blocked = joint(history, binding['registration'])
    report = closure.scan(blocked)
    file, = screen['files'].values()
    require(file['by_stratum'] == report['by_stratum'] and screen['reasons'] == report['reasons'], 'different supply')
    checks = prior.disjoint(rows, blocked)
    codes = sorted({row['code'] for row in rows})
    trimmed = history['trimmed']
    require(len(codes) == len(rows) == trimmed['bodies'] and not blocked['code'].intersection(codes)
            and all(row['code'] == frame['kernels'][row['uid']]['abi']['code'] for row in rows)
            and not trimmed['hits'] and trimmed['selected_sha256'] == sha(compact(codes)), 'overlapping trimmed body')
    job, = inventory.tables(['TypeTNExplicit'])
    directory = parse(coverage.TARGET.read_bytes())['releases'][job[0]]['tables'][job[2]]
    selected = [(row, frame['kernels'][row['uid']]) for row in rows]
    with patch.object(prior, 'inventory', inventory):
        matches, _ = prior.witness((job, directory, selected))
    require(matches == len(rows), 'incomplete source witness')
    checks['hits']['code'] = 0
    checks.update(bodies=matches, files=1, launches=sum(len(endpoint['launches']) for ends in packets.values()
                  for endpoint in ends.values()), modes=Counter(f"GA{row['ga']}/{row['natural']}->{row['parts']}"
                  for row in rows), proof_ledgers=history['proof_ledgers'], predecessors=history['predecessors'],
                  extra_proofs=history['extra_proofs'], joint_sha256=history['closure_sha256'], trimmed=trimmed,
                  proofs_sha256=history['proof_ledger_sha256'],
                  binding=sha(compact({case: sha(compact(arms)) for case, arms in packets.items()})))
    return dict(schema='cover11/admission/1', **binding, checks=checks, supply=report)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('peer')
    parser.add_argument('--write', action='store_true')
    parser.add_argument('--ledger', action='store_true')
    args = parser.parse_args()
    result = audit(args.peer)
    save(TARGET, compact(result), args.write)
    print(sha(compact(result)), result['checks']['bodies'], result['checks']['modes'], result['checks']['hits'])
    if args.ledger:
        census.ledger('l11-admission', TARGET, 'Independent pre-price packet and exclusion replay. No timing labels.',
                      registration=result['registration'], bodies=result['checks']['bodies'],
                      hits=result['checks']['hits'], binding=result['checks']['binding'])
