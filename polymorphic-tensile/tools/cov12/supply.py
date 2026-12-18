#!/usr/bin/env python3
"""Usage: git fetch origin; tools/cover11/cpu.sh python3 -B -m cov12.supply x4e|x4p|x4v [--write]."""

import argparse
from collections import Counter, defaultdict
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from cover11.coverage import check_gate
from eval10 import panel, strata
from eval12 import census, history, plan, preflight, screen
from eval12.forecast import packets_for
from graph_origami.evidence import ROOT, encode, parse, require, sha, verified
from perfwave9 import inline
from perfwave9.panel import compact, save, uid_number
from sk11 import fresh
from tcov11 import dense, mixed, preflight as selector

from cov12 import census as residual, history as reservations, route


BASE = '8290d52d750'
CLASSES = ('x4e', 'x4p', 'x4v')
OWNER = 'codex-tcov11'
SOURCES = ('history.py', 'route.py', 'supply.py', 'census.py')


def path(name):
    return residual.OUT / f'supply-{name}.json'


def controls(name, blocked, releases):
    """Verify previously exposed controls. The only forecasts computed here are on these old controls."""
    root = ROOT / 'graph' / OWNER
    files = {suffix: verified(root / f'{name}a-{suffix}', residual.EVAL)
             for suffix in ('plan.json', 'packets.tsv', 'gate.json', 'jobs.json')}
    ledger = verified(root / f'{name}-exclusions.json', residual.EVAL)
    require(sha(ledger) == parse(verified(history.ARTIFACT, residual.EVAL))['prior']['proofs'][name]
            and parse(ledger)['releases'] == releases, 'control history mismatch')
    frame, jobs, gate = [parse(files[key + '.json']) for key in ('plan', 'jobs', 'gate')]
    packets = files['packets.tsv']
    require(jobs['plan_sha256'] == sha(files['plan.json']) and jobs['build']['packets_sha256'] == sha(packets)
            and gate['device'].startswith('DEVICE gfx942 304 ') and gate['run']['codes'] == [0], 'wrong gate')
    check_gate(frame['rows'], gate, jobs)
    mixed.bind(frame, packets.decode('ascii'))
    for row in frame['rows']:
        require(str(uid_number(row['uid'])) in blocked['uid'] and
                all(row[key] in blocked[key] for key in ('symbol', 'body', 'code', 'problem')), 'unprotected proof')
    receipt = dict(inputs={key: sha(raw) for key, raw in files.items()}, exclusions=sha(ledger),
                   exposed=len(frame['rows']), checks=8 * len(frame['rows']))
    if name in route.ABIS:
        rows = [row for row in frame['rows'] if row['ga'] == 2]
        raw = packets_for(packets, {row['id'] for row in rows})
        tested = route.prices(dict(frame, rows=rows, extension=name, abi=route.ABIS[name]),
                              raw.decode('ascii'), power_cap_w=750, cus=304)
        receipt['exposed_F0'] = {case: item['predicted_delta'] for case, item in tested.items()}
    return frame, receipt


def candidate(shape, kernel, blocked):
    refusal = dense.schedule(kernel, blocked)
    if refusal:
        return refusal, None
    reason, row = dense.candidate(shape, kernel, blocked)
    if reason == 'allocation_bound':
        refusal, row = strata.candidate(shape, kernel, blocked)
        if row is None:
            return 'physical:' + refusal, None
        refusal = inline.refusal(row, max(row['parts'], row['natural']))
        if refusal:
            return 'physical:' + refusal, None
        row['cell']['dtypeB'] = kernel['dtypeB']
        row.update(logic_file='gfx942/' + kernel['family'] + '/' + kernel['filename'], code=kernel['abi']['code'],
                   **{key: kernel[key] for key in ('extension', 'epilogue', 'scale_ab', 'scale_cd', 'bias')})
    elif row is None:
        return reason, None
    if row['ga'] != 2 or (row['natural'], row['parts']) not in ((1, 2), (2, 1)):
        return 'outside_C2_GA2', None
    require(fresh.fresh(row, blocked), 'missed exposure')
    case = sha(compact([row['logic_file'], row['uid'], row['problem']]))[:16]
    row.update(id='cov12-' + case, wire=row['extension'], noise_cell=panel.category(row),
               stratum='F' if reason == 'allocation_bound' else 'L')
    mixed.identity(row, kernel)
    return 'structural_' + row['stratum'], row


