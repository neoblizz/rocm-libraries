#!/usr/bin/env python3
"""Usage: masked python3 -B -m eval12.release SG|ST [--issue]. Use ptq freeze before committing a release."""

import argparse
from collections import Counter

from eval10.timed import REGISTRY, blob
from eval12 import forecast, plan, pool
from eval12.history import path
from graph_origami.evidence import ROOT, parse, require, sha, verified
from perfwave9.panel import compact, save


def edit_file(group):
    return ROOT / 'graph/edits' / f'codex-eval12-{group.lower()}.json'


def inputs(group):
    return [file for file in pool.files(group) if file.parent == pool.OUT] + [
        path(group, 'gate.json'), path(group, 'prices.json')]


def graph(record, measured=None):
    group = record['panel']
    stem = f'graph/eval12/{group.lower()}-'
    costs = stem + 'prices.json'
    evidence = [*record['inputs'], stem + 'release.json', 'notes/codex-eval12.md']
    if measured:
        evidence.extend(stem + name for name in ('commitment.json', 'reveal.json', 'trace.json', 'score.json'))
    return dict(schema='eval12/edit/1', architecture='gfx942', panel=stem + 'plan.json', structural_changes=[],
                regime=dict(cus=304, power_cap_w=750, batch=1, uso=1, scope=record['contract']['scope']),
                ops=['Set GlobalSplitU=2 if automatic S=1 else 1; preserve incumbent, storage, problem and USO',
                     'Propagate existing grid, workspace, reduction and helper closure on each endpoint'],
                nodes=['GlobalSplitU', 'GlobalAccumulation', 'GRID_FILL', 'L2_MISS_BYTES', 'WORKSPACE',
                       'POSTGSU', 'REDUCTION_TRAFFIC', 'TIME'],
                edges=['req:GlobalSplitU->WORKSPACE', 'perf:GlobalSplitU->GRID_FILL', 'perf:GRID_FILL->TIME',
                       'perf:L2_MISS_BYTES->TIME', 'perf:GlobalSplitU->REDUCTION_TRAFFIC',
                       'perf:REDUCTION_TRAFFIC->TIME', 'perf:POSTGSU->TIME'],
                predicted_delta=dict(file=stem + 'release.json', sha256=sha(compact(record)),
                                     key='rows[case][method]', units='100*(Origami(T)/Origami(S)-1)',
                                     cycles=costs + ':rows[case].cycles.{S,T}', methods=record['methods'],
                                     path=record['paths'], builder=record['witnesses']['builder']['revision']),
                measured_delta=measured, evidence=evidence,
                recovery=dict(cost='S/T serialized workspace and helper launches; input packing not timed',
                              decision='Forecast test only. Do not tune, suggest a replacement or dispatch.'))


def project(group, row, item, job):
    forecast.check_price(row, item, job, False)
    full = item['delta_pct']
    result = {name: full[name] for name in ('F0', 'F2+GA3', 'zero')}
    if group == 'SG':
        require((row['natural'] > 1) == (row['stratum'] == 'removals') and row['wire'] == 'x1', 'wrong SG stratum')
        result['P1'] = item['predicted_delta']
        if row['natural'] == 1:
            result['clip'] = max(0., result['P1'])
    elif group == 'ST':
        require((row['ga'], row['natural'], row['parts']) == (2, 1, 2) and item['default'] == 'F0'
                and row['wire'] in ('x3s', 'x4m'), 'wrong ST-F endpoint')
    else:
        raise ValueError('unregistered panel')
    return result


def contract(group):
    data = parse(path(group, 'prices.json').read_bytes())
    witnesses = data['witnesses']
    config = forecast.admitted(group, witnesses)
    require(data['builder'] == forecast.provenance(witnesses['builder']) and not data['s_only'] and
            data['panel'] == group and data['jobs_sha256'] == sha(compact(config)) and
            data['gate_sha256'] == sha(verified(path(group, 'gate.json'), 'HEAD')) and
            data['packets_sha256'] == config['packets_sha256'] and data['plan_sha256'] == config['plan_sha256'] and
            data['rows'].keys() == config['jobs'].keys(), 'different inputs or missing forecasts')
    frame = parse(verified(path(group, 'plan.json'), 'HEAD'))
    require(frame['contract'] == plan.CONTRACTS[group] and len(frame['rows']) == len(data['rows']), 'changed contract')
    rows = {}
    for row in frame['rows']:
        case = row['id']
        rows[case] = project(group, row, data['rows'][case], config['jobs'][case])
    paths = parse(blob(forecast.P1, 'polymorphic-tensile/' + forecast.POLICY))['paths']
    paths.update(zero='Null ratio = 1, not a solution', P1='Fp8 on GA3 scalar fp8, F0 on GA2',
                 clip='Additions only: max(0, P1); clipped zero is a non-gain, not a strict sign hit')
    methods = sorted({name for result in rows.values() for name in result})
    return dict(schema='eval12/release/1', panel=group, decision='released', witnesses=witnesses,
                inputs={str(file.relative_to(ROOT)): sha(file.read_bytes()) for file in inputs(group)},
                plan_sha256=config['plan_sha256'], packets_sha256=config['packets_sha256'],
                prices_sha256=sha(compact(data)), jobs_sha256=sha(compact(config)), replicate=frame['replicate'],
                primary=frame['primary'], contract=frame['contract'], paths=paths, methods=methods, rows=rows)


def check(group, pin):
    file = path(group, 'release.json')
    raw = verified(file, pin)
    require(parse(blob(pin, REGISTRY))[str(file.relative_to(ROOT.parent))]['sha256'] == sha(raw), 'ptq freeze')
    for item in inputs(group):
        verified(item, pin)
    record = contract(group)
    require(compact(record) == raw and compact(graph(record)) == blob(pin, edit_file(group).relative_to(ROOT.parent)),
            'frozen forecast or graph drift')
    return record


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('group', choices=['SG', 'ST'])
    parser.add_argument('--issue', action='store_true')
    args = parser.parse_args()
    group = args.group
    if args.issue:
        require(not path(group, 'commitment.json').exists(), 'already measured')
        record = contract(group)
        save(path(group, 'release.json'), compact(record), True)
        save(edit_file(group), compact(graph(record)), True)
    else:
        record = check(group, 'HEAD')
    print(group, sha(compact(record)), len(record['rows']), Counter(
        method for result in record['rows'].values() for method, value in result.items() if value < 0))


if __name__ == '__main__':
    main()
