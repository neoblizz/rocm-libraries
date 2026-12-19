#!/usr/bin/env python3
"""Usage: git fetch origin; tools/cover11/cpu.sh python3 -B -m cov12b.aux_supply [--write]. No held-out prices."""

import argparse
from collections import Counter
from copy import deepcopy
import subprocess

import yaml

from codex_review_library import LLVM
from cov12b import aux_control as control, aux_price, aux_wire, census, charge, checks, oracle, oracle_replay, outputs, route, side
from graph_origami.evidence import ROOT, encode, parse, require, sha, unique, verified
from perfwave9.panel import compact, uid_number
from sk11 import fresh


GATED = '1f48dbbed252b74350c96cbebde82700c7ccea64'
CLASSES = {'auxiliary_E': side.HALF, 'fp8_E': side.FNUZ}


def proof(blocked, closure):
    reservation, digest = control.registered(GATED)
    gate = parse(verified(oracle.GATE, GATED))
    oracle_replay.verify(parse(verified(oracle_replay.OUT, GATED)), gate)
    seal = control.seal(oracle.EDIT, oracle_replay.PIN)
    record = closure['plans'][control.PLAN.relative_to(ROOT.parent).as_posix()]
    require(record == dict(rows=2, sha256=digest) and digest == seal['plan'] and not closure['rechecked'] and
            all(sha(verified(checks.TOOLS / name, GATED)) == value for name, value in seal['oracle_modules'].items()),
            'changed B7 verifier or exposure')
    for row in reservation['rows']:
        require(str(uid_number(row['uid'])) in blocked['uid'] and all(row[key] in blocked[key] for key in
                ('symbol', 'body', 'code', 'problem')), 'control not fully excluded')
    arms = side.bind(reservation, verified(control.PACKETS, GATED).decode('ascii'))
    jobs = parse(verified(oracle.JOBS, GATED))
    require(jobs['build'] == seal['build'] and jobs['plan_sha256'] == digest and
            all(jobs['jobs'][row['id']]['command'] == side.command(row, arms[row['id']], ['ST'])
                for row in reservation['rows']), 'different B7 commands')
    return arms, jobs['build'], dict(registration=digest, jobs=seal['jobs'], veto=seal['veto'], seal=oracle_replay.PIN,
            gate=sha(compact(gate)), captures=sha(verified(oracle_replay.OUT, GATED)), admitted=16,
            controls=list(control.CONTROLS), verifier=seal['oracle_modules'], archive=seal['archive'])


def helper_schema(release, packet):
    image = oracle.folder(release) / 'Kernels.so-000-gfx942.hsaco'
    notes = subprocess.check_output([LLVM / 'llvm-readelf', '--notes', image], text=True)
    matches = []
    for note in notes.split('AMDGPU Metadata:\n')[1:]:
        document = yaml.load(note.lstrip().split('\n...')[0], Loader=yaml.CSafeLoader)
        matches.extend(entry for entry in document['amdhsa.kernels'] if sha(entry['.name'].encode()) == packet['symbol'])
    require(len(matches) == 1, 'not one serialized helper')
    entry, = matches
    fields = entry['.args']
    require(fields[0] == {'.offset': 0, '.size': len(packet['raw']) * 4 - 24, '.value_kind': 'by_value'} and
            packet['width'] <= entry['.max_flat_workgroup_size'], 'wrong helper argument or workgroup')
    return dict(args_sha256=sha(encode(fields)), segment=entry['.kernarg_segment_size'])


def interface(row, arms, kernel):
    require(set(arms) == {'S', 'T'} and all(item['mask'] == 3 and item['mode'] == 1 and not item['wgm']
            for item in arms.values()), 'non-strict E pair')
    launches = [item['launches'] for item in (arms['S'], arms['T'])]
    expected = 128 if row['id'] == control.CONTROLS[1] else 256
    require(list(map(len, launches)) == [1, 2] and kernel['threads'] == expected and
            [call['width'] for calls in launches for call in calls] == [expected, expected, 256],
            'wrong original workgroup, split or E owner')
    return dict(release=row['release'], dtype=row['cell']['dtype'], bias=row['bias_type'], out=row['out'],
                auxiliary=row['auxiliary'], epilogue=row['epilogue'], scale_ab=row['scale_ab'],
                packet_bytes=[4 * len(call['raw']) for calls in launches for call in calls],
                instruction=kernel['recipe']['size']['matrixInstruction'],
                main={key: kernel['abi'][key] for key in ('args_sha256', 'packed', 'segment')},
                helper=helper_schema(row['release'], launches[1][1]))


def support(row, arms, witness):
    """Verify service availability without computing any held-out cost or contrast."""
    width = {'f16': 2, 'fp8': 1}[row['out']]
    available = {(cell['width'], cell['threads'], cell['groups']) for cell in aux_price.rates()
                 if cell['elements_per_us'] and cell['elements_per_us'] > 0}
    receipt = dict(main_threads=arms['S']['launches'][0]['width'], control_main_threads=witness['S']['launches'][0]['width'])
    for arm in 'ST':
        writer = arms[arm]['launches'][-1]
        active = min(writer['groups'], charge.GRID[-1])
        lower = max(count for count in charge.GRID if count <= active)
        upper = min(count for count in charge.GRID if count >= active)
        require(all((width, writer['width'], count) in available for count in (lower, upper)), 'unpriced E writer')
        receipt[arm] = dict(active=active, bracket=[lower, upper], threads=writer['width'], d_bytes=width)
    receipt['same_helper_symbol_as_control'] = arms['T']['launches'][1]['symbol'] == witness['T']['launches'][1]['symbol']
    return receipt


