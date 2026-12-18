#!/usr/bin/env python3
"""Usage: tools/cover11/cpu.sh python3 -m cover11.price x1a [x1b ...]  # exposed CPU rehearsal only."""

import argparse
from collections import Counter
from math import isclose

from busyrate9 import held, neighbors, predict, reduction
from cover11 import census, inventory, wire
from ga3_10 import forecast, frontier
from graph_origami import backend
from graph_origami.evidence import GRAPH, ROOT, parse, require, sha
from perfwave9 import forecast as native
from perfwave9.panel import compact


METHODS = ['F0', 'Fp', 'F2', 'F2+GA3', 'Fp-reuse', 'zero']
L4 = ['F0', 'Fp', 'Fp-reuse', 'Fp8', 'F2+GA3', 'zero']
EDIT = 'gsu_strict'
OUTPUT_BYTES = {'fp8': 1, 'bf8': 1, 'f16': 2, 'bf16': 2, 'f32': 4}


def fallback(row, arms, helpers):
    split, = [item for item in arms.values() if item['gsu'] > 1]
    if row['ga'] == 3:
        require(len(split['launches']) == 1, 'unplanned GA3 helper')
        return None
    require(row['ga'] == 2 and split['gsu'] == 2 and len(split['launches']) == 2, 'wrong GA2 split')
    helper = split['launches'][1]
    known = {profile['symbol'] for output in helpers.values() for profile in output.values()}
    require(helper['symbol'] not in known, 'typed helper matches a profiled helper; review fallback')
    return 'different_helper' if row['out'] in helpers else 'unprofiled_output'


def check_cell(row, recipe, item, cell):
    require(cell['arch'] == 'gfx942' and cell['GA'] == row['ga'] and cell['GSU'] == item['gsu']
            and cell['batch'] == 1 and cell['bpe_d'] == OUTPUT_BYTES[row['out']] and cell['ws_bpe'] == 4
            and recipe['size']['matrixInstruction'] == [16, 16, 32, 1]
            and all(cell[key] in inventory.SOURCE and cell[key] == row['cell'][key] for key in ('dtype', 'dtypeB')),
            'incorrect FNUZ closure or output width')


def costs(row, item, ladder, bill, occupancy, refill):
    require(bill['pressure'] is None and ladder['Fp'] == ladder['F0'], 'pressure is not a FNUZ mechanism')
    require(row['ga'] == 3 or ladder['F2'] == ladder['F0'], 'unexpected GA2 helper price')
    main = item['launches'][0]
    term = frontier.price(ladder['F2'], row['tiles'], occupancy, main['groups'], item['gsu'], refill)
    values = [ladder['F0'], ladder['Fp'], ladder['F2'], term['total']]
    require(all(backend.valid_cost(value) for value in values), 'invalid forecast')
    return values, term


