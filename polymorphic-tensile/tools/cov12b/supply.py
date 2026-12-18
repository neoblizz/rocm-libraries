#!/usr/bin/env python3
"""Usage: git fetch origin; tools/cover11/cpu.sh python3 -B -m cov12b.supply [--write]. No held-out estimates."""

import argparse
from collections import Counter
from copy import deepcopy

from cov12b import census, checks, control, fnuz, route, unreleased
from cover11 import wire
from cover11.coverage import check_gate
from graph_origami.evidence import parse, require, sha, verified
from perfwave9.panel import compact, uid_number
from perfwave9.trace import metadata
from sk11 import fresh
from tcov11 import mixed


GATED = '459cbfe050acd1aeca484d1bd92546e544005f18'
CLASSES = {'unreleased_multiple_key_guards': fnuz.FULL, 'unreleased_allocation_bound': fnuz.AB}
TAGS = {'x1d': ('cover11', wire), 'x4ea': ('codex-tcov11', mixed), 'b1ab': (checks.OWNER, fnuz)}


def proof(tag, blocked, entries):
    owner, reader = TAGS[tag]
    raw = {suffix: verified(f'graph/{owner}/{tag}-{suffix}', GATED) for suffix in
           ('plan.json', 'jobs.json', 'packets.tsv', 'gate.json')}
    frame, jobs, gate = [parse(raw[name + '.json']) for name in ('plan', 'jobs', 'gate')]
    workers = 2 if tag == 'x1d' else 1
    require(jobs['plan_sha256'] == sha(raw['plan.json']) and jobs['build']['packets_sha256'] == sha(raw['packets.tsv'])
            and gate['device'].startswith('DEVICE gfx942 304 ') and gate['run']['codes'] == [0] * workers, 'different gate')
    metadata([gate['run'][key] for key in ('before', 'after')])
    check_gate(frame['rows'], gate, jobs)
    bound = reader.bind(frame, raw['packets.tsv'].decode('ascii'))
    mapped = {body: code for _, _, body, code in entries}
    for row in frame['rows']:
        case = row['id']
        require(jobs['jobs'][case]['command'] == reader.command(row, bound[case], ['ST']), 'different proof command')
        require(str(uid_number(row['uid'])) in blocked['uid'] and row['symbol'] in blocked['symbol'] and
                row['body'] in blocked['body'] and mapped[row['body']] in blocked['code'] and
                row['problem'] in blocked['problem'], 'unprotected control')
    if tag == 'b1ab':
        raw['d18.json'] = verified(census.OUT / 'b1ab-d18.json', GATED)
        receipt = parse(raw['d18.json'])
        record = verified(control.EDIT, gate['run']['commit'])
        require(receipt['gate'] == sha(raw['gate.json']) and receipt['freeze'] == sha(record) and
                parse(record)['evidence']['plan'] == sha(raw['plan.json']) and
                parse(record)['evidence']['jobs'] == sha(raw['jobs.json']) and
                receipt['closure']['joint']['components'] == 1 and not any(receipt['closure']['joint']['hits'].values()),
                'different AB admission')
    return frame, jobs['build'], bound, dict(files={key: sha(data) for key, data in raw.items()}, checks=8 * len(bound))


def packet_abi(arms):
    """Require a verified main and the same actual PostGSU helper and packet geometry on the exposed cases."""
    require(set(arms) == {'S', 'T'} and len(arms['S']['launches']) == 1 and len(arms['T']['launches']) == 2,
            'not an addition')
    main, post = arms['T']['launches']
    require(main['symbol'] == arms['S']['launches'][0]['symbol'] and main['raw'][2] >> 22 == 304,
            'different control or unbound XCC group')
    return dict(main_bytes=4 * len(main['raw']), threads=main['width'], helper=post['symbol'],
                post_bytes=4 * len(post['raw']), post_threads=post['width'])


