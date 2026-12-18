#!/usr/bin/env python3
"""Usage: tools/cover11/cpu.sh python3 -B -m xcov11.admit L8 GATE_COMMIT [--write --ledger]. No timing inputs."""

import argparse
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import re
from unittest.mock import patch

from cover11 import admit as prior, census as base, coverage, footprint, inventory as typed, proof as host
from detaxis.registry import expand
from eval10.panel import attach_kernels, category
from ga3_10.roster import blob
from graph_origami.evidence import ROOT, git, parse, require, sha, verified
from perfwave9 import inventory as library
from perfwave9.panel import IDENTITY, compact, save
from perfwave9.panel_d import token
from perfwave9.trace import metadata
from xcov11 import census, inventory, proof, releases, texts, wire


OWNER = 'origin/pt/codex-xcov11'
PEER = 'origin/pt/codex-eval11'
FLOAT = 'b8f23a3e4153cc1f2498685944c410fe5d373c2e'
EXPLICIT = 'cb2a40d867c52d103ecc35e9afff287667842dfc'
EXTENSIONS = {'L8': 'x3f', 'L9': 'x3s'}
FIELDS = (*IDENTITY, 'macro')


def contract(frame, group):
    number = int(group[1:])
    revision = frame['cover_revision']
    require(re.fullmatch('[0-9a-f]{40}', revision) and (group != 'L8' or revision == FLOAT), 'release pin')
    git('merge-base', '--is-ancestor', revision, OWNER)
    implementation = sha(verified('tools/xcov11/price.py', revision))
    require(frame['cohort'] == group and frame['extension'] == wire.extension(frame) == EXTENSIONS[group]
            and frame['abi'] == wire.abi(frame) and frame['edit'] == 'gsu_strict' and 'calibration' not in frame
            and frame['forecasts'] == {'codex-xcov11': 'all'} and frame['seed'] == 9421100 + number
            and frame['primary'] == dict(seed=11000 + number, draws=10000, GA3=['Fp', 'zero'])
            and frame['prerequisite'] == dict(price_definition=revision, price_sha256=implementation),
            'not the X0 split, ABI or price contract')
    rows = frame['rows']
    require(0 < len(rows) <= frame['limit'] == 2000 and frame['replicate'] == prior.replicas(rows, group)
            and all(row['noise_cell'] == category(row) and row['id'] == 'pw11-' + sha(compact([
                frame['seed'], row['uid'], row['problem']]))[:16] for row in rows), 'case or repeat set drift')


def blind_device(group, gate):
    run = gate['run']
    require(run['codes'] == [0, 0] and gate['device'].startswith('DEVICE gfx942 304 '), 'wrong blind device')
    metadata([run['before'], run['after']])
    if group == 'L8':
        chunks = run.get('chunks', [])
        require(len(chunks) == 2 and run['before'] == chunks[0]['before'] and run['after'] == chunks[1]['after']
                and all(chunk[key] == run[key] for chunk in chunks for key in ('commit', 'jobs_sha256', 'codes')),
                'missing, failed or mixed E48 window')
        metadata([chunk[key] for chunk in chunks for key in ('before', 'after')])
        require({name.split('/')[0] for name in gate['batches']} == {'part0', 'part1'}, 'incomplete E48 batches')


def registration(group, peer):
    require(re.fullmatch('[0-9a-f]{11,40}', peer), 'expected evaluator blind gate commit')
    revision = git('rev-parse', '--verify', peer + '^{commit}')
    git('merge-base', '--is-ancestor', revision, PEER)
    prefix = 'graph/eval11/' + group.lower() + '-'
    files = {name: blob(prefix + name, revision) for name in prior.FILES}
    frame, jobs, gate = (parse(files[key + '.json']) for key in ('plan', 'jobs', 'gate'))
    contract(frame, group)
    pin = jobs['registration']
    require(re.fullmatch('[0-9a-f]{40}', pin), 'missing registration pin')
    git('merge-base', '--is-ancestor', pin, revision)
    require(all(files[name] == blob(prefix + name, pin) for name in prior.FILES[:4])
            and frame['screen_sha256'] == sha(files['screen.json']) and jobs['plan_sha256'] == sha(files['plan.json'])
            and jobs['replicate'] == frame['replicate'] and (jobs['blocks'], jobs['warm'], jobs['hot']) == (8, 4, 48),
            'registration or measurement protocol changed')
    attach_kernels(frame, files['kernels.json'])
    coverage.check_gate(frame['rows'], gate, jobs)
    blind_device(group, gate)
    raw = files['packets.tsv']
    with patch.multiple(host, census=census, releases=releases, wire=wire):
        local = host.cpu_pack(frame)
    require(local == raw, 'independent host serialization disagrees')
    text = raw.decode('ascii')
    build = wire.receipt(frame, text, census.DATA / ('pool-' + frame['abi'] + '.log'))
    require(jobs['build'] == build, 'pool receipt or helper set differs')
    packets = wire.bind(frame, text)
    for row in frame['rows']:
        case = row['id']
        job = jobs['jobs'][case]
        require(job['command'] == wire.command(row, packets[case], ['ST']) and job['release'] == row['release'],
                'wrong gate command or release')
    evidence = dict(peer=revision, registration=pin, plan=prefix + 'plan.json', plan_sha256=sha(files['plan.json']),
                    peer_sha256={name: sha(raw) for name, raw in files.items()}, kernels_sha256=sha(files['kernels.json']),
                    packets_sha256=sha(raw), cohort=group)
    return frame, packets, evidence


