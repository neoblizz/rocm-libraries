#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools:tools/demand python3 -B -m usotail.facts [--write] (CPU)."""

import argparse
from collections import Counter

import codex_review_demand6 as demand
import codex_review_kpanel6 as panel
import codex_review_kprobe6 as probe
import codex_review_split6 as split
from graph_origami.evidence import ROOT, encode, git, parse, publish, require, sha, unique, verified


BASE = 'd611b122582978d5cc43b7bc5c80854277527d26'
EDIT = ROOT / 'graph/edits/codex-usotail-determinism.json'
AXES = ('rows', 'cols')
INPUTS = {
    'A6': (demand.DEMAND, 'graph/origami/demand/panel.json'),
    'A7': (demand.GATE, 'graph/origami/demand/gate.json'),
    'K1': (probe.PROBE, 'graph/origami/kstart/probe.json'),
    'K3': (probe.RAW, 'graph/origami/kstart/probe-raw.json'),
    'K5': (panel.PANEL, 'graph/origami/kstart/panel.json'),
    'K6': (panel.GATE, 'graph/origami/kstart/gate-raw.json'),
    'K8': (panel.MEASURE, 'graph/origami/kstart/measure-raw.json'),
    'B1': (split.SPLIT, 'graph/splitx/plan.json'),
    'initial': (split.INITIAL, 'graph/splitx/initial.json'),
    'staged': (split.GATE_L, 'graph/splitx/gate.json'),
    'combined': (split.GATE_P, 'graph/splitx/primary/gate.json'),
}


def sources():
    git('merge-base', '--is-ancestor', BASE, 'origin/polymorphic-tensile')
    data, pins = {}, {}
    for label, (pin, path) in INPUTS.items():
        git('merge-base', '--is-ancestor', pin, BASE)
        raw = verified(path, pin)
        data[label] = parse(raw)
        pins[label] = dict(commit=pin, path=path, sha256=sha(raw))
    return data, pins


def identity(plan, row):
    cell = row['cell']
    kernel = plan['kernels'][row['uid']]
    recipe = kernel['recipe']
    require(type(row['index']) is int and row['index'] >= 0 and recipe['index'] == row['index']
            and row['uid'] == recipe['uid'] and row['symbol'] == recipe['symbol_sha256']
            and row['arch'] == recipe['arch'] == cell['arch'] and cell['batch'] == cell['GSU'] == 1
            and cell['transA'] == 'T' and cell['transB'] == 'N' and min(cell['M'], cell['N']) > 1,
            'unbound identity or vacuous duplicate axis')
    return dict(id=row['id'], uid=row['uid'], index=row['index'], symbol=row['symbol'],
                body=kernel['abi']['text_sha256'], problem=row['problem'])


def reference(source, ordinal, receipt):
    return dict(source=source, attempt=ordinal, sha256=sha(encode(receipt)))


def observation(key, refs, off, on):
    require(refs and len(on) == 2 and all(type(value) is int and value == 0 for value in on)
            and len(off) == 2 and all(type(value) is int and value >= 0 for value in off),
            'missing axis, failed or malformed bitwise gate')
    return dict(**key, receipts=refs, off_differences=dict(zip(AXES, off, strict=True)),
                uso1_differences=dict(zip(AXES, on, strict=True)))


