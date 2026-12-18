#!/usr/bin/env python3
"""Usage: tools/tcov11/disk.py tools/cover11/cpu.sh python3 -B -m tcov11.tariff x4ma [--write]."""

import argparse
from unittest.mock import patch

from busyrate9 import held, neighbors, reduction
from cover11 import forecast as typed, price as fnuz, secondary
from ga3_10 import forecast, frontier, replicate
from graph_origami import backend
from graph_origami.evidence import GRAPH, ROOT, parse, require, sha, verified
from perfwave9.panel import compact, save
from tcov11 import census, mixed, price


METHODS = ['F0', 'Fp', 'F2', 'F2+GA3', 'zero']


def half_post(row, kernel, endpoint, graph, control, refill):
    recipe = kernel['recipe']
    require('refusal' not in control and row['ga'] == 2 and recipe['types']['mi'] == 'Half'
            and kernel['compute_inputs'] == ['Half', 'Half'] and recipe['size']['matrixInstruction'] == [16, 16, 16, 1]
            and recipe['size']['workspaceSizePerElemC'] == 4, 'not the supported mixed half MAC')
    forecast.protected(row, recipe, endpoint, control['launch']['grid'])
    clocks, _, table, _ = reduction.profiles()
    cell = row['cell']
    padded_depth = -(-cell['K'] // cell['DU']) * cell['DU']
    pressure = 512 * control['misses'] / (2 * row['tiles'] * cell['MT0'] * cell['MT1'] * padded_depth)
    require(cell['dtype'] == 'fp8' or pressure == reduction.pressure(row, control['misses']), 'different pressure units')
    arms = []
    for rates in (clocks, neighbors.rates(table, pressure)):
        costs, frequency = held.price(row, recipe, endpoint, graph, control['base'], control, rates)
        arms.append(dict(original=costs[2], total=costs[2], clock=frequency))
    bill = dict(pressure=pressure, f1=arms[0], f2=arms[1])
    ladder = forecast.factorial([*control['base'], arms[0]['total'], arms[0]['total'], arms[1]['total']], bill)
    main = endpoint['launches'][0]
    term = frontier.price(ladder['F2'], row['tiles'], recipe['size']['CUOccupancy'], main['groups'], endpoint['gsu'], refill)
    values = [ladder['F0'], ladder['Fp'], ladder['F2'], term['total']]
    require(ladder['Fp'] == ladder['F2'] and all(backend.valid_cost(value) for value in values), 'mixed price drift')
    bill.update(refill=term, input_sha256=control['spec'], diagnostic=control['diagnostic'], types=recipe['types'],
                misses=control['misses'], stock_ext=control['base'], packets=[call['sha'] for call in endpoint['launches']])
    return values, bill


def prices(frame, packets, model, profile):
    name = mixed.extension(frame)
    if name == 'x4e':
        rates, _ = price.calibration()
        original = dict(frame, cohort='L4')
        rows, details = fnuz.price(original, packets, model, profile, rates)
        methods = typed.project_f2(rows, details, fnuz.methods('L4', rates))
        require(methods == price.METHODS, 'wrong L4 arms')
        return rows, details
    require(name in ('x4m', 'x4v'), 'unsupported tariff')
    inputs = [(row, frame['kernels'][row['uid']]['recipe'], packets[row['id']]) for row in frame['rows']]
    controls = forecast.references(model, inputs)
    graph = parse((ROOT / GRAPH).read_bytes())
    helpers = reduction.profiles()[3]
    rows, details = {}, []
    for row, recipe, arms in inputs:
        case = row['id']
        require(set(arms) == set(controls[case]) == {'S', 'T'}, 'unbound endpoints')
        kernel = frame['kernels'][row['uid']]
        mixed.identity(row, kernel)
        fallback = fnuz.fallback(row, arms, helpers)
        require(fallback == 'different_helper', 'unverified native service')
        cycles, bills = {}, {}
        for arm, endpoint in arms.items():
            if name == 'x4v':
                require(row['scale_ab'] == 'Vector' and not row['scale_cd'] and row['out'] == 'bf16'
                        and secondary.METHODS == METHODS, 'wrong outer-scale proof')
                with patch.object(secondary, 'check_cell', fnuz.check_cell):
                    cycles[arm], bills[arm] = secondary.endpoint(row, kernel, endpoint, graph, controls[case][arm],
                                                                 profile['refill_us'])
            else:
                cycles[arm], bills[arm] = half_post(row, kernel, endpoint, graph, controls[case][arm], profile['refill_us'])
        vector = fnuz.deltas(cycles)
        require(len(vector) == len(METHODS) and vector[1] == vector[2] and vector[-1] == 0., 'arm order')
        details.append(compact(dict(case=case, arms=bills)))
        rows[case] = dict(uid=recipe['uid'], body=row['body'], symbol=row['symbol'], problem=row['problem'],
                          ga=row['ga'], natural=row['natural'], parts=row['parts'], cycles=cycles,
                          delta_pct={fnuz.EDIT: dict(edit=vector)}, comparisons={fnuz.EDIT: dict(edit='ST')},
                          packets_sha256=sha(compact(arms)), native_fallback=fallback)
    require(len(rows) == len(inputs) == len(packets), 'incomplete roster')
    return rows, b''.join(details)


def paths(previous, name):
    if name == 'x4e':
        return typed.graph_paths(previous, price.METHODS, 'L4')
    if name == 'x4v':
        return typed.graph_paths(previous, METHODS, 'L5')
    result = typed.graph_paths(previous, METHODS, 'L7')
    result['Fp'] = 'Unequal A/B storage -> L2 miss bytes / padded Half MAC FLOPs -> phase-9 clock -> TIME'
    result['F2'] = 'Unprofiled host helper -> keep native GA2 PostGSU -> F2 = Fp before refill'
    return result


def rehearsal(tag):
    raw = {suffix: (census.OUT / (tag + '-' + suffix)).read_bytes() for suffix in (
        'plan.json', 'packets.tsv', 'selector.json', 'jobs.json')}
    frame = parse(raw['plan.json'])
    require(frame['schema'] == 'cover11/proof/1' and frame['cohort'] == tag, 'not a proof')
    name = mixed.extension(frame)
    packets = mixed.bind(frame, raw['packets.tsv'].decode())
    require(mixed.cpu_pack(frame) == raw['packets.tsv'] and parse(raw['selector.json']) ==
            mixed.reciprocal(frame, raw['packets.tsv']), 'unbound reciprocal selector')
    previous, model, profile = typed.check()
    rows, details = prices(frame, packets, model, profile)
    graph = parse(verified(replicate.EDIT, typed.PRIOR))
    return dict(schema='polymorphic-tensile/graph-v2-edit-record/1', id='codex-tcov11-' + tag,
                status='Public correctness witnesses, not a held-out score or a timing.', edit=fnuz.EDIT,
                regime='gfx942 USO1; ' + ('mixed Half/F8 and F8/Half, Half MAC' if name == 'x4m' else 'FNUZ Equality'),
                ops=[dict(op='bind serialized storage, MAC pair, epilogue and exact incumbent'),
                     dict(op='edit resolved split only; retain native unprofiled helper service')], structural_changes=[],
                nodes=graph['nodes'], edges=graph['edges'], methods=price.METHODS if name == 'x4e' else METHODS,
                paths=paths(previous, name), predicted_delta=rows, measured_delta=None,
                evidence=dict(inputs={key: sha(value) for key, value in raw.items()}, components=sha(details),
                              graph=previous['graph_sha256'], constants=previous['constants_sha256'], parent=typed.PRIOR))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('tag', choices=['x4ma', 'x4ea', 'x4va'])
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    result = rehearsal(args.tag)
    save(ROOT / 'graph/edits' / (result['id'] + '.json'), compact(result), args.write)
    print(sha(compact(result)), result['methods'], len(result['predicted_delta']))
