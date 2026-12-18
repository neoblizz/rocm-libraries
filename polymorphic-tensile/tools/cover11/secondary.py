#!/usr/bin/env python3
"""Usage: tools/cover11/cpu.sh python3 -B -m cover11.secondary x2va x2ia  # public proofs only."""

import argparse
from collections import Counter

from busyrate9 import predict, reduction
from cover11 import census, price, wire
from ga3_10 import forecast
from graph_origami.evidence import GRAPH, ROOT, parse, require, sha
from perfwave9 import forecast as native
from perfwave9.panel import compact


METHODS = ['F0', 'Fp', 'F2', 'F2+GA3', 'zero']


def check_cell(row, recipe, item, cell):
    if row['release'] in ('VectorH', 'VectorR'):
        require(row['scale_ab'] == 'Vector' and not row['scale_cd'], 'incorrect outer-scale mode')
        price.check_cell(row, recipe, item, cell)
        return
    require(row['release'] == 'Int8' and row['out'] == 'i32' and not row['scale_ab'] and not row['scale_cd']
            and cell['arch'] == 'gfx942' and cell['GA'] == row['ga'] and cell['GSU'] == item['gsu']
            and cell['batch'] == 1 and cell['bpe_d'] == cell['ws_bpe'] == 4
            and recipe['size']['matrixInstruction'] == [16, 16, 32, 1]
            and all(cell[key] == row['cell'][key] == 'i8' for key in ('dtype', 'dtypeB')),
            'incorrect integer closure')


def endpoint(row, kernel, item, graph, control, refill):
    recipe = kernel['recipe']
    require('refusal' not in control, 'unpriced reference: ' + row['id'])
    forecast.protected(row, recipe, item, control['launch']['grid'])
    cell, _ = native.graph_input(row, recipe, item, graph, predict.NATIVE)
    check_cell(row, recipe, item, cell)
    if row['ga'] == 3:
        require(kernel['mbsk'] == 0, 'not the frozen inline service')
        values, bill = reduction.price(row, cell, recipe, item, control, control['base'], kernel['mbsk'])
    else:
        values, bill = forecast.native_post(row, recipe, item, graph, control)
    ladder = forecast.factorial(values, bill, inline=row['ga'] == 3 and item['gsu'] > 1)
    cycles, term = price.costs(row, item, ladder, bill, recipe['size']['CUOccupancy'], refill)
    bill.update(refill=term, input_sha256=control['spec'], diagnostic=control['diagnostic'], misses=control['misses'],
                stock_ext=control['base'], packets=[launch['sha'] for launch in item['launches']])
    return cycles, bill


def prices(frame, packets, parent, profile):
    require(wire.extension(frame) in ('x2v', 'x2i'), 'not an E16 price')
    inputs = [(row, frame['kernels'][row['uid']]['recipe'], packets[row['id']]) for row in frame['rows']]
    controls = forecast.references(parent, inputs)
    graph = parse((ROOT / GRAPH).read_bytes())
    helpers = reduction.profiles()[3]
    predictions, details = {}, []
    for row, _, arms in inputs:
        case = row['id']
        require(set(arms) == set(controls[case]) == {'S', 'T'}, 'wrong arm set')
        kernel = frame['kernels'][row['uid']]
        reason = price.fallback(row, arms, helpers)
        cycles, bills = {}, {}
        for arm, item in arms.items():
            cycles[arm], bills[arm] = endpoint(row, kernel, item, graph, controls[case][arm], profile['refill_us'])
        vector = price.deltas(cycles)
        require(len(vector) == len(METHODS) and vector[0] == vector[1] and vector[-1] == 0., 'wrong price vector')
        details.append(compact(dict(case=case, arms=bills)))
        predictions[case] = dict(uid=row['uid'], body=row['body'], symbol=row['symbol'], problem=row['problem'],
                                 ga=row['ga'], natural=row['natural'], parts=row['parts'], cycles=cycles,
                                 delta_pct={price.EDIT: dict(edit=vector)}, comparisons={price.EDIT: dict(edit='ST')},
                                 packets_sha256=sha(compact(arms)), native_fallback=reason)
    require(len(predictions) == len(inputs) == len(packets), 'incomplete prediction set')
    return predictions, b''.join(details)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('tags', nargs='+', choices=('x2va', 'x2ia'))
    args = parser.parse_args()
    parent, profile = forecast.model()
    for tag in args.tags:
        frame = parse((census.OUT / (tag + '-plan.json')).read_bytes())
        require(frame['schema'] == 'cover11/proof/1', 'not a public proof')
        packets = wire.bind(frame, (census.OUT / (tag + '-packets.tsv')).read_text())
        rows, details = prices(frame, packets, parent, profile)
        print(tag, len(rows), sha(compact(rows)), sha(details), Counter(row['native_fallback'] for row in rows.values()))


if __name__ == '__main__':
    main()
