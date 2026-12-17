#!/usr/bin/env python3
"""Usage: tools/codex_review_price7.py [--test SHA]. Bind split forecasts to C2, S1 and the live packets."""

import argparse
from math import ceil, isclose, isfinite

from codex_review_split7 import (DESIGN, LOCAL, PLACEMENT, PRIMARY, ROOT, S1, blob, document, encode, git, images,
                                 parse, placement, require, revision, sha, unique)


PROBE = '0da9213644b'
META = ('id', 'arch', 'uid', 'index', 'body', 'source', 'problem', 'exact', 'lane', 'stratum', 'tiles', 'slots',
        'parts', 'workspace', 'padded', 'edit')


def frame(role):
    plan = document(revision(DESIGN), 'plan')
    if role == 'probe':
        plan['rows'].extend(document(revision(S1), 'supplement')['rows'])
    else:
        plan['rows'], _ = placement()
    plan['rows'] = [row for row in plan['rows'] if row['role'] == role]
    return plan


def gates(role, at):
    base = document(at, role + '-gate')
    extra = document(at, 's1-gate' if role == 'probe' else 'moved-gate')
    require(encode(base) == encode(document(S1 if role == 'probe' else PLACEMENT, role + '-gate')), 'changed gates')
    result = dict(role=role, plan_sha256=base['plan_sha256'], supplement_sha256=sha(blob(S1, ROOT + 'supplement.json')),
                  archives={item['stage']: sha(encode(item)) for item in (base, extra)})
    for name in ('passed', 'refused'):
        result[name] = unique((key, value) for item in (base, extra) for key, value in item[name].items())
    return result


def features(row):
    area = row['cell']['M'] * row['cell']['N']
    parts, groups, slots = row['parts'], row['tiles'], row['slots']
    return dict(dense_bytes=4 * parts * area, post_bytes=(4 * parts + 2) * area,
                excess_bytes=(4 * parts - 2) * area, extra_rounds=ceil(parts * groups / slots) - ceil(groups / slots))


def support(plan, constants):
    probes = frame('probe')['rows']
    ranges = {}
    for arch in (PRIMARY, LOCAL):
        admitted = {case for pair in constants['arches'][arch]['pairs'] for case in pair['ids']}
        predictors = [features(row) for row in probes if row['arch'] == arch and row['id'] in admitted]
        require(len(predictors) == len(admitted) == (20 if arch == PRIMARY else 16), 'incomplete probe support')
        ranges[arch] = {name: (min(item[name] for item in predictors), max(item[name] for item in predictors))
                        for name in ('dense_bytes', 'post_bytes', 'excess_bytes')}
    output = {}
    for row in plan['rows']:
        outside = []
        for name, (low, high) in ranges[row['arch']].items():
            observed = features(row)[name]
            if not low <= observed <= high:
                outside.append(name + (':below' if observed < low else ':above'))
        output[row['id']] = dict(extrapolated=bool(outside), outside=outside, K=row['cell']['K'],
                                 macro=row['macro'], layout=row['layout'])
    return output


def check(row, panel, capture, price, rates=None):
    launch = [entry[0] for entry in images(panel, row)]
    require(all(encode(capture[key]) == encode(row[key]) == encode(price[key]) for key in ('index', 'uid', 'body', 'symbol'))
            and all(capture[key] == row[key] for key in ('id', 'lane', 'problem', 'source', 'padded'))
            and sha(encode(capture)) == price['capture_sha256'] and capture['packets'] == price['packets'] == launch
            and price['changed'] == ['GSU'] and price['features'] == features(row), 'inconsistent forecast identity')
    methods = {'stock', 'ext'}
    if rates:
        methods.add('ext+cost')
        if rates['round'] is not None:
            methods.add('ext+round')
    for side, parts in [('before', 1), ('after', row['parts'])]:
        value = price[side]
        flags = value['stock_launch']['flags']
        grid, info, trace = parts * row['tiles'], value['launch'], value['diagnostics']
        split = parts > 1
        require(set(value['cycles']) == methods and all(type(cost) in (int, float) and isfinite(cost) and cost > 0
                for cost in value['cycles'].values()) and info['parts'] == parts and not any(info['stagger'].values())
                and info['grid'] == trace['grid'] == grid and info['warm'] and not info['work_stealing']
                and not info['dynamic'] and info['reduction'] == ('parallel' if split else None)
                and ('dp_gsu_unmodeled' in flags) == split and (value['native_post'] > 0 if split else value['native_post'] == 0)
                and trace['partial_reads'] == trace['partial_writes'] == (grid if split else 0)
                and isclose(trace['partial_bytes'], 2 * row['workspace'] if split else 0, rel_tol=1e-12), 'launch or cost')
        if rates:
            require(rates['arch'] == row['arch'], 'wrong architecture')
            for arm, slope, regressor in [('ext+cost', 'W', 'excess_bytes'), ('ext+round', 'round', 'extra_rounds')]:
                if arm in methods:
                    replacement = rates['F'] + rates['R'] * price['features']['post_bytes'] + rates[slope] * price['features'][regressor]
                    expected = value['cycles']['ext'] - value['native_post'] + (replacement if split else 0)
                    require(isclose(value['cycles'][arm], expected, rel_tol=1e-14), 'incorrect post replacement')
    before, after = (price[side]['cycles'] for side in ('before', 'after'))
    delta = {key: after[key] - before[key] for key in methods}
    changes = {key: 100 * delta[key] / before[key] for key in methods} | {'zero': 0.0}
    require(delta['stock'] == 0 and price['delta_cycles'] == delta and price['delta_pct'] == changes, 'wrong delta')
    if row['role'] == 'probe':
        components = dict(D=before['ext'], M=after['ext'] - price['after']['native_post'], C=after['ext'])
        clock = {PRIMARY: 2100, LOCAL: 2970}[row['arch']]
        require(not rates and min(components.values()) > 0 and price['component_cycles'] == components
                and price['predicted_us'] == {key: value / clock for key, value in components.items()}, 'probe components')


