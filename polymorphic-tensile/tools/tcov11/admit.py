#!/usr/bin/env python3
"""Usage: tools/tcov11/disk.py tools/cover11/cpu.sh python3 -B -m tcov11.admit EVAL11_GATE_REV [--write]."""

import argparse
from collections import Counter, defaultdict
import re
from unittest.mock import patch

from cover11 import admit as prior, coverage as typed
from eval10.panel import attach_kernels, category
from ga3_10.roster import blob
from graph_origami.evidence import git, parse, require, sha, verified
from perfwave9.panel import compact, save
from perfwave9.panel_d import token
from perfwave9.trace import metadata
from tcov11 import census, closure, coverage, dense, fresh, inventory, mixed, preflight, price, proof, release, retirement, wire


RELEASE = 'cb2a40d867c'
PANELS = {'L11': ('x4t', 'abi1', 'price'), 'L12': ('x4e', 'abi4m', 'tariff'),
          'L13': ('x4m', 'abi4m', 'tariff'), 'L14': ('x4p', 'abi4p', 'plain')}


def primary(group):
    require(group in PANELS, 'unknown panel')
    if group in ('L11', 'L14'):
        contrast = {'GA3': ['Fp8' if group == 'L11' else 'Fp', 'zero']}
    else:
        contrast = {'GA2': ['F2+GA3', 'F0']}
    return dict(seed=11000 + int(group[1:]), draws=10000, **contrast)


def target(group):
    return census.OUT / (group.lower() + '-admission.json')


def descriptive(group, rows):
    return group == 'L14' and len({row['code'] for row in rows if row['ga'] == 3}) < 20


