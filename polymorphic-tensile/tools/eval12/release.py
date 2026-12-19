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
    return ROOT / 'graph/edits' / f'{pool.owner(group)}-{group.lower()}.json'


def inputs(group):
    extra = [path(group, name) for name in ('s-only.json', 'draw.json')] if group == 'LK' else []
    return [file for file in pool.files(group) if file.parent == path(group, 'plan.json').parent] + [
        path(group, 'gate.json'), path(group, 'prices.json'), *extra]


def graph(record, measured=None):
    group = record['panel']
    stem = str(path(group, '').relative_to(ROOT))
    costs = stem + 'prices.json'
    evidence = [*record['inputs'], stem + 'release.json', f'notes/{pool.owner(group)}.md']
    if measured:
        evidence.extend(stem + name for name in ('commitment.json', 'reveal.json', 'trace.json', 'score.json'))
    result = dict(schema='eval12/edit/1', architecture='gfx942', panel=stem + 'plan.json', structural_changes=[],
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
    if group == 'P19':
        result['nodes'].append('EPILOGUE')
        result['edges'].append('perf:EPILOGUE->TIME')
        result['ops'].append('Charge B9 gradient B dot2, LDS, bias partials and Half output on the serialized arms.')
        result['predicted_delta']['extension'] = record['B9']
    elif group == 'P17':
        result['nodes'].append('EPILOGUE')
        result['edges'].append('perf:EPILOGUE->TIME')
        result['ops'].append('Charge the B8 Half E + ReLU writer at main S and PostGSU T, once per endpoint.')
        result['predicted_delta']['extension'] = record['B8']
    elif group == 'SG2':
        from sweep12p.sign import policy
        edge = policy()
        result.update(ops=edge['edit_ops'], nodes=edge['nodes'], edges=edge['edges'])
        result['regime'].update(edge['regime'])
    elif group == 'K2':
        result.update(ops=[record['contract']['operation']],
                      nodes=['WorkspaceBudget', 'StreamK', 'GRID_FILL', 'REDUCTION_TRAFFIC', 'POSTGSU', 'TIME'],
                      edges=['req:WorkspaceBudget->StreamK', 'perf:StreamK->GRID_FILL', 'perf:GRID_FILL->TIME',
                             'perf:StreamK->REDUCTION_TRAFFIC', 'perf:REDUCTION_TRAFFIC->TIME', 'perf:POSTGSU->TIME'])
        result['recovery']['cost'] = 'S uses Double partial planes and one conversion helper; T has no workspace or helper.'
    elif group == 'FB':
        result['nodes'].append('OUTPUT_EA_REQUESTS')
        result['edges'].extend(['perf:REDUCTION_TRAFFIC->OUTPUT_EA_REQUESTS', 'perf:POSTGSU->OUTPUT_EA_REQUESTS',
                                'perf:OUTPUT_EA_REQUESTS->TIME'])
        result['ops'].append('Apply the frozen joint service shortfall on T only, net of the existing output bill.')
        result['regime']['limitation'] = '2^22 transfer missed by -29.04%; only the independent 2^24 service is priced.'
    return result


def project(group, row, item, job):
    forecast.check_price(row, item, job, False, expected_method='F0+B' if group == 'P19' else None)
    full = item['delta_pct']
    result = {name: full[name] for name in ('F0', 'F2+GA3', 'zero')}
    if pool.sweep(group):
        require(row['wire'] in ('x1', 'x2v', 'x2i', 'x3f', 'x4e', 'x4p') or
                (group == 'P17' and row['wire'] == 'b4e' and item['default'] == 'F0+E') or
                (group == 'P19' and row['wire'] == 'b9g' and item['default'] == 'F0+B') or
                (group in ('P16', 'P20') and row['wire'] == 'b1' and item['default'] == 'F0') or
                (group == 'P15' and row['wire'] == 'x3s' and row['release'].startswith('X3Eq')
                 and item['default'] == 'F0'), 'unregistered sweep binding')
        prices = dict(P1=item['predicted_delta'], F0=full['F0'], zero=full['zero'])
        if int(group[1:]) >= 3 and row['wire'] == 'x1' and (row['ga'], row['natural'], row['parts']) == (3, 1, 2):
            require(item['long_ga3'] is (item['cycles']['S']['F0'] >= 262144), 'D19 cut drift')
            prices.update({name: full[name] for name in ('F2+GA3', 'Fp8')})
        return prices
    if group == 'SG':
        require((row['natural'] > 1) == (row['stratum'] == 'removals') and row['wire'] == 'x1', 'wrong SG stratum')
        result['P1'] = item['predicted_delta']
        if row['natural'] == 1:
            result['clip'] = max(0., result['P1'])
    elif group == 'ST':
        require((row['ga'], row['natural'], row['parts']) == (2, 1, 2) and item['default'] == 'F0'
                and row['wire'] in ('x3s', 'x4m'), 'wrong ST-F endpoint')
    elif group == 'LK':
        require((row['ga'], row['natural'], row['parts']) == (3, 1, 2) and item['default'] == 'Fp8' and
                item['long_ga3'] is (row['stratum'] == 'long'), 'wrong LK endpoint')
        result['Fp8'] = full['Fp8']
    else:
        raise ValueError('unregistered panel')
    return result


def contract(group):
    data = parse(path(group, 'prices.json').read_bytes())
    witnesses = data['witnesses']
    config = forecast.admitted(group, witnesses)
    if group == 'SG2':
        from sweep12p import sign
        builder = sign.policy()
        contract_terms = sign.terms()
        require(data['builder_output_sha256'] == sha(compact({key: value for key, value in data.items()
                if key not in ('panel', 's_only', 'builder', 'witnesses', 'jobs_sha256', 'builder_output_sha256',
                               'reference', 'reference_call', 'gate_sha256')})), 'G2 output drift')
    elif pool.sweep(group):
        from sweep12p.register import contract as sweep_contract

        builder = forecast.provenance(witnesses['builder'])
        contract_terms = sweep_contract(group)
    elif group == 'K2':
        from eval12 import ga4, stream

        builder = ga4.provenance(witnesses['builder'])
        contract_terms = stream.CONTRACT
    elif group == 'FB':
        from eval12 import fabric

        builder = fabric.provenance(witnesses['builder'])
        contract_terms = plan.CONTRACTS[group]
    else:
        builder = forecast.provenance(witnesses['builder'])
        contract_terms = plan.CONTRACTS[group]
    frame = parse(verified(path(group, 'plan.json'), 'HEAD'))
    if group == 'LK':
        from eval12 import long

        screen = parse(verified(path(group, 's-only.json'), 'HEAD'))
        frame, _ = long.inputs(screen)
        require(data['s_only_sha256'] == sha(compact(screen)) and data['draw_sha256'] ==
                sha(verified(path(group, 'draw.json'), witnesses['draw']['revision'])) and
                all(data['rows'][case]['cycles']['S']['F0'] == screen['rows'][case]['s_f0_cycles'] for case in data['rows']),
                'LK S screen changed')
    require(data['builder'] == builder and not data['s_only'] and
            data['panel'] == group and data['jobs_sha256'] == sha(compact(config)) and
            data['gate_sha256'] == sha(verified(path(group, 'gate.json'), 'HEAD')) and
            data['packets_sha256'] == config['packets_sha256'] and data['plan_sha256'] == config['plan_sha256'] and
            data['rows'].keys() == {row['id'] for row in frame['rows']} <= config['jobs'].keys(),
            'different inputs or missing forecasts')
    require(frame['contract'] == contract_terms and len(frame['rows']) == len(data['rows']), 'changed contract')
    rows = {}
    if group == 'SG2':
        require(frame['rows'] == sign.reserve() and frame['forecast'] == witnesses['builder']['revision'], 'SG2 drift')
        for row in frame['rows']:
            case = row['id']
            reference = data['reference'][case]
            require(reference['delta'] == 100 * (reference['cycles']['T'] / reference['cycles']['S'] - 1), 'F0 drift')
            rows[case] = dict(sign.project(row, data['rows'][case], config['jobs'][case]), F0=reference['delta'])
        methods = contract_terms['methods']
        paths = {'P1': 'X1 GA3 Fp8', 'P1+S': builder['predicted_delta']['path'], 'zero': 'Null ratio = 1',
                 'F0': 'Frozen model12 F0, prices.reference[case].cycles.{S,T}'}
    elif group == 'K2':
        geometry = parse(verified(path(group, 'screen.json'), 'HEAD'))['d27']['geometry']
        for row in frame['rows']:
            case = row['id']
            rows[case] = ga4.project(row, data['rows'][case], config['jobs'][case], geometry[case])
        paths = {'F0': builder['evidence']['source']['path'],
                 'main-only': 'T unsplit grid -> staged bytes, MFMA and LDS per iteration -> main service -> TIME',
                 'helper-only': 'S helper packet -> VW, groups, planes -> conversion service -> TIME',
                 'both': 'S helper-only and T main-only; no additional launch charge', 'zero': 'Null ratio = 1'}
        methods = stream.METHODS
    elif group == 'FB':
        require(len(frame['rows']) == 1024 and frame['forecast'] == plan.FABRIC and
                data['calibration_sha256'] == builder['evidence']['calibration_sha256'], 'wrong FB price')
        for row in frame['rows']:
            case = row['id']
            rows[case] = fabric.project(row, data['rows'][case], config['jobs'][case])
        paths = parse(blob(forecast.P1, 'polymorphic-tensile/' + forecast.POLICY))['paths']
        paths[fabric.ARM] = 'GA2 reduction and POSTGSU -> OUTPUT_EA_REQUESTS -> unpaid service at T -> TIME'
        paths['zero'] = 'Null ratio = 1'
        methods = ['F0', fabric.PARENT, fabric.ARM, 'zero']
    else:
        for row in frame['rows']:
            case = row['id']
            rows[case] = project(group, row, data['rows'][case], config['jobs'][case])
        paths = parse(blob(forecast.P1, 'polymorphic-tensile/' + forecast.POLICY))['paths']
        paths.update(zero='Null ratio = 1, not a solution', P1='Fp8 on GA3 scalar fp8, F0 on GA2',
                     clip='Additions only: max(0, P1); clipped zero is a non-gain, not a strict sign hit')
        methods = sorted({name for result in rows.values() for name in result})
    extra = {}
    if pool.sweep(group) and group != 'SG2' and int(group[1:]) >= 3:
        extra['D19_s_f0_cycles'] = {case: data['rows'][case]['cycles']['S']['F0']
                                    for case, prices in rows.items() if 'F2+GA3' in prices}
        if int(group[1:]) >= 7:
            paths['P1'] = 'M2 default on serialized arms: X1/X2v GA3 Fp8; X2i GA3 Fp; X3f GA2 1->2 F2+GA3; other GA2 F0'
        if group == 'P17':
            from sweep12p.auxiliary import supply
            offer, source = supply()
            require(frame['rows'] == offer['rows'] and frame['history']['B8'] == source, 'changed B8 offer')
            extra['B8'] = source
            paths['P1'] = 'F0+E: GSU -> main/PostGSU writer -> Half E + ReLU -> TIME, both endpoints'
        if group == 'P19':
            from sweep12p.gradient import supply
            offer, source = supply()
            require(frame['rows'] == offer['rows'] and frame['history']['B9'] == source, 'changed B9 offer')
            extra['B9'] = source
            paths['P1'] = 'F0+B: GlobalSplitU -> longest K -> dot2 + LDS -> bias writer + PostGSU -> EPILOGUE -> TIME'
        if group == 'P20':
            from sweep12p.b1 import intake
            offered, source = intake(frame['history'])
            require(frame['rows'] == offered and frame['history']['S29'] == source, 'changed B3 transfer')
            extra['S29'] = source
            paths['P1'] = 'F0: GA2 1->2, full FNUZ B3 with physical F bounds, both endpoints'
    return dict(schema='eval12/release/1', panel=group, decision='released', witnesses=witnesses, **extra,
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
    parser.add_argument('group')
    parser.add_argument('--issue', action='store_true')
    args = parser.parse_args()
    group = args.group
    require(pool.sweep(group) or group in ('SG', 'ST', 'K2', 'LK', 'FB'), 'unknown release')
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
