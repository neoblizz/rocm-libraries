#!/usr/bin/env python3
"""Usage: tools/cover11/cpu.sh python3 -B -m xcov11.forecast L8 [--write]. P7: no timing or score inputs."""

import argparse
from collections import Counter
from datetime import datetime

from cover11 import forecast as typed
from graph_origami.evidence import ROOT, git, parse, require, sha, verified
from perfwave9.panel import compact, save
from xcov11 import admit, census, price


TOOLS = ROOT / 'tools/xcov11'
SOURCES = ('admit.py', 'forecast.py', 'inventory.py', 'price.py', 'proof.py', 'releases.py', 'swizzle.py', 'wire.py')


def service_inputs(frame, packets):
    """Project source MBSK metadata to the phase-10 service ABI; leave the registered kernels untouched."""
    kernels, modes = {}, Counter()
    for row in frame['rows']:
        uid, mode = row['uid'], row['ga']
        kernel = frame['kernels'][uid]
        source = kernel['mbsk']
        require(mode == kernel['recipe']['size']['globalAccumulation'] and mode in (2, 3)
                and source in ((-1, 0) if mode == 2 else (0,)), 'unbound prefetch mode')
        for item in packets[row['id']].values():
            require(len(item['launches']) == 1 + int(mode == 2 and item['gsu'] > 1), 'wrong reduction ABI')
        service = 0 if mode == 3 else -1
        modes[f'GA{mode}/{source}->{service}'] += 1
        kernels[uid] = dict(kernel, mbsk=service)
    return dict(frame, kernels=kernels), modes


def validate(frame, rows, expected):
    require(rows.keys() == {row['id'] for row in frame['rows']} and len(rows) == len(frame['rows']), 'case mismatch')
    fields = ('uid', 'body', 'symbol', 'problem', 'ga', 'natural', 'parts')
    for source in frame['rows']:
        row = rows[source['id']]
        require(all(row[key] == source[key] for key in fields) and row['comparisons'] == {price.EDIT: {'edit': 'ST'}},
                'different forecast incumbent or edit')
        cycles = row['cycles']
        require(set(cycles) == {'S', 'T'} and all(len(costs) == 4 for costs in cycles.values())
                and row['delta_pct'] == {price.EDIT: {'edit': price.typed.deltas(cycles)}}, 'wrong endpoint ratios')
        if source['cell']['dtype'] not in ('bf16', 'f16'):
            require(all(costs[0] == costs[1] for costs in cycles.values()), 'Fp must equal F0')
    bound = sha(compact({case: row['packets_sha256'] for case, row in rows.items()}))
    require(bound == expected, 'different ID to ST binding')


def document(group, pin, model):
    previous, parent, profile = model
    admission = verified(census.OUT / (group.lower() + '-admission.json'), pin)
    receipt = parse(admission)
    checks = receipt['checks']
    frame, packets, binding = admit.registration(group, receipt['peer'])
    ledger = frame['history']
    require(receipt == dict(schema='cover11/admission/1', **binding, checks=checks, history=admit.prior.HISTORY,
                            panel_a=admit.prior.FIRST) and checks['bodies'] == len(frame['rows']) and not any(checks['hits'].values())
            and checks['proof_ledgers'] == ledger['proof_ledgers'] and checks['predecessors'] == ledger['predecessors']
            and checks['joint_sha256'] == ledger['closure_sha256'] and checks['trimmed'] == ledger['trimmed']
            and not checks['trimmed']['hits'] and checks['proofs_sha256'] == ledger['proof_ledger_sha256']
            == sha(verified(census.OUT / (frame['extension'] + '-exclusions.json'), pin)), 'admission mismatch')
    wrappers = {name: sha(verified(TOOLS / name, pin)) for name in SOURCES}
    require(wrappers['price.py'] == frame['prerequisite']['price_sha256']
            and price.METHODS == ['F0', 'Fp', 'F2', 'F2+GA3', 'zero'], 'different price implementation or arms')
    inputs, modes = service_inputs(frame, packets)
    rows, components = price.prices(inputs, packets, parent, profile)
    validate(frame, rows, checks['binding'])
    paths = typed.graph_paths(previous, price.METHODS, group)
    paths['Fp'] = ('Half/BFloat16 pressure only: ' + previous['graph_paths']['Fp'] + '; otherwise Fp = F0')
    operations = [operation for operation in previous['ops'] if operation.get('name') != 'Fp+M']
    operations.append(dict(op='bind typed launch to existing graph', name=group, structural_changes=[],
                           edit='Hold incumbent and USO1 fixed; auto split g>1 to 1, else 1 to 2'))
    regime = ('native Float 16x16x4, not XFloat32' if group == 'L8'
              else 'TN packed input, preparation outside both arms; no sparse metadata')
    result = dict(schema='cover11/held/1', **binding, parent=typed.PRIOR, tranche=group, methods=price.METHODS,
                  primary=dict(frame['primary'], metric='median absolute log-ratio error difference',
                               rule='paired bootstrap over bodies; upper 95% endpoint strictly below zero'),
                  secondaries=frame['secondary'], regime='MI300X gfx942 304 CU 750 W; same static USO1 incumbent; ' + regime,
                  units='100 * (T / S - 1), percent. Positive means slower. Cycles exclude the zero comparator.',
                  ops=operations, graph_paths=paths, **{key: previous[key] for key in typed.INHERIT},
                  inherited=previous['inherited'], wrapper=wrappers, refill=profile, disjoint_sha256=sha(admission),
                  coverage=checks, components_sha256=sha(components), rows=rows, source_to_service_mbsk=modes,
                  fallback=Counter(row['native_fallback'] or 'inline' for row in rows.values()))
    return result, components


def publish(group, write):
    tag = group.lower()
    held = census.OUT / ('held-' + tag + '.json')
    name = 'codex-xcov11-' + tag + '-forecast'
    graph = ROOT / 'graph/edits' / (name + '.json')
    if write:
        require(not held.exists() and not graph.exists(), 'panel already frozen')
        pin = git('rev-parse', 'HEAD')
        git('merge-base', '--is-ancestor', pin, admit.OWNER)
        instant = datetime.now().astimezone().isoformat()
    else:
        original = parse(graph.read_bytes())
        pin, instant = original['model_commit'], original['frozen_at']
    model = typed.check()
    result, components = document(group, pin, model)
    raw = compact(result)
    record = typed.record(group, result, raw, model[0], pin, instant)
    record.update(id=name, predicted_delta=str(held.relative_to(ROOT)) + ':rows[case].delta_pct.gsu_strict.edit')
    record['evidence']['case_to_ST_sha256'] = result['coverage']['binding']
    edit = compact(record)
    require(max(len(raw), len(edit)) < 5_000_000, 'split prediction artifact before publishing')
    bills = (census.OUT if len(components) < 5_000_000 else census.DATA) / (tag + '-components.jsonl')
    for path, payload in ((held, raw), (graph, edit), (bills, components)):
        save(path, payload, write)
        print(path.name, sha(payload), len(payload))
    print('rows', len(result['rows']), result['fallback'])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('group', choices=admit.EXTENSIONS)
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    publish(args.group, args.write)
