"""Usage: tools/model12/cpu.sh pricing PLAN KERNELS PACKETS --power-cap-w 750 --cus 304 [--screen-s]"""

import argparse
from functools import lru_cache
from math import isfinite
from pathlib import Path
import sys

from busyrate9 import held, predict, reduction
from cover11 import price as fnuz, wire
from eval10 import panel
from ga3_10 import forecast, frontier
from graph_origami import backend
from graph_origami.evidence import GRAPH, ROOT, parse, require, sha, unique, verified
from perfwave9 import protocol
from perfwave9.forecast import graph_input
from perfwave9.panel import compact
from tcov11 import mixed, tariff, wire as explicit
from xcov11 import price as storage, wire as packed


BASE = '972265e34ed276bd0812d52f929017e0c40d5cab'
CONFIG = ROOT / 'graph/pricing/mi300x.json'
POLICY = parse(CONFIG.read_bytes())
FP8 = {'fp8', 'bf8'}
WIRES = {'x1': wire, 'x2g': wire, 'x2v': wire, 'x2i': wire, 'x3f': packed, 'x3s': packed,
         'x4t': explicit, 'x4p': mixed, 'x4m': mixed}


def default(row, kernel, *, abi, power_cap_w, cus):
    """Route a bound, protected ST pair by its incumbent contract, never a panel ID or label."""
    recipe, cell = kernel['recipe'], row['cell']
    size, types = recipe['size'], recipe['types']
    require(row['uid'] == recipe['uid'] and row['index'] == recipe['index'] and row['body'] == kernel['abi']['body']
            and row['symbol'] == recipe['symbol_sha256'] and row['release'] == kernel['release']
            and row['arch'] == recipe['arch'] == cell['arch'] and row['ga'] == size['globalAccumulation'],
            'different incumbent')
    scope = dict(arch=cell['arch'], cus=cus, power_cap_w=power_cap_w, batch=cell['batch'], uso=1)
    if scope != POLICY['scope'] or kernel['static'] is not True:
        return None
    if row['ga'] == 3 and (row['natural'], row['parts']) in ((1, 2), (2, 1), (4, 1), (8, 1)):
        depth = POLICY['ga3']['matrix_depth'].get(types['mi'])
        if not depth or size['matrixInstruction'] != [16, 16, depth, 1]:
            return None
        fp8 = {cell['dtype'], cell['dtypeB']} <= FP8
        if not fp8 and cell['dtype'] != cell['dtypeB']:
            return None
        return POLICY['ga3']['fp8' if fp8 else 'other']
    if row['ga'] != 2:
        return None
    rule = POLICY['ga2_additions'].get(abi)
    if not rule or (row['natural'], row['parts']) != (1, 2):
        return POLICY['ga2_other']
    if (row['release'] != rule['release'] or row.get('gradient') != rule['gradient']
            or kernel.get('gradient') != rule['gradient'] or size['matrixInstruction'] != [16, 16, rule['depth'], 1]
            or any(types[key] != rule['type'] for key in ('a', 'b', 'c', 'd', 'mi'))
            or recipe['swizzleA'] or recipe['swizzleB'] or row.get('swizzle') or row['scale_ab'] or row['scale_cd']
            or cell['layoutA'] != 'natural' or not cell['dtype'] == cell['dtypeB'] == row['out']):
        return POLICY['ga2_other']
    return rule['method']


def long_ga3(row, s_f0_cycles):
    """Preregistered LK partition. No T estimate, measured duration, outcome or clock is an input."""
    require(isfinite(s_f0_cycles) and s_f0_cycles > 0, 'invalid F0 S bill')
    if (row['ga'], row['natural'], row['parts']) != (3, 1, 2):
        return None
    return s_f0_cycles >= POLICY['long_ga3_test']['minimum_cycles_inclusive']