def independent(rows, aliases):
    """One per component and problem. Scarce files first; no selection by price."""
    files = defaultdict(list)
    for row in rows:
        files[row['logic_file']].append(row)
    order = sorted(files, key=lambda file: (len(files[file]), file))
    for group in files.values():
        group.sort(key=lambda row: row['id'], reverse=True)
    selected, excluded, components, problems = [], {}, set(), set()
    while any(files.values()):
        for file in order:
            while files[file]:
                row = files[file].pop()
                component = aliases[str(uid_number(row['uid']))]
                if component in components or row['problem'] in problems:
                    excluded[row['id']] = 'component' if component in components else 'problem'
                    continue
                selected.append(row)
                components.add(component)
                problems.add(row['problem'])
                break
    return selected, excluded


def serialize(frame, remote=False):
    """Use eval12's local/peer serializer and command decoder with the original typed probe."""
    name = frame['extension']
    with patch.dict(preflight.WIRES, {name: mixed}), patch.dict(plan.PROBES, {name: (OWNER, route.ABIS[name])}):
        raw, build, jobs = plan.serialize(frame, name, remote)
    bound = route.bind(frame, raw.decode('ascii'))
    require(all(sha(compact(item)) == jobs[case]['packets_sha256'] for case, item in bound.items()),
            'binding and protocol disagree')
    return raw, build, jobs


def scan(name, manifest, proof, blocked, source):
    files, accepted, kernels = {}, [], {}
    binary, selector_receipt = selector.binary(route.ABIS[name]) if name in route.ABIS else (None, None)
    with TemporaryDirectory() as directory:
        for job in census.tables(name, manifest):
            release, folder, prefix = job
            file, header, items, keys = census.read(name, job, manifest)
            if file not in source:
                continue
            require(file not in files and source[file]['extension'] == name and header['source'] == source[file]['source']
                    and header == proof['releases'][release]['tables'][prefix], 'not the proof release')
            link = Path(directory) / release
            if not link.exists():
                link.symlink_to(folder, target_is_directory=True)
            require(link.resolve() == folder.resolve(), 'wrong selector directory')
            counts, batch, local = Counter(), [], {}
            for shape, index in keys:
                reason, row = candidate(shape, items[index], blocked)
                counts[reason] += 1
                if row:
                    require(row['logic_file'] == file and local.setdefault(row['uid'], items[index]) == items[index],
                            'ambiguous UID or source path')
                    batch.append(row)
            entry = dict(source=header['source'], table=header['table'], image=header['image'], release=release,
                         keys=len(keys), reasons=counts, structural=len(batch), accepted=0, fresh=[], **residual.partition(file))
            files[file] = entry
            if batch:
                require(binary is not None, 'new vector route needs separate D27')
                with patch.dict(preflight.WIRES, {name: mixed}):
                    passed, decision = preflight.eligible(dict(rows=batch, kernels=local), name, binary, directory)
                entry.update(d27=decision, accepted=len(passed))
                for row in passed:
                    kernels[row['id']] = local[row['uid']]
                    accepted.append(row)
    require(files.keys() == {file for file, row in source.items() if row.get('extension') == name}, 'missed table')
    return files, selector_receipt, accepted, kernels


