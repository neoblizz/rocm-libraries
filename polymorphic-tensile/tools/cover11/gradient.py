#!/usr/bin/env python3
"""Usage: tools/cover11/cpu.sh python3 -B -m cover11.gradient  # C37 public proof only."""

from busyrate9 import predict, reduction
from cover11 import census, price, secondary, wire
from ga3_10 import forecast
from graph_origami.evidence import GRAPH, ROOT, parse, require, sha
from perfwave9 import forecast as native
from perfwave9.panel import compact


def project(cycles, bill):
    """Keep BF16 pressure, native post and the independently frozen refill, not a byte-input fallback."""
    _, _, base, pressure, service, combined, total = cycles
    require(bill['pressure'] is not None and base == service and pressure == combined
            and combined + bill['refill']['cycles'] == total == bill['refill']['total'],
            'not the frozen different-helper projection')
    return [base, pressure, combined, total]


def prices(frame, packets, parent, profile):
    require(wire.extension(frame) == 'x2g', 'not a B-gradient panel')
    inputs = [(row, frame['kernels'][row['uid']]['recipe'], packets[row['id']]) for row in frame['rows']]
    controls = forecast.references(parent, inputs)
    graph = parse((ROOT / GRAPH).read_bytes())
    helpers = reduction.profiles()[3]
    predictions, components = {}, []
    for row, recipe, arms in inputs:
        case = row['id']
        require(set(arms) == set(controls[case]) == {'S', 'T'} and row['gradient'] == 'B'
                and (row['ga'], row['natural'], row['parts']) == (2, 1, 2), 'not a GA2 addition')
        reason = price.fallback(row, arms, helpers)
        require(reason == 'different_helper', 'unexpected B-gradient post identity')
        cycles, bills = {}, {}
        for arm, item in arms.items():
            cell, _ = native.graph_input(row, recipe, item, graph, predict.NATIVE)
            require(cell['arch'] == 'gfx942' and cell['GA'] == 2 and cell['GSU'] == item['gsu']
                    and cell['dtype'] == cell['dtypeB'] == row['out'] == 'bf16'
                    and cell['batch'] == 1 and cell['bpe_d'] == 2 and cell['ws_bpe'] == 4
                    and recipe['size']['matrixInstruction'] == [16, 16, 16, 1], 'incorrect gradient closure')
            values, bill = forecast.endpoint(row, recipe, item, graph, controls[case][arm], reason,
                                             profile['refill_us'], rehearsal=False)
            cycles[arm] = project(values, bill)
            bills[arm] = bill
        vector = price.deltas(cycles)
        require(len(vector) == len(secondary.METHODS) and vector[1] == vector[2] and vector[-1] == 0,
                'wrong BF16 gradient vector')
        components.append(compact(dict(case=case, arms=bills)))
        predictions[case] = dict(uid=row['uid'], body=row['body'], symbol=row['symbol'], problem=row['problem'],
                                 ga=row['ga'], natural=row['natural'], parts=row['parts'], cycles=cycles,
                                 delta_pct={price.EDIT: dict(edit=vector)}, comparisons={price.EDIT: dict(edit='ST')},
                                 packets_sha256=sha(compact(arms)), native_fallback=reason)
    require(len(predictions) == len(inputs) == len(packets), 'incomplete gradient prediction set')
    return predictions, b''.join(components)


if __name__ == '__main__':
    proof = parse((census.OUT / 'x2ga-plan.json').read_bytes())
    require(proof['schema'] == 'cover11/proof/1', 'not a public proof')
    bound = wire.bind(proof, (census.OUT / 'x2ga-packets.tsv').read_text())
    rows, details = prices(proof, bound, *forecast.model())
    print('X2g public proof:', len(rows), sha(compact(rows)), sha(details))