def bind(frame, text):
    extension = frame.get('extension')
    if extension is None and not frame.get('abi'):
        return protocol.bind(frame, text, resolve=panel.strict)
    reader = WIRES[extension or 'x1']
    require(reader.abi(frame) == frame['abi'] and reader.extension(frame) == (extension or 'x1'), 'wrong launch ABI')
    return reader.bind(frame, text)


@lru_cache(maxsize=1)
def inputs():
    parent, refill = forecast.model()
    graph = parse(verified(GRAPH, BASE))
    probe = verified('graph/cover11/fp8-array-rates.json', BASE)
    calibration = parse(verified('graph/eval11/l4-plan.json', BASE))['calibration']
    require(sha(probe) == calibration['sha256'], 'different FP8 pressure profile')
    return parent, refill['refill_us'], graph, parse(probe)['profiles']


def endpoint(row, kernel, item, control, reason):
    """One Origami bill, including the fixed phase-11 comparator ladder."""
    _, refill, graph, rates = inputs()
    recipe = kernel['recipe']
    require('refusal' not in control, 'unpriced stock endpoint')
    forecast.protected(row, recipe, item, control['launch']['grid'])
    cell, _ = graph_input(row, recipe, item, graph, predict.NATIVE)
    require(cell['GA'] == row['ga'] and cell['GSU'] == item['gsu'] and cell['uso'] == 1
            and cell['ws_bpe'] == 4 and control['launch']['warm'], 'unprotected ST endpoint')
    if row.get('extension') == 'x4m':
        values, bill = tariff.half_post(row, kernel, item, graph, control, refill)
        return dict(zip(('F0', 'Fp', 'F2', 'F2+GA3'), values, strict=True)), bill
    if reason:
        require(row['ga'] == 2, 'unexpected inline fallback')
        values, bill = forecast.native_post(row, recipe, item, graph, control)
    else:
        mbsk = 0 if row['ga'] == 3 else -1
        values, bill = reduction.price(row, cell, recipe, item, control, control['base'], mbsk)
    costs = forecast.factorial(values, bill, inline=row['ga'] == 3 and item['gsu'] > 1)
    bill['refill'] = frontier.price(costs['F2'], row['tiles'], recipe['size']['CUOccupancy'],
                                    item['launches'][0]['groups'], item['gsu'], refill)
    costs['F2+GA3'] = bill['refill']['total']
    if {cell['dtype'], cell['dtypeB']} <= FP8:
        costs['Fp8'], bill['fp8'] = fnuz.clock(row, recipe, item, graph, control, rates)
        costs['Fp-reuse'], _ = fnuz.clock(row, recipe, item, graph, control, reduction.profiles()[2])
    require(all(backend.valid_cost(cost) for cost in costs.values()), 'invalid Origami bill')
    return costs, bill


def calculate(frame, packets, *, power_cap_w, cus):
    """Yield one checked forecast at a time; callers may inspect components but never choose a kernel."""
    require((power_cap_w, cus) == (750, 304), 'unsupported device profile')
    parent, _, _, _ = inputs()
    cases = unique((row['id'], row) for row in frame['rows'])
    require(cases.keys() == packets.keys() and cases, 'incomplete packet set')
    joined = [(row, frame['kernels'][row['uid']]['recipe'], packets[row['id']]) for row in cases.values()]
    controls = forecast.references(parent, joined)
    require(controls.keys() == cases.keys(), 'different comparator roster')
    for case, row in cases.items():
        kernel, arms = frame['kernels'][row['uid']], packets[case]
        require(row['arch'] == 'gfx942' and row['cell']['batch'] == 1 and kernel['static'] is True
                and row['ga'] in (2, 3) and set(arms) == {'S', 'T'}
                and (arms['S']['gsu'], arms['T']['gsu']) == (row['natural'], row['parts'])
                and (row['natural'], row['parts']) in ((1, 2), (2, 1), (4, 1), (8, 1)), 'outside static ST')
        method = default(row, kernel, abi=frame.get('abi'), power_cap_w=power_cap_w, cus=cus)
        reason = storage.fallback(row, arms, reduction.profiles()[3])
        costs, bills = {}, {}
        for arm in 'ST':
            costs[arm], bills[arm] = endpoint(row, kernel, arms[arm], controls[case][arm], reason)
        require(costs['S'].keys() == costs['T'].keys(), 'different comparator sets')
        deltas = {key: 100 * (costs['T'][key] / value - 1) for key, value in costs['S'].items()}
        deltas['zero'] = 0.
        result = dict(uid=row['uid'], body=row['body'], problem=row['problem'], ga=row['ga'],
                      natural=row['natural'], parts=row['parts'], packets_sha256=sha(compact(arms)),
                      cycles=costs, delta_pct=deltas, default=method, predicted_delta=deltas.get(method),
                      path=POLICY['paths'].get(method), native_fallback=reason,
                      long_ga3=long_ga3(row, costs['S']['F0']), s_f0_us=costs['S']['F0'] / frontier.CYCLES_PER_US)
        yield case, result, bills, controls[case]