def include(blocked, rows):
    for field in FIELDS:
        blocked[field].update(token(row, field) for row in rows)


def history(frame, registration):
    ledger = frame['history']
    raw = blob('graph/eval11/history.json', registration)
    first = blob('graph/eval11/a-plan.json', registration)
    book = parse(raw)
    require(sha(raw) == ledger['registry_sha256'] == prior.HISTORY and sha(first) == ledger['a_plan_sha256'] == prior.FIRST
            and sha(compact(book['keys'])) == book['keys_sha256'], 'wrong initial exposure registry')
    blocked = {field: set(book['keys'][field]) for field in FIELDS}
    include(blocked, parse(first)['rows'])
    names = git('ls-tree', '-r', '--name-only', registration + '^', '--', 'polymorphic-tensile/graph/eval11')
    predecessors = {Path(name).name.split('-')[0].upper() for name in names.splitlines()
                    if re.fullmatch(r'l\d+-plan.json', Path(name).name)}
    require(set(prior.EXTENSIONS) <= predecessors == ledger['predecessors'].keys(), 'missing earlier pool panel')
    for group in sorted(predecessors, key=lambda key: int(key[1:])):
        prefix = 'graph/eval11/' + group.lower() + '-'
        plan = blob(prefix + 'plan.json', registration)
        gate = blob(prefix + 'gate.json', registration)
        require(ledger['predecessors'][group] == dict(plan=sha(plan), gate=sha(gate)), 'changed predecessor gate')
        if group in prior.EXTENSIONS or group in EXTENSIONS:
            directory = base.OUT if group in prior.EXTENSIONS else census.OUT
            receipt = parse(verified(directory / (group.lower() + '-admission.json'), 'HEAD'))['peer_sha256']
            require(receipt['plan.json'] == sha(plan) and receipt['gate.json'] == sha(gate), 'prior admission drift')
        rows = parse(plan)['rows']
        prior.disjoint(rows, blocked)
        include(blocked, rows)
    return blocked


def peer_table(ledger, blocked, plans):
    git('merge-base', '--is-ancestor', EXPLICIT, 'origin/pt/codex-tcov11')
    prefix = 'graph/codex-tcov11/'
    path = prefix + 'x4t-exclusions.json'
    raw = blob(path, EXPLICIT)
    report = parse(raw)
    require(ledger['proof_sources']['x4t'] == dict(revision=EXPLICIT, path='polymorphic-tensile/' + path)
            and sha(raw) == ledger['proof_ledgers']['x4t'] and report['extension'] == 'x4t'
            and report['source'] == sha(verified(census.OUTPUT, EXPLICIT)), 'different X4t ledger')
    root = Path.home() / 'pt-data/codex-tcov11'
    name, = report['releases']
    require(name == 'TypeTNExplicit', 'unexpected peer release')
    folder = root / name / 'Tensile/library/gfx942'
    job, = library.tables({name: folder})
    header, items, _ = library.load(job, cache_root=root / 'index')
    table = report['releases'][name]['tables'][job[2]]
    require(all(table[key] == value for key, value in header.items())
            and table['index'] == sha((root / 'index' / name / (job[2] + '.mpk')).read_bytes()), 'X4t index changed')
    _, _, pairs = texts.index(('x4t', folder / (job[2] + '.co'), header['image'], header['bodies']))
    codes = dict(pairs)
    require(sha(compact(codes)) == report['trimmed']['mapping_sha256'] and all(
        codes[item['abi']['body']] == item['abi']['code'] for item in items.values()), 'X4t code drift')
    for tag, hashes in report['proof_sha256'].items():
        evidence = {}
        for field, digest in hashes.items():
            suffix = '.tsv' if field == 'packets' else '.json'
            data = blob(prefix + tag + '-' + field + suffix, EXPLICIT)
            require(digest == sha(data), 'changed X4t proof')
            if suffix == '.json':
                evidence[field] = parse(data)
        rows = evidence['plan']['rows']
        coverage.check_gate(rows, evidence['gate'], evidence['jobs'])
        require(all(items[row['index']] == evidence['plan']['kernels'][row['uid']] for row in rows), 'peer witness drift')
        include(blocked, rows)
        plans[tag] = dict(rows=len(rows), **{field: hashes[field] for field in ('plan', 'gate', 'jobs')})
    return prior.identities(items), codes