def static(data):
    demand.gates()
    probe.probe()
    gates = panel.gates(panel.GATE)
    timed = panel.measurement()['rows']
    require([row['id'] for row in timed] == list(gates), 'K8 receipt order or support')
    results = {}
    for name, source in [('A6', 'A7'), ('K1', 'K3'), ('K5', 'K6')]:
        plan = data[name]
        observed, missing = [], []
        for row in plan['rows']:
            key = identity(plan, row)
            if name == 'K5' and row['id'] not in gates:
                require(row['lane'] == 'scheduled', 'unaccounted K5 row')
                missing.append(dict(**key, reason=panel.REASON))
                continue
            ordinal = len(observed)
            attempt = data[source]['attempts'][ordinal]
            refs = [reference(source, ordinal, attempt)]
            if name == 'A6':
                outputs, _ = demand.validation(row, plan['kernels'][row['uid']], attempt['stdout'])
                differences = [[outputs[axis, arm][0] for axis in AXES] for arm in (0, 1)]
            else:
                stage = 'probe' if name == 'K1' else 'gate'
                frame = probe.decode(row, attempt['stdout'], stage)
                differences = [[frame['outputs'][axis][arm][0] for axis in AXES] for arm in (0, 1)]
                if name == 'K5':
                    repeat = data['K8']['attempts'][ordinal]
                    again = probe.decode(row, repeat['stdout'], 'measure', frame['identity'])
                    require(again['outputs'] == frame['outputs'], 'K8 validation changed')
                    refs.append(reference('K8', ordinal, repeat))
            observed.append(observation(key, refs, *differences))
        require(len(data[source]['attempts']) == len(observed) == len({row['uid'] for row in observed}),
                'partial or duplicated static support')
        results['K8' if name == 'K5' else name] = dict(
            plan=name, arch='gfx942', dtype='f16' if name == 'A6' else 'bf16', gsu=1,
            planned=len(plan['rows']), uso1_pass_both=len(observed),
            off_failed_either=sum(any(item['off_differences'].values()) for item in observed),
            cases=observed, unverified=missing)
    return results


def split_gates(data):
    _, staged = split.staged()
    receipts, document = split.scheduled(staged)
    refs = unique((sha(encode(item)), reference(label, ordinal, item))
                  for label in ('initial', 'staged', 'combined')
                  for ordinal, item in enumerate(data[label]['attempts']))
    results = {}
    for arch, plan in data['B1']['panels'].items():
        accepted, refused = [], []
        for row in data['B1']['rows']:
            if row['arch'] != arch:
                continue
            key = identity(plan, row)
            case = row['id']
            receipt = receipts[case]
            pin = refs[sha(encode(receipt))]
            if case in document['refused']:
                refused.append(dict(**key, receipt=pin, reason=document['refused'][case]))
                continue
            require(row['parts'] in (2, 4) and document['passed'][case]['receipt_sha256'] == pin['sha256'],
                    'unbound split gate')
            lines = receipt['end']['stdout']
            split.confirm_packets(plan, row, lines)
            split.products(row, lines)
            accepted.append(dict(**key, receipt=pin, gsu=[1, row['parts']],
                                 uso1_differences=dict(rows=[0, 0], cols=[0, 0])))
        results['B-' + arch] = dict(
            plan='B1', arch=arch, dtype='bf16', planned=len(accepted) + len(refused),
            uso1_pass_both=len(accepted), distinct_uids=len({row['uid'] for row in accepted}),
            split_counts=dict(Counter(str(row['gsu'][1]) for row in accepted)),
            checks=8 * len(accepted), cases=accepted, unverified=refused)
    return results


def natural_scopes(pins):
    from usotail import hot, local, natural
    observations = {}
    for label, pin, stem, layout, arch, count in [
            ('U4', natural.U4, 'probe-gate-raw', 'TT', 'gfx942', 8),
            ('U6', hot.GATED, 'local-full-raw', 'TN', 'gfx1201', 6)]:
        path = f'graph/origami/usotail/{stem}.json'
        raw = verified(path, pin)
        pins[label] = dict(commit=pin, path=path, sha256=sha(raw))
        rows = natural.checked('probe', pin)['rows'] if label == 'U4' else local.checked(pin)
        cases = []
        for ordinal, (row, receipt) in enumerate(zip(rows, parse(raw)['attempts'], strict=True)):
            key = row['key']
            require(row['refusal'] is None and key['arch'] == arch, 'unvalidated natural gate')
            outputs = row['validation']['outputs']
            differences = [[outputs[f'{axis}:{arm}'][0] for axis in AXES] for arm in (0, 1)]
            cases.append(observation(key, [reference(label, ordinal, receipt)], *differences))
        require(len(cases) == count, 'support changed')
        observations[label] = dict(arch=arch, dtype='f16', gsu=1, layout=layout, stride='natural',
                                   driver='N' if label == 'U4' else 'M', planned=count, uso1_pass_both=count,
                                   off_failed_either=sum(any(row['off_differences'].values()) for row in cases),
                                   unverified=[], cases=cases)
    for label, pin, stem in [('prepick', natural.U4, 'local-prepick'), ('busy', hot.GATED, 'local-busy')]:
        path = f'graph/origami/usotail/{stem}.json'
        pins[label] = dict(commit=pin, path=path, sha256=sha(verified(path, pin)))
    observations['U6']['nonobservations'] = [dict(index=10484, source='prepick', reason='no PICK'),
                                             dict(index=10635, source='busy', reason='no launch')]
    return observations