def decisions(report, name, rows, exposed):
    files = {path: deepcopy(record) for path, record in report['files'].items() if record['tranche'] == name}
    by_case = unique((row['id'], row) for row in report['diagnostic']['rows'])
    nominees = unique((row['problem'], row) for row in rows)
    for path, record in files.items():
        for decision in record['decisions']:
            if decision['reason'] != 'E_charge_and_proof_required':
                continue
            row = by_case[decision['id']]
            require(row['logic_file'] == path and row['index'] == decision['index'] and
                    row['release'] == CLASSES[name], 'different auxiliary key')
            if row['problem'] == exposed['problem']:
                decision['reason'] = 'public_control' if row == exposed else 'same_problem_as_control'
            else:
                offered = nominees[row['problem']]
                if row == offered:
                    record['fresh'].append(row['id'])
                    decision['reason'] = 'fresh'
                else:
                    decision.update(reason='same_problem_as_offer', offer=offered['id'])
        record['reasons'] = Counter(item['reason'] for item in record['decisions'])
    require(all(files[row['logic_file']]['fresh'] == [row['id']] for row in rows), 'not the exact key')
    return files


def tranches(revisions):
    report = control.screen()
    controls, offers = control.choose(report)
    blocked, entries, closure = route.closure(revisions)
    proved, build, evidence = proof(blocked, closure)
    require(all(fresh.fresh(row, blocked) for row in offers), 'later reservation intersects a B4 nominee; no replacement')
    closure['joint_both'] = route.confirm(aux_wire.frame_for(report, offers), blocked, entries)
    for name, release in CLASSES.items():
        exposed, = [row for row in controls if row['release'] == release]
        rows = [row for row in offers if row['release'] == release]
        frame = aux_wire.frame_for(report, rows)
        selector = aux_wire.d27(frame, report['preflight'])
        raw, receipt, jobs = oracle.serialize(frame, report['preflight'])
        require(all(receipt[key] == build[key] for key in ('hip', 'host', 'libraries', 'pack', 'pack_source',
                'probe', 'probe_source')) and receipt['releases'][release] == build['releases'][release],
                'different runtime or image')
        packets = side.bind(frame, raw.decode('ascii'))
        witness = proved[exposed['id']]
        contract = interface(exposed, witness, report['diagnostic']['kernels'][exposed['uid']])
        service = {}
        for row in rows:
            case = row['id']
            require(interface(row, packets[case], frame['kernels'][row['uid']]) == contract
                    and sha(compact(packets[case])) == jobs[case]['packets_sha256'],
                    'unproven E packet carrier')
            service[case] = support(row, packets[case], witness)
        files = decisions(report, name, rows, exposed)
        inputs = dict(builder=GATED, screen=sha(verified(outputs.OUT, control.SCREEN)), pin=control.SCREEN,
                      policy=report['inputs']['policy'], model=report['inputs']['model'], proofs=evidence,
                      rates=aux_price.DIGEST, service=aux_price.SERVICE, source=sha((checks.TOOLS / 'aux_supply.py').read_bytes()),
                      modules=parse(verified(control.PLAN, GATED))['inputs']['modules'],
                      price=sha(verified(checks.TOOLS / 'aux_price.py', GATED)), sweep_inputs='identity plans only')
        yield name, dict(frame, schema='cov12b/supply/1', registration=False, files=files, counts=checks.summary(files),
                         closure=dict(closure, joint=route.confirm(frame, blocked, entries)), selector=selector, build=receipt,
                         packet_hashes={case: task['packets_sha256'] for case, task in jobs.items()}, inputs=inputs,
                         proof_case=exposed['id'], interface=contract, writer_support=service, probe=oracle.PROBE,
                         scope='B7 carrier only. Reclose D18 and check original release, live D27 and D/E on each key. '
                               'F0 + independent E service vs F0 and zero after gate. Not timed coverage.')


def run(write):
    first = census.OUT / 'supply-auxiliary_E.json'
    revisions = checks.tips() if write else parse(first.read_bytes())['closure']['tips']
    for name, document in tranches(revisions):
        prediction = dict(method=aux_price.METHOD, comparator=['F0', 'zero'], rates=aux_price.DIGEST,
                          graph_path='GSU -> main/PostGSU writer -> FP32 to Half E + store and ReLU -> TIME',
                          delta='(Origami F0(T) + E(T)) - (Origami F0(S) + E(S))',
                          percent='100 * ((F0(T) + E(T)) / (F0(S) + E(S)) - 1)',
                          numeric='sweep only after successful live admission, freeze before timing')
        checks.emit(name, document, ['bind B7 forward Half E and ReLU', 'USO1 on both arms', 'GA2 GSU 1->2',
                    'add perf:EPILOGUE->TIME at the final writer using B5a rates'], write, prediction=prediction)


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--write', action='store_true')
    run(cli.parse_args().write)