def tables(frame, blocked):
    ledger = frame['history']
    names = [*prior.proof_set('L7'), 'x3f'] + (['x3s'] if frame['extension'] == 'x3s' else [])
    require(set(names) | {'x4t'} == ledger['proof_ledgers'].keys() == ledger['proof_sources'].keys(), 'wrong proof wave')
    selected = defaultdict(list)
    for row in frame['rows']:
        kernel = frame['kernels'][row['uid']]
        selected[row['release'], kernel['table']].append((row, kernel))
    plans, work = {}, []
    for name in names:
        own = name.startswith('x3')
        directory, index, pin = ((census.OUT, inventory, frame['cover_revision']) if own
                                 else (base.OUT, typed, prior.GRAD_RELEASE))
        path = directory / (name + '-exclusions.json')
        raw = verified(path, pin)
        report = parse(raw)
        require(ledger['proof_sources'][name] == dict(revision=pin, path=str(path.relative_to(ROOT.parent)))
                and sha(raw) == ledger['proof_ledgers'][name] and report['extension'] == name
                and report['source'] == frame['census_sha256'] == sha(verified(census.OUTPUT, pin)), 'proof source drift')
        with patch.multiple(coverage, census=census if own else base, wire=wire if own else coverage.wire):
            manifests, direct, _, checks = coverage.proofs(name)
        require(checks == report['proof_sha256'] and direct == report['proofs'] and manifests.keys() == report['releases'].keys(),
                'unbound proof ledger')
        if name == frame['extension']:
            require(sha(raw) == ledger['proof_ledger_sha256'] and manifests == frame['releases'], 'release differs')
        for tag, hashes in checks.items():
            if own:
                proof.recheck(tag)
            rows = parse(verified(directory / (tag + '-plan.json'), pin))['rows']
            include(blocked, rows)
            plans[tag] = dict(rows=len(rows), **{field: hashes[field] for field in ('plan', 'gate', 'jobs')})
        for job in index.tables(sorted(manifests)):
            release, _, prefix = job
            report_table = report['releases'][release]['tables'][prefix]
            work.append((own, job, report_table, selected[release, prefix]))
    peer_items, peer_codes = peer_table(ledger, blocked, plans)
    require(plans == ledger['proofs'], 'changed proof identities or receipts')
    return work, peer_items, peer_codes


def witness(task):
    own, *inputs = task
    with patch.object(prior, 'inventory', inventory if own else typed):
        return prior.witness(inputs)


def code_map(frame, blocked, peer_codes):
    targets = ['x3f'] if frame['extension'] == 'x3f' else ['x3f', 'x3s']
    mapping, _, _ = texts.families(map(texts.index, texts.tables(targets)))
    reference = parse(verified(census.OUT / (targets[-1] + '-texts.json'), frame['cover_revision']))
    require(sha(compact(mapping)) == reference['mapping_sha256'], 'unbound text map')
    for body, code in peer_codes.items():
        require(mapping.setdefault(body, code) == code, 'inconsistent X4t text')
    ledger = frame['history']
    direct = sum(item['rows'] for item in ledger['proofs'].values())
    require('x3sa' in ledger['extra_proofs'] or 'x3sa' in ledger['proofs'], 'missing X3sa proof')
    for tag, source in ledger['extra_proofs'].items():
        pin = source['revision']
        require(re.fullmatch('[a-z0-9]+', tag) and re.fullmatch('[0-9a-f]{40}', pin), 'invalid proof pin')
        owner = 'codex-tcov11' if tag.startswith('x4') else 'codex-xcov11'
        git('merge-base', '--is-ancestor', pin, 'origin/pt/' + owner)
        package = 'xcov11' if owner == 'codex-xcov11' else owner
        path = f'graph/{package}/{tag}-plan.json'
        raw = blob(path, pin)
        extra = parse(raw)
        require(source['path'] == 'polymorphic-tensile/' + path and source['sha256'] == sha(raw)
                and source['rows'] == len(extra['rows']) and tag == extra['cohort'], 'changed external proof')
        for row in extra['rows']:
            abi = extra['kernels'][row['uid']]['abi']
            require(row['body'] == abi['body'] and mapping.setdefault(row['body'], row['code']) == abi['code'] == row['code'],
                    'external code drift')
        include(blocked, extra['rows'])
        direct += len(extra['rows'])
    require(direct == ledger['proof_rows'] and ledger['before_closure'] == {key: len(blocked[key]) for key in FIELDS},
            'unaccounted exposures')
    return mapping