def pressure(row, misses):
    cell = row['cell']
    require(cell['batch'] == 1 and cell['dtype'] in inventory.SOURCE and cell['dtypeB'] in inventory.SOURCE,
            'pressure transfer only on single FNUZ GEMM')
    depth = -(-cell['K'] // cell['DU']) * cell['DU']
    padded = 2 * row['tiles'] * cell['MT0'] * cell['MT1'] * depth
    return 512 * misses / padded


def clock(row, recipe, item, graph, control, profiles):
    load = pressure(row, control['misses'])
    curve = neighbors.rates(profiles, load)
    values, frequency = held.price(row, recipe, item, graph, control['base'], control, curve)
    return values[2], dict(pressure=load, ghz=frequency)


def methods(group, profiles=None):
    if group != 'L4':
        require(profiles is None, 'FP8 profile forbidden on earlier panels')
        return METHODS
    return L4 if profiles is not None else [key for key in L4 if key != 'Fp8']


def deltas(cycles):
    original = native.delta(cycles['S'], cycles['T'])
    transmitted = [100 * (after / before - 1) for before, after in zip(cycles['S'], cycles['T'], strict=True)] + [0.]
    require(all(isclose(left, right, rel_tol=1e-13, abs_tol=1e-12)
                for left, right in zip(original, transmitted, strict=True)), 'ratio disagreement')
    return transmitted


def endpoint(row, kernel, item, graph, control, refill, names, fp8):
    recipe = kernel['recipe']
    require('refusal' not in control, 'stock refusal: ' + row['id'])
    forecast.protected(row, recipe, item, control['launch']['grid'])
    cell, _ = native.graph_input(row, recipe, item, graph, predict.NATIVE)
    check_cell(row, recipe, item, cell)
    if row['ga'] == 3:
        require(kernel['mbsk'] == 0, 'not the frozen inline service')
        values, bill = reduction.price(row, cell, recipe, item, control, control['base'], kernel['mbsk'])
    else:
        values, bill = forecast.native_post(row, recipe, item, graph, control)
    ladder = forecast.factorial(values, bill, inline=row['ga'] == 3 and item['gsu'] > 1)
    cycles, term = costs(row, item, ladder, bill, recipe['size']['CUOccupancy'], refill)
    reuse, bill['reuse'] = clock(row, recipe, item, graph, control, reduction.profiles()[2])
    by_method = dict(zip(METHODS[:4], cycles, strict=True), **{'Fp-reuse': reuse})
    if 'Fp8' in names:
        by_method['Fp8'], bill['fp8'] = clock(row, recipe, item, graph, control, fp8)
        require(bill['fp8']['pressure'] == bill['reuse']['pressure'], 'different FP8 pressure input')
    bill.update(refill=term, input_sha256=control['spec'], diagnostic=control['diagnostic'], misses=control['misses'],
                stock_ext=control['base'], packets=[launch['sha'] for launch in item['launches']])
    return [by_method[key] for key in names[:-1]], bill


def price(frame, packets, parent, profile, fp8=None):
    names = methods(frame['cohort'], fp8)
    inputs = [(row, frame['kernels'][row['uid']]['recipe'], packets[row['id']]) for row in frame['rows']]
    controls = forecast.references(parent, inputs)
    graph = parse((ROOT / GRAPH).read_bytes())
    helpers = reduction.profiles()[3]
    predictions, details = {}, []
    for row, _, arms in inputs:
        case = row['id']
        require(set(arms) == set(controls[case]) == {'S', 'T'}, 'wrong arm set')
        kernel = frame['kernels'][row['uid']]
        reason = fallback(row, arms, helpers)
        cycles, bills = {}, {}
        for arm, item in arms.items():
            cycles[arm], bills[arm] = endpoint(row, kernel, item, graph, controls[case][arm], profile['refill_us'],
                                               names, fp8)
        vector = deltas(cycles)
        require(len(vector) == len(names) and vector[0] == vector[1] and vector[-1] == 0., 'wrong price vector')
        details.append(compact(dict(case=case, arms=bills)))
        predictions[case] = dict(uid=row['uid'], body=row['body'], symbol=row['symbol'], problem=row['problem'],
                                 ga=row['ga'], natural=row['natural'], parts=row['parts'], cycles=cycles,
                                 delta_pct={EDIT: dict(edit=vector)}, comparisons={EDIT: dict(edit='ST')},
                                 packets_sha256=sha(compact(arms)), native_fallback=reason)
    require(len(predictions) == len(inputs) == len(packets), 'incomplete prediction set')
    return predictions, b''.join(details)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('tags', nargs='+')
    args = parser.parse_args()
    parent, profile = forecast.model()
    for tag in args.tags:
        frame = parse((census.OUT / (tag + '-plan.json')).read_bytes())
        require(frame['schema'] == 'cover11/proof/1', 'not a public proof')
        packets = wire.bind(frame, (census.OUT / (tag + '-packets.tsv')).read_text())
        rows, details = price(frame, packets, parent, profile)
        print(tag, len(rows), sha(compact(rows)), sha(details), Counter(row['native_fallback'] for row in rows.values()))


if __name__ == '__main__':
    main()
