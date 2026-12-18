#!/usr/bin/env python3
"""Usage: tools/tcov11/disk.py tools/cover11/cpu.sh python3 -B -m tcov11.plain [--write]. Exposed proof only."""

import argparse

from busyrate9 import predict, reduction
from cover11 import forecast as typed, price
from ga3_10 import forecast, replicate, roster
from graph_origami.evidence import GRAPH, ROOT, parse, require, sha, verified
from perfwave9 import forecast as native
from perfwave9.panel import compact, save
from tcov11 import census, mixed, tariff


METHODS = tariff.METHODS


def endpoint(row, kernel, item, graph, control, reason, refill):
    recipe = kernel['recipe']
    cell, _ = native.graph_input(row, recipe, item, graph, predict.NATIVE)
    dtype = row['out']
    require(cell['arch'] == 'gfx942' and cell['batch'] == 1 and cell['GA'] == row['ga'] and cell['GSU'] == item['gsu']
            and cell['dtype'] == cell['dtypeB'] == dtype and cell['bpe_d'] == (4 if dtype == 'f32' else 2)
            and cell['ws_bpe'] == 4 and 'refusal' not in control and (row['ga'] != 3 or kernel['mbsk'] == 0),
            'plain endpoint outside the frozen domain')
    ladder, bill = forecast.endpoint(row, recipe, item, graph, control, reason, refill, False)
    require(len(ladder) == 7 and bill['pressure'] == reduction.pressure(row, control['misses']) and
            (dtype != 'f32' or (bill['pressure'] is None and ladder[2] == ladder[3])) and
            (not reason or ladder[3] == ladder[5]), 'pressure or fallback changed')
    return [ladder[index] for index in (2, 3, 5, 6)], bill


def prices(frame, packets, model, profile):
    require(mixed.extension(frame) == 'x4p', 'non-plain price')
    inputs = [(row, frame['kernels'][row['uid']]['recipe'], packets[row['id']]) for row in frame['rows']]
    controls = forecast.references(model, inputs)
    graph = parse((ROOT / GRAPH).read_bytes())
    helpers = reduction.profiles()[3]
    rows, details = {}, []
    for row, recipe, arms in inputs:
        case = row['id']
        kernel = frame['kernels'][row['uid']]
        mixed.identity(row, kernel)
        require(set(arms) == set(controls[case]) == {'S', 'T'}, 'unbound ST')
        split, = [item for item in arms.values() if item['gsu'] > 1]
        if row['ga'] == 3 or (row['out'] in helpers and
                              split['launches'][1]['symbol'] == helpers[row['out']]['2']['symbol']):
            reason = roster.fallback(row, split, helpers)
        else:
            reason = price.fallback(row, arms, helpers)
        cycles, bills = {}, {}
        for arm, item in arms.items():
            cycles[arm], bills[arm] = endpoint(row, kernel, item, graph, controls[case][arm], reason, profile['refill_us'])
        vector = price.deltas(cycles)
        require(len(vector) == len(METHODS) and vector[-1] == 0., 'wrong vector')
        rows[case] = dict(uid=recipe['uid'], body=row['body'], symbol=row['symbol'], problem=row['problem'],
                          ga=row['ga'], natural=row['natural'], parts=row['parts'], cycles=cycles,
                          delta_pct={price.EDIT: dict(edit=vector)}, comparisons={price.EDIT: dict(edit='ST')},
                          packets_sha256=sha(compact(arms)), native_fallback=reason)
        details.append(compact(dict(case=case, arms=bills)))
    require(len(rows) == len(inputs) == len(packets), 'incomplete forecast')
    return rows, b''.join(details)


def paths(previous):
    result = {key: previous['graph_paths'][key] for key in (price.EDIT, *METHODS[:-1])}
    result['Fp'] = 'Padded Half/BF16 MAC FLOPs and L2 miss bytes -> pressure clock. No XF32 pressure; Fp=F0.'
    result['F2'] = 'MBSK0 inline or verified PostGSU; retain native service when helper has no matching profile.'
    result['zero'] = 'No-change comparator.'
    return result


def rehearsal():
    raw = {suffix: (census.OUT / ('x4pa-' + suffix)).read_bytes() for suffix in (
        'plan.json', 'packets.tsv', 'selector.json', 'jobs.json')}
    frame = parse(raw['plan.json'])
    require(frame['schema'] == 'cover11/proof/1' and frame['cohort'] == 'x4pa', 'not a plain proof')
    packets = mixed.bind(frame, raw['packets.tsv'].decode())
    require(mixed.cpu_pack(frame) == raw['packets.tsv'] and parse(raw['selector.json']) ==
            mixed.reciprocal(frame, raw['packets.tsv']), 'selector drift')
    previous, model, profile = typed.check()
    rows, details = prices(frame, packets, model, profile)
    graph = parse(verified(replicate.EDIT, typed.PRIOR))
    return dict(schema='polymorphic-tensile/graph-v2-edit-record/1', id='codex-tcov11-x4pa',
                status='Exposed ABI proof, not a held-out test or timing', edit=price.EDIT,
                regime='gfx942 USO1 plain BF16/Half/XF32, no bias, scales or auxiliary output',
                ops=[dict(op='bind identical plain input and output types and serialized MAC'),
                     dict(op='edit resolved split only on the same incumbent')], structural_changes=[],
                nodes=graph['nodes'], edges=graph['edges'], methods=METHODS, paths=paths(previous),
                predicted_delta=rows, measured_delta=None,
                evidence=dict(inputs={key: sha(value) for key, value in raw.items()}, components=sha(details),
                              proof_screen=sha((census.OUT / 'x4p-screen.json').read_bytes()),
                              graph=previous['graph_sha256'], constants=previous['constants_sha256'], parent=typed.PRIOR))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    result = rehearsal()
    save(ROOT / 'graph/edits' / (result['id'] + '.json'), compact(result), args.write)
    print(sha(compact(result)), result['methods'], len(result['predicted_delta']))