def review(role, value):
    at = revision(value)
    plan = frame(role)
    frozen = document(at, role + '-freeze')
    graph = parse(blob(at, f'graph/edits/codex-splitcost-{role}-freeze.json'))
    gate = gates(role, revision(frozen['gate_pin']))
    git('merge-base', '--is-ancestor', frozen['gate_pin'], revision(frozen['model_pin']))
    git('merge-base', '--is-ancestor', frozen['model_pin'], at)
    require(frozen['design'] == DESIGN and frozen['gate_sha256'] == sha(encode(gate))
            and frozen['role'] == role and frozen['supplement'] == revision(S1), 'unregistered freeze')
    expected = {ROOT + name + '.json': sha(blob(pin, ROOT + name + '.json'))
                for name, pin in [('plan', DESIGN), ('supplement', S1), (role + '-freeze', at)]}
    constants = None
    if role == 'test':
        constants = document(revision(frozen['constants_pin']), 'constants')
        expected[ROOT + 'constants.json'] = sha(encode(constants))
        expected[ROOT + 'placement.json'] = sha(blob(PLACEMENT, ROOT + 'placement.json'))
        require(frozen['constants_pin'] == revision('b04e7717bee')
                and frozen['constants_sha256'] == expected[ROOT + 'constants.json']
                and frozen['placement_sha256'] == expected[ROOT + 'placement.json']
                and frozen['timing_lanes'] == {PRIMARY: 'bare', LOCAL: 'local'}
                and frozen['support'] == support(plan, constants) and frozen['primary'] == plan['primary']
                and frozen['resamples'] == 10000 and frozen['seed'] == 6106, 'changed test contract')
    else:
        require(frozen['constants_pin'] is None and frozen['constants_sha256'] is None, 'premature fit')
    require(graph['evidence'] == expected and frozen['plan_sha256'] == expected[ROOT + 'plan.json']
            and frozen['supplement_sha256'] == expected[ROOT + 'supplement.json'], 'graph or design')
    forecasts, refused = frozen['forecasts'], frozen['refused']
    if role == 'test':
        invalid = document(revision('5386f4c5dca'), 'identity')['stock_refused']
        require(refused == gate['refused'] | {key: 'stock_rejected' for key in invalid}
                and len(refused) == 9, 'removed valid cases or priced refusals')
    ids = unique((row['id'], row) for row in plan['rows']).keys()
    require(forecasts and ids == forecasts.keys() | refused.keys() == gate['passed'].keys() | gate['refused'].keys()
            and forecasts.keys().isdisjoint(refused) and gate['passed'].keys().isdisjoint(gate['refused'])
            and all(refused[key] == reason for key, reason in gate['refused'].items()), 'coverage')
    for row, linked in zip(plan['rows'], graph['rows'], strict=True):
        case, arch = row['id'], row['arch']
        record = forecasts.get(case)
        if case in forecasts:
            rates = constants['arches'][arch]['rates'] if constants else None
            require(role == 'probe' or rates, 'unpriced architecture')
            check(row, plan['panels'][arch], gate['passed'][case], record, rates)
        expected = {field: row[field] for field in META}
        if role == 'test':
            expected.update(frozen['support'][case])
        expected.update(predicted_delta_pct=record['delta_pct'] if record else None, measured_delta_pct=None,
                        predicted_components_cycles=record.get('component_cycles') if record else None,
                        refusal=refused.get(case))
        require(encode(linked) == encode(expected), 'graph row')
    return dict(sha256=sha(encode(frozen)), prices=len(forecasts), refused=len(refused))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--test')
    args = parser.parse_args()
    summary = dict(probe=review('probe', PROBE))
    if args.test:
        summary['test'] = review('test', args.test)
    print(encode(summary).decode(), end='')