def witnesses(target, kind, build, arms, blocked, entries):
    abi, evidence = packet_abi(arms), {}
    for tag in (('x1d', 'x4ea') if kind == fnuz.FULL else ('b1ab',)):
        frame, source, bound, receipt = proof(tag, blocked, entries)
        if tag != 'x1d':
            require(all(source[key] == build[key] for key in ('pack_source', 'probe_source', 'probe', 'libraries', 'hip')),
                    'different abi4m carrier')
        matches = {}
        for row in frame['rows']:
            cell = row['cell']
            if (row['ga'], row['natural'], row['parts']) != (2, 1, 2):
                continue
            if (cell['dtype'], cell['dtypeB'], row['out']) != (('fp8', 'fp8', 'f16') if tag == 'x4ea' else kind[:3]):
                continue
            if row.get('epilogue', 'full') != kind[3] or (tag != 'x1d' and row['layout'] != target['layout']):
                continue
            kernel = frame['kernels'][row['uid']]
            case = row['id']
            require(row['scale_ab'] == target['scale_ab'] == 'Scalar' and not row['scale_cd'] and
                    kernel['recipe']['size']['matrixInstruction'] == [16, 16, 32, 1] and packet_abi(bound[case]) == abi,
                    'different exposed ABI')
            if tag == 'x1d':
                require(bound[case]['T']['traversal'] >> 16 == arms['T']['traversal'] >> 16, 'different XCC encoding')
            if tag == 'b1ab':
                require(row['logic_file'] == target['logic_file'] and source['releases'] == build['releases'],
                        'not the proved AB table')
            matches[case] = row['layout']
        expected = {'NT', 'NN', 'TT'} if tag == 'x1d' else {'TN'}
        require(set(matches.values()) == expected and len(matches) == len(expected), 'missing exposed binding')
        evidence[tag] = dict(receipt, matches=matches)
    return dict(abi=abi, evidence=evidence)


def tranches(revisions):
    report = route.screen()
    blocked, entries, closure = route.closure(revisions)
    control_row, ab = control.choose(report)
    full, = route.rows_for(report, fnuz.FULL)
    require(not fresh.fresh(control_row, blocked) and all(fresh.fresh(row, blocked) for row in (full, ab)),
            'B2 proof or new reservation changed the supply; no replacement')
    closure['joint_both'] = route.confirm(route.frame_for(report, [full, ab]), blocked, entries)
    for name, kind in CLASSES.items():
        row = full if kind == fnuz.FULL else ab
        frame = route.frame_for(report, [row])
        selector = route.d27(frame)
        raw, build, tasks = route.serialize(frame)
        case = row['id']
        arms = fnuz.bind(frame, raw.decode('ascii'))[case]
        proofs = witnesses(row, kind, build, arms, blocked, entries)
        files = {path: deepcopy(record) for path, record in report['files'].items() if record['tranche'] == name}
        for path, record in files.items():
            for decision in record['decisions']:
                if decision.get('id') == control_row['id']:
                    decision['reason'] = 'exposed_AB_control'
                if decision.get('id') == case:
                    require(path == row['logic_file'] and decision['index'] == row['index'], 'wrong path in offer')
                    record['fresh'].append(case)
                    decision['reason'] = 'fresh'
            record['reasons'] = Counter(item['reason'] for item in record['decisions'])
        require(files[row['logic_file']]['fresh'] == [case] and tasks[case]['packets_sha256'] == sha(compact(arms)),
                'unbound packet or key')
        inputs = dict(screen=sha(verified(unreleased.OUT, route.CUT)), policy=report['inputs']['policy'],
                      builder=GATED, proofs=proofs, source=sha((checks.TOOLS / 'supply.py').read_bytes()),
                      adapter=sha((checks.TOOLS / 'price.py').read_bytes()),
                      modules={name: sha(verified(checks.TOOLS / name, GATED)) for name in
                               ('checks.py', 'control.py', 'fnuz.py', 'route.py', 'pool.sh', 'peer.sh')},
                      sweep_inputs='identity plans only')
        yield name, dict(frame, schema='cov12b/supply/1', files=files, counts=checks.summary(files), selector=selector,
                         build=build, packet_hashes={case: sha(compact(arms))}, inputs=inputs, registration=False,
                         closure=dict(closure, joint=route.confirm(frame, blocked, entries)),
                         scope='Original path owner. Reclose D18 and require live D27 and all gates before pricing. '
                               'GA2 1->2 only. No substitution, label access or timing by builder.')


def run(write):
    first = census.OUT / ('supply-' + next(iter(CLASSES)) + '.json')
    revisions = checks.tips() if write else parse(first.read_bytes())['closure']['tips']
    for name, document in tranches(revisions):
        prediction = dict(method='F0', comparator=['F0', 'zero'], delta='Origami(T) - Origami(S)',
                          percent='100 * (F0(T) / F0(S) - 1)', numeric='sweep only after successful live admission')
        checks.emit(name, document, ['bind verified FNUZ Equality carrier', 'USO1 both arms', 'GA2 GSU 1->2'],
                    write, prediction=prediction)


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--write', action='store_true')
    run(cli.parse_args().write)