def build(name, revisions):
    blocked, entries, manifests, provenance = reservations.closure(revisions)
    raw = verified(residual.OUTPUT, BASE)
    source = parse(raw)['files']
    manifest = manifests[name]
    proof, exposed = controls(name, blocked, manifest)
    files, d27, accepted, kernels = scan(name, manifest, proof, blocked, source)
    rows, omitted = independent(accepted, screen.components(entries))
    require(len(rows) + len(omitted) == len(accepted) == len(kernels), 'duplicate accepted case')
    provenance['joint'] = history.check(rows, blocked, entries) if rows else None
    root = ROOT / 'tools/cov12'
    inputs = dict(eval=residual.EVAL, model=residual.MODEL, residual=sha(raw), proofs=exposed,
                  builder={key: sha((root / key).read_bytes()) for key in SOURCES},
                  p1={key: sha(verified(key, residual.MODEL)) for key in ('tools/model12/pricing.py',
                                                                        'graph/pricing/mi300x.json')},
                  census=sha(verified(history.path(name, 'census.json'), residual.EVAL)),
                  history=sha(verified(history.ARTIFACT, residual.EVAL)))
    document = dict(schema='cov12/supply/1', extension=name, abi=route.ABIS.get(name), files=files, rows=rows,
                    inputs=inputs, closure=provenance, selector=d27, withheld=omitted, registration=False,
                    scope='GA2 Equality only. Reclose D18 under lock, recheck D27 live, then forecast and freeze. '
                          'No timings, no sweep labels or scores, no kernel selection by price.')
    if rows:
        directory = {row['uid']: kernels[row['id']] for row in rows}
        releases = {row['release']: proof['releases'][row['release']] for row in rows}
        frame = dict(document, cohort='C2', kernels=directory, releases=releases)
        stream, receipt, jobs = serialize(frame)
        require(receipt['packets_sha256'] == sha(stream), 'changed packet digest')
        document.update(kernels=directory, releases=releases, build=receipt,
                        packet_hashes={case: job['packets_sha256'] for case, job in jobs.items()})
        for row in rows:
            files[row['logic_file']]['fresh'].append(row['id'])
    document['counts'] = dict(screened_files=len(files), keys=sum(item['keys'] for item in files.values()),
                              structural=sum(item['structural'] for item in files.values()), d27=len(accepted),
                              unique=len(rows), unlocked=sum(bool(item['fresh']) for item in files.values()),
                              files_by_owner=Counter(item['owner'] for item in files.values() if item['fresh']),
                              cells=Counter(row['noise_cell'] for row in rows))
    return document


def edit(document):
    name = document['extension']
    formula = dict(method='F0', delta='Origami(T) - Origami(S)', delta_pct='100 * (F0(T) / F0(S) - 1)',
                   comparator_pct=0, rule='P1 GA2-other. Numeric forecasts only by sweeps after live D27.')
    return dict(schema='cov12/binding/1', id='codex-cov12-' + name, regime='gfx942 304 CU 750 W, USO=1, batch=1, ' + name,
                ops=['bind typed Equality packet without relabeling', 'admit allocation-only F envelopes',
                     'same incumbent GA2 GSU 1->2 or natural 2->1'], structural_changes=[],
                nodes=['GlobalSplitU', 'GRID_FILL', 'WORKSPACE', 'POSTGSU', 'TIME'],
                edges=['perf:SummationSplit->GRID_FILL', 'perf:GRID_FILL->TIME'],
                graph_path='Selected Equality launch -> GlobalSplitU -> grid fill and native reduction -> F0 -> TIME',
                predicted_delta=formula if document['rows'] else None, measured_delta=None,
                evidence=dict(supply=str(path(name).relative_to(ROOT)), sha256=sha(compact(document)),
                              counts=document['counts'], inputs=document['inputs'], sweep_inputs='identity plans only'))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('name', choices=CLASSES)
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    output = path(args.name)
    tips = reservations.tips() if args.write else parse(output.read_bytes())['closure']['tips']
    result = build(args.name, tips)
    save(output, compact(result), args.write)
    save(ROOT / 'graph/edits' / f'codex-cov12-{args.name}.json', encode(edit(result)), args.write)
    print(args.name, sha(compact(result)), result['counts'])
