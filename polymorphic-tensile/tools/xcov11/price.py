#!/usr/bin/env python3
"""Usage: tools/cover11/cpu.sh python3 -B -m xcov11.price x3fa [x3sa ...] (exposed proof replay)."""

import argparse
from collections import Counter

from busyrate9 import predict, reduction
from cover11 import price as typed, secondary
from ga3_10 import forecast, frontier, roster
from graph_origami import backend
from graph_origami.evidence import GRAPH, ROOT, parse, require, sha
from perfwave9 import forecast as native
from perfwave9.panel import compact
from xcov11 import census, inventory, wire


METHODS = secondary.METHODS
EDIT = typed.EDIT


def fallback(row, arms, helpers):
    split, = [item for item in arms.values() if item['gsu'] > 1]
    if row['ga'] == 3:
        return roster.fallback(row, split, helpers)
    if (row['out'] in helpers and split['launches'][1]['symbol'] == helpers[row['out']]['2']['symbol']):
        return roster.fallback(row, split, helpers)
    return typed.fallback(row, arms, helpers)


def check_cell(row, recipe, item, cell):
    dtype = cell['dtype']
    require(cell['arch'] == 'gfx942' and cell['GA'] == row['ga'] and cell['GSU'] == item['gsu']
            and cell['batch'] == 1 and cell['bpe_d'] == typed.OUTPUT_BYTES[row['out']] and cell['ws_bpe'] == 4
            and dtype == cell['dtypeB'] == row['cell']['dtype'] == row['cell']['dtypeB']
            and recipe['size']['matrixInstruction'] == [16, 16, inventory.DEPTH[dtype], 1]
            and recipe['types']['mi'] == recipe['types']['a'] == recipe['types']['b']
            and inventory.TOKEN[recipe['types']['mi']] == dtype, 'wrong matrix price')
    require((dtype == 'f32') == (not row['swizzle']) and all(
        bool(recipe['swizzle' + side]) == (row['swizzle'] == side) for side in 'AB'), 'unbound layout')


def endpoint(row, kernel, item, graph, control, reason, refill):
    recipe = kernel['recipe']
    require('refusal' not in control, 'stock refusal: ' + row['id'])
    forecast.protected(row, recipe, item, control['launch']['grid'])
    cell, _ = native.graph_input(row, recipe, item, graph, predict.NATIVE)
    check_cell(row, recipe, item, cell)
    if reason:
        require(row['ga'] == 2, 'unexpected inline fallback')
        values, bill = forecast.native_post(row, recipe, item, graph, control)
    else:
        require(row['ga'] != 3 or kernel['mbsk'] == 0, 'not the frozen inline service')
        values, bill = reduction.price(row, cell, recipe, item, control, control['base'], kernel['mbsk'])
    ladder = forecast.factorial(values, bill, inline=row['ga'] == 3 and item['gsu'] > 1)
    require(bill['pressure'] == reduction.pressure(row, control['misses'])
            and (bill['pressure'] is not None or ladder['Fp'] == ladder['F0']), 'pressure boundary drift')
    main = item['launches'][0]
    term = frontier.price(ladder['F2'], row['tiles'], recipe['size']['CUOccupancy'], main['groups'],
                          item['gsu'], refill)
    cycles = [ladder['F0'], ladder['Fp'], ladder['F2'], term['total']]
    require(all(backend.valid_cost(value) for value in cycles), 'nonpositive or unpriced endpoint')
    bill.update(refill=term, input_sha256=control['spec'], diagnostic=control['diagnostic'], misses=control['misses'],
                stock_ext=control['base'], packets=[launch['sha'] for launch in item['launches']])
    return cycles, bill


def prices(frame, packets, parent, profile):
    wire.extension(frame)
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
            cycles[arm], bills[arm] = endpoint(row, kernel, item, graph, controls[case][arm], reason,
                                              profile['refill_us'])
        vector = typed.deltas(cycles)
        require(len(vector) == len(METHODS) and vector[-1] == 0., 'wrong price vector')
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
        require(frame['schema'] == 'cover11/proof/1', 'exposed proof only')
        packets = wire.bind(frame, (census.OUT / (tag + '-packets.tsv')).read_text())
        predictions, bills = prices(frame, packets, parent, profile)
        print(tag, len(predictions), sha(compact(predictions)), sha(bills),
              Counter(row['native_fallback'] for row in predictions.values()))


if __name__ == '__main__':
    main()