def close(kernels, blocked, mapping):
    require(all(kernel['abi']['body'] in mapping for kernel in kernels), 'missing code')
    while True:
        expand(kernels, blocked)
        codes = {mapping[body] for body in blocked['body'] if body in mapping}
        fresh = {body for body, code in mapping.items() if code in codes} - blocked['body']
        if not fresh:
            return codes
        blocked['body'].update(fresh)


def audit(group, peer):
    frame, packets, evidence = registration(group, peer)
    ledger, rows = frame['history'], frame['rows']
    blocked = history(frame, evidence['registration'])
    work, peer_items, peer_codes = tables(frame, blocked)
    mapping = code_map(frame, blocked, peer_codes)
    kernels, matched = prior.old_tables(evidence['peer']) + peer_items, 0
    with ProcessPoolExecutor(max_workers=2) as pool:
        for count, items in pool.map(witness, work):
            kernels.extend(items)
            matched += count
    require(matched == len(rows) and len(kernels) == ledger['alias_entries'], 'incomplete source crosswalk')
    codes = close(kernels, blocked, mapping)
    selected = {row['code'] for row in rows}
    require(len(selected) == len(rows) and not selected & codes and all(mapping[row['body']] == row['code'] for row in rows),
            'duplicate or exposed code')
    trimmed = dict(count=len(codes), sha256=sha(compact(sorted(codes))), mapping_sha256=sha(compact(mapping)),
                   hits=0, bodies=len(rows), selected_sha256=sha(compact(sorted(selected))))
    joint = sha(compact({key: sorted(values) for key, values in blocked.items()}))
    require(ledger['closure_sha256'] == joint and ledger['trimmed'] == trimmed
            and ledger['after_closure'] == {key: len(blocked[key]) for key in FIELDS}, 'joint exposure drift')
    checks = prior.disjoint(rows, blocked)
    checks.update(joint_sha256=joint, trimmed=trimmed, proof_ledgers=ledger['proof_ledgers'],
                  predecessors=ledger['predecessors'], proofs_sha256=ledger['proof_ledger_sha256'],
                  files=len({row['logic_file'] for row in rows}), bodies=len(rows),
                  cells=Counter(f"GA{row['ga']}/{row['natural']}->{row['parts']}" for row in rows),
                  packets=sum(len(item['launches']) for arms in packets.values() for item in arms.values()),
                  binding=sha(compact({case: sha(compact(arms)) for case, arms in packets.items()})))
    return dict(schema='cover11/admission/1', **evidence, checks=checks, history=prior.HISTORY, panel_a=prior.FIRST)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('group', choices=EXTENSIONS)
    parser.add_argument('peer')
    parser.add_argument('--write', action='store_true')
    parser.add_argument('--ledger', action='store_true')
    args = parser.parse_args()
    result = audit(args.group, args.peer)
    prefix = args.group.lower() + '-'
    summary = footprint.report(result)
    screen = parse(blob('graph/eval11/' + prefix + 'screen.json', result['peer']))
    summary['files'] = {name: dict(keys=item['keys'], eligible=sum(item['eligible'].values()),
                                   tested=sum(item['selected'].values())) for name, item in screen['files'].items()}
    dest = census.OUT / (prefix + 'footprint.json')
    save(dest, compact(summary), args.write)
    save(census.OUT / (prefix + 'admission.json'), compact(result), args.write)
    if args.ledger:
        base.ledger(prefix + 'footprint', dest, summary['units'], **summary['totals'], checks=result['checks'], timing_labels=0)
    print(result['registration'], summary['totals'], result['checks']['cells'], result['checks']['binding'])


if __name__ == '__main__':
    main()