def prices(frame, text, *, power_cap_w, cus):
    bound = bind(frame, text)
    return unique((case, result) for case, result, _, _ in calculate(frame, bound, power_cap_w=power_cap_w, cus=cus))


def screen(frame, text, *, power_cap_w, cus):
    """After the D27 parent gate only: bind both packets, pass only S to Origami."""
    bound = bind(frame, text)
    parent, _, graph, _ = inputs()
    joined = []
    for row in frame['rows']:
        kernel = frame['kernels'][row['uid']]
        method = default(row, kernel, abi=frame.get('abi'), power_cap_w=power_cap_w, cus=cus)
        require(method in ('Fp', 'Fp8') and (row['ga'], row['natural'], row['parts']) == (3, 1, 2),
                'LK requires protected GA3 additions')
        joined.append((row, kernel['recipe'], {'S': bound[row['id']]['S']}))
    controls = forecast.references(parent, joined)
    require(controls.keys() == bound.keys() and len(controls) == len(joined), 'different LK roster')
    rows = {}
    for row, recipe, arms in joined:
        case, item = row['id'], arms['S']
        control = controls[case]['S']
        require('refusal' not in control and item['gsu'] == 1, 'unpriced or split LK incumbent')
        forecast.protected(row, recipe, item, control['launch']['grid'])
        costs, _ = held.price(row, recipe, item, graph, control['base'], control, reduction.profiles()[0])
        rows[case] = dict(uid=row['uid'], body=row['body'], problem=row['problem'],
                          packets_sha256=sha(compact(bound[case])), s_f0_cycles=costs[2],
                          s_f0_us=costs[2] / frontier.CYCLES_PER_US, long_ga3=long_ga3(row, costs[2]))
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for field in ('plan', 'kernels', 'packets'):
        parser.add_argument(field, type=Path)
    parser.add_argument('--power-cap-w', required=True, type=int)
    parser.add_argument('--cus', required=True, type=int)
    parser.add_argument('--screen-s', action='store_true', help='LK only: gated parent rows, S F0 only, no T bill')
    args = parser.parse_args()
    raw, text = args.plan.read_bytes(), args.packets.read_bytes()
    frame = parse(raw)
    panel.attach_kernels(frame, args.kernels.read_bytes())
    evaluate = screen if args.screen_s else prices
    rows = evaluate(frame, text.decode('ascii'), power_cap_w=args.power_cap_w, cus=args.cus)
    schema = 'model12/screen-s/1' if args.screen_s else 'model12/prices/1'
    sys.stdout.buffer.write(compact(dict(schema=schema, plan_sha256=sha(raw), packets_sha256=sha(text),
                                         policy_sha256=sha(CONFIG.read_bytes()), deployment=False, rows=rows)))


if __name__ == '__main__':
    main()