def panel_scope(pins):
    from usotail import bare
    pin = 'c3d22fdd7f19e878bf7ca7006eda15c4e3a8effa'
    path = 'graph/origami/usotail/panel-gate-raw.json'
    raw = verified(path, pin)
    data = parse(raw)
    pins['U11'] = dict(commit=pin, path=path, sha256=sha(raw))
    rows = bare.controller('9d9b5f0e233d90cbd49eca77b170db60cf48826f', 'check', pin)
    records = unique((item['begin']['pins']['key']['id'], (group, ordinal, item))
                     for group in ('initial', 'remainder')
                     for ordinal, item in enumerate(data[group]['attempts']))
    require(len(rows) == len(records) == 32 and len({row['key']['uid'] for row in rows}) == 32, 'U11 support')
    cases = []
    for row in rows:
        key = row['key']
        group, ordinal, receipt = records[key['id']]
        require(row['refusal'] is None and key['arch'] == 'gfx942' and key['lane'] == 'bare'
                and encode(key) == encode(receipt['begin']['pins']['key']), 'U11 receipt mismatch')
        outputs = row['validation']['outputs']
        differences = [[outputs[f'{axis}:{arm}'][0] for axis in AXES] for arm in (0, 1)]
        ref = reference('U11', ordinal, receipt) | dict(group=group)
        cases.append(observation(key, [ref], *differences))
    return dict(arch='gfx942', dtype='f16', gsu=1, layout='TT', stride='natural', driver='N',
                planned=32, uso1_pass_both=32, off_failed_either=sum(any(row['off_differences'].values()) for row in cases),
                unverified=[], cases=cases)


def document():
    data, pins = sources()
    results = static(data) | split_gates(data) | natural_scopes(pins)
    results['U11'] = panel_scope(pins)
    for label, group in results.items():
        group.setdefault('layout', 'TN')
        group['off_failed_axes'] = None if label.startswith('B-') else {
            axis: sum(row['off_differences'][axis] > 0 for row in group['cases']) for axis in AXES}
    return dict(schema='codex-usotail/bitwise/2', edit_ops=['add_node(USO,mode=1)'],
                nodes=['USO', 'StaggerU', 'StaggerUMapping', 'K_START_SPREAD', 'SummationSplit',
                       'ROW_EQUIVALENCE', 'COLUMN_EQUIVALENCE'],
                edges=['clamp:USO1->StaggerU', 'clamp:USO1->StaggerUMapping', 'clamp:USO1->strideShift',
                       'perf:StaggerU->K_START_SPREAD', 'observed:USO1->ROW_EQUIVALENCE',
                       'observed:USO1->COLUMN_EQUIVALENCE'],
                regime='Only listed TN/TT UIDs, shapes, launch packets and two duplicate-input patterns.',
                predicted_delta=dict(path='USO1 -> clamp stagger -> common K order within each partition',
                                     expected_unequal_elements_per_axis=0, time=None),
                measured_delta=None, evidence=pins, facts=results,
                scope=['Retrospective gate replay. No new timings. Refused and missing cases are not passes.',
                       'Natural TT N-driven U4/U11 failed OFF columns only; TN M-driven U6 failed OFF rows only.',
                       'Observed direction varies with layout and driver; not a causal contrast between layouts.',
                       'B: USO1 in both arms, two repeats per axis per arm. Array order is g=1, then g=2 or 4.',
                       'Not equality across modes, partitions, shapes or reduction orders. No OFF arm at g>1.'])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    result = document()
    publish(EDIT, encode(result), parser.parse_args().write)
    for label, summary in result['facts'].items():
        print(label, {key: value for key, value in summary.items() if key not in ('cases', 'unverified')})