def registration(peer, group, builder):
    require(group != 'L12', 'D27: L12 withdrawn in full')
    require(re.fullmatch('[0-9a-f]{11,40}', peer), 'pin evaluator gate commit')
    revision = git('rev-parse', peer + '^{commit}')
    git('merge-base', '--is-ancestor', revision, 'origin/pt/codex-eval11')
    extension, abi, definition = PANELS[group]
    api, packer = (wire, proof) if group == 'L11' else (mixed, mixed)
    prefix = 'graph/eval11/' + group.lower() + '-'
    data = {name: blob(prefix + name, revision) for name in prior.FILES}
    frame = parse(data['plan.json'])
    require(re.fullmatch('[0-9a-f]{11,40}', builder), 'pin exposed proof and price revision')
    source = git('rev-parse', builder + '^{commit}')
    git('merge-base', '--is-ancestor', source, 'origin/pt/codex-tcov11')
    require(group != 'L11' or source == git('rev-parse', RELEASE), 'different X4t release')
    require(frame['cohort'] == group and frame['primary'] == primary(group) and frame['seed'] == 9421100 + int(group[1:])
            and frame['edit'] == 'gsu_strict' and frame['extension'] == api.extension(frame) == extension
            and frame['abi'] == api.abi(frame) == abi and frame['forecasts'] == {'codex-tcov11': 'all'}
            and frame['cover_revision'] == source, 'different ' + group + ' protocol')
    contract = frame['prerequisite']
    require(contract['price_definition'] == source and contract['price_sha256'] ==
            sha(verified('tools/tcov11/' + definition + '.py', source)), 'unbound price')
    calibration = {}
    if extension in ('x4t', 'x4e'):
        calibration['calibration'] = parse(verified('graph/cover11/held-l4.json', price.L4))['calibration']
    require({key: frame[key] for key in ('calibration',) if key in frame} == calibration, 'changed calibration')
    require(frame['census_sha256'] == sha(verified(census.OUTPUT, source))
            and frame['screen_sha256'] == sha(data['screen.json']), 'different source population')
    rows = frame['rows']
    if group == 'L13':
        require(all((row['ga'], row['natural'], row['parts']) == (2, 1, 2) for row in rows), 'not all GA2 additions')
        comparisons = ['F2+GA3 minus zero', 'F2+GA3 minus Fp', 'F0 minus zero']
        require(all('GA2 1->2: ' + item in frame['secondary'] for item in comparisons),
                'missing registered secondary')
    else:
        require(any(row['ga'] == 3 for row in rows), 'missing primary GA3 cell')
    if group == 'L14':
        require(all(any('GA2' in item and 'F2+GA3 minus ' + baseline in item for item in frame['secondary'])
                    for baseline in ('F0', 'zero')), 'missing plain GA2 secondary')
        require(not descriptive(group, rows) or frame.get('descriptive_only') is True,
                'D27a: fewer than twenty independent primary bodies')
    require(0 < len(rows) <= frame['limit'] == 2000 and frame['replicate'] == prior.replicas(rows, group)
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
    require(packer.cpu_pack(frame) == raw, 'independent serialization disagrees')
    text = raw.decode('ascii')
    receipt = api.receipt(frame, text, census.DATA / ('pool-' + abi + '.log'))
    require(all(jobs['build'][key] == value for key, value in receipt.items()), 'incorrect pool binary or helpers')
    packets = api.bind(frame, text)
    for row in rows:
        case = row['id']
        require(jobs['jobs'][case]['command'] == api.command(row, packets[case], ['ST'])
                and jobs['jobs'][case]['release'] == row['release'], 'unbound probe command')
    binding = dict(peer=revision, registration=pin, plan=prefix + 'plan.json', plan_sha256=sha(data['plan.json']),
                   peer_sha256={name: sha(raw) for name, raw in data.items()}, kernels_sha256=sha(data['kernels.json']),
                   packets_sha256=sha(raw), cohort=group, builder=source, **calibration)
    return frame, packets, binding, parse(data['screen.json'])


def check_history(history, pin, group, builder):
    require(history['registry_sha256'] == prior.HISTORY and history['a_plan_sha256'] == prior.FIRST,
            'changed prior history')
    previous = history['predecessors']
    plans = {name.split('-')[0].upper() for name in fresh.sources(pin, 'eval11') if re.fullmatch(r'l\d+-plan.json', name)}
    require(plans == set(previous) | {group} and set(prior.EXTENSIONS) | {'L8'} <= previous.keys(),
            'missing earlier registration')
    require(group == 'L11' or {'L9', 'L11'} <= previous.keys(), 'missing packed or TN test')
    require(group not in ('L13', 'L14') or 'L12' in previous, 'lost L12 exposure')
    require(group != 'L14' or 'L13' in previous, 'lost L13 exposure')
    peers = {}
    for name, hashes in previous.items():
        raw = blob('graph/eval11/' + name.lower() + '-plan.json', pin)
        if name == 'L12':
            expected = retirement.withdrawal(pin, raw)
        else:
            gate = blob('graph/eval11/' + name.lower() + '-gate.json', pin)
            expected = dict(plan=sha(raw), gate=sha(gate))
        require(hashes == expected, 'changed exposure')
        if name not in prior.EXTENSIONS:
            peers[name] = raw
    sources = history['proof_sources']
    ledgers = closure.reports({name: source['revision'] for name, source in sources.items() if name.startswith('x3')})
    for name in sorted(sources.keys() - ledgers.keys()):
        require(name in dense.TARGETS, 'unknown exposure ledger')
        ledgers[name] = parse(verified(census.OUT / (name + '-exclusions.json'), sources[name]['revision']))
    extension = PANELS[group][0]
    require({'x3f', 'x3s', 'x4t', extension} <= ledgers.keys(), 'incomplete exposure universe')
    hashes = {name: sha(compact(report)) for name, report in ledgers.items()}
    require(sources.keys() == ledgers.keys() and hashes == history['proof_ledgers']
            and history['proof_ledger_sha256'] == hashes[extension] ==
            sha(verified(census.OUT / (extension + '-exclusions.json'), builder))
            and hashes['x4t'] == sha(verified(coverage.TARGET, RELEASE)),
            'different coverage cut')
    for name, source in sources.items():
        require(sha(blob(source['path'].removeprefix('polymorphic-tensile/'), source['revision'])) == hashes[name],
                'mismatched ledger source')
    pending = {}
    for tag, item in history['extra_proofs'].items():
        raw = blob(item['path'].removeprefix('polymorphic-tensile/'), item['revision'])
        require(sha(raw) == item['sha256'] and len(parse(raw)['rows']) == item['rows'], 'changed extra proof')
        pending[tag] = raw
    known = ['x4ma', 'x4ea', 'x4va']
    if group != 'L11':
        known.append('x4pa')
    for tag in known:
        raw = (census.OUT / (tag + '-plan.json')).read_bytes()
        if tag[:-1] in ledgers:
            require(ledgers[tag[:-1]]['proof_sha256'][tag]['plan'] == sha(raw), 'wrong complete proof')
        else:
            require(pending.get(tag) == raw, 'missing known exposure')
    require(sum(len(report['proofs']) for report in ledgers.values()) + sum(len(parse(raw)['rows']) for raw in
            pending.values()) == history['proof_rows'], 'wrong proof denominator')
    return ledgers, peers, pending


def joint(history, binding):
    inputs = check_history(history, binding['registration'], binding['cohort'], binding['builder'])
    blocked, receipts = release.joint(*inputs)
    if 'L12' in inputs[1]:
        rows = parse(inputs[1]['L12'])['rows']
        require(all(token(row, field) in blocked[field] for row in rows
                    for field in ('uid', 'body', 'code', 'problem', 'symbol')),
                'retired row not fully excluded')
    report = receipts['joint']
    require(history['after_closure'] == report['counts'] and history['alias_entries'] == report['alias_entries']
            and history['closure_sha256'] == report['sha256'],
            'joint exposure disagreement')
    trimmed = history['trimmed']
    require(trimmed['mapping_sha256'] == report['mapping_sha256'] and trimmed['count'] == report['trimmed']
            and trimmed['sha256'] == report['trimmed_sha256'], 'unpadded alias disagreement')
    return blocked


def check_stratum(row, shape, kernel):
    macro = dense.source_macro(shape, kernel)
    size = closure.size_class(shape[0], shape[1], shape[3])
    layout = kernel['recipe']['transA'] + kernel['recipe']['transB']
    bands = {'/'.join((kernel['dtype'], kernel['out'], layout)),
             '/'.join((kernel['dtype'], kernel['dtypeB'], kernel['out'], layout))}
    require(macro != 'ambiguous-index' and row['band'] in bands and row['macro_class'] == macro
            and row['stratum'] == macro + '/' + size and row['size_class'] == size, 'wrong source stratum')


def dense_witness(frame, blocked, screen):
    extension = frame['extension']
    report = release.summaries(extension, blocked)
    require(report['files'].keys() == screen['files'].keys(), 'different file set')
    reasons = Counter()
    chosen = defaultdict(dict)
    for row in frame['rows']:
        shape = tuple(row['cell'][field] for field in ('M', 'N', 'batch', 'K'))
        chosen[row['logic_file']][shape, row['index']] = row
    matches = 0
    for job in dense.tables(sorted(frame['releases'])):
        header, items, choices = dense.load(job)
        path = header['path']
        info = report['files'][path]
        require(screen['files'][path]['by_stratum'] == info['by_stratum'], 'different stratum supply')
        reasons.update(info['reasons'])
        for shape, index in choices:
            row = chosen[path].get((tuple(shape), index))
            if row is None:
                continue
            source = items[index]
            require(source == frame['kernels'][row['uid']] and dense.schedule(source, blocked) is None,
                    'wrong serialized incumbent')
            check_stratum(row, shape, source)
            reason, original = dense.candidate(shape, source, blocked)
            require(reason == 'eligible' and all(value == row[key] for key, value in original.items()
                    if key not in ('id', 'stratum', 'band')), 'wrong key, body, epilogue or alias')
            matches += 1
    require(reasons == screen['reasons'], 'different eligibility')
    return matches, report


def audit(peer, group, builder):
    frame, packets, binding, screen = registration(peer, group, builder)
    history, rows = frame['history'], frame['rows']
    extension = frame['extension']
    if group == 'L11':
        require(coverage.coverage() == parse(verified(coverage.TARGET, RELEASE)), 'exposed evidence drift')
        with proof.interface(typed):
            manifests, _, _, _ = typed.proofs(extension)
    else:
        record = verified(census.OUT / (extension + '-exclusions.json'), binding['builder'])
        require(release.coverage(extension) == parse(record), 'exposed evidence drift')
        with patch.multiple(typed, census=census, wire=mixed):
            manifests, _, _, _ = typed.proofs(extension)
    require(manifests == frame['releases'], 'non-proof release')
    blocked = joint(history, binding)
    checks = prior.disjoint(rows, blocked)
    codes = sorted({row['code'] for row in rows})
    trimmed = history['trimmed']
    require(len(codes) == len(rows) == trimmed['bodies'] and not blocked['code'].intersection(codes)
            and all(row['code'] == frame['kernels'][row['uid']]['abi']['code'] for row in rows)
            and not trimmed['hits'] and trimmed['selected_sha256'] == sha(compact(codes)), 'overlapping trimmed body')
    if group == 'L11':
        report = closure.scan(blocked)
        file, = screen['files'].values()
        require(file['by_stratum'] == report['by_stratum'] and screen['reasons'] == report['reasons'], 'different supply')
        job, = inventory.tables(['TypeTNExplicit'])
        directory = parse(coverage.TARGET.read_bytes())['releases'][job[0]]['tables'][job[2]]
        selected = [(row, frame['kernels'][row['uid']]) for row in rows]
        with patch.object(prior, 'inventory', inventory):
            matches, _ = prior.witness((job, directory, selected))
    else:
        matches, report = dense_witness(frame, blocked, screen)
        checks['selector'] = preflight.run(frame)
        checks['terminal_sha256'] = retirement.TERMINAL
        if group == 'L14':
            published = parse(verified(census.OUT / 'x4p-fresh.json', binding['builder']))
            require(published['joint']['sha256'] == history['closure_sha256']
                    and published['classes'][extension] == report and published['d27a']['x4p']['rows'] ==
                    report['totals']['eligible'] and published['d27a']['x4p']['build'] == checks['selector']['build'],
                    'wrong D27a preflight or closure')
            checks['d27a'] = sha(compact(published['d27a']))
    require(matches == len(rows), 'incomplete source witness')
    checks['hits']['code'] = 0
    checks.update(bodies=matches, files=len({row['logic_file'] for row in rows}),
                  launches=sum(len(endpoint['launches']) for ends in packets.values()
                  for endpoint in ends.values()), modes=Counter(f"GA{row['ga']}/{row['natural']}->{row['parts']}"
                  for row in rows), proof_ledgers=history['proof_ledgers'], predecessors=history['predecessors'],
                  extra_proofs=history['extra_proofs'], joint_sha256=history['closure_sha256'], trimmed=trimmed,
                  proofs_sha256=history['proof_ledger_sha256'],
                  binding=sha(compact({case: sha(compact(arms)) for case, arms in packets.items()})))
    return dict(schema='cover11/admission/1', **binding, checks=checks, supply=report)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('peer')
    parser.add_argument('--group', choices=PANELS, default='L11')
    parser.add_argument('--builder', default=RELEASE)
    parser.add_argument('--write', action='store_true')
    parser.add_argument('--ledger', action='store_true')
    args = parser.parse_args()
    result = audit(args.peer, args.group, args.builder)
    save(target(args.group), compact(result), args.write)
    print(sha(compact(result)), result['checks']['bodies'], result['checks']['modes'], result['checks']['hits'])
    if args.ledger:
        census.ledger(args.group.lower() + '-admission', target(args.group), 'Pre-price packet and exclusion replay.',
                      registration=result['registration'], bodies=result['checks']['bodies'],
                      hits=result['checks']['hits'], binding=result['checks']['binding'])
