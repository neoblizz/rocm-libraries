#!/usr/bin/env python3
"""Usage: bash tools/add11/g1-cpu.sh price [--write] (CPU eligibility and protocol rehearsal, not GF)."""

import argparse
from collections import Counter
from functools import lru_cache
from math import isclose

from add11 import g1, g1_wire
from add11.forecast import EDIT, percentages, validate
from graph_origami import backend, extensions, gsu
from graph_origami.evidence import GRAPH, encode, parse, publish, require, sha, verified
from perfwave9.forecast import graph_input
from perfwave9.panel import compact
from splitx.forecast import runtime


METHODS = ['F0', 'zero']
SUPPLY = g1.OUT / 'g1-supply.jsonl'
PROOF = g1.OUT / 'g1-support.json'
PATH = 'GSU -> serialized parts and grid -> native tile rounds + native parallel reduction -> TIME'


@lru_cache(maxsize=1)
def graph():
    return parse(verified(GRAPH, g1.BASE))


def endpoint(row, kernel, arm, item):
    """Use only the resolved schedule: no address model, service replacement or clock override."""
    recipe = kernel['recipe']
    cell, _ = graph_input(row, recipe, item, graph(), gsu.PRODUCT)
    launch, flags = extensions.resolved_launch(cell, recipe)
    main, *posts = item['launches']
    parts = item['gsu']
    require(cell['uso'] == 1 and item['mask'] == 3 and item['mode'] == 1 and not any(launch['stagger'].values())
            and launch['parts'] == parts == main['raw'][1] and main['raw'][2] == item['traversal']
            and launch['grid'] == main['groups'] == row['tiles'] * parts and not launch['dynamic']
            and launch['reduction'] == ('parallel' if posts else None) and bool(posts) == (parts > 1)
            and flags == ['unverified_local_auto_gsu'], 'not a resolved protected GA2 launch')
    require(item['force'] == (0 if arm == 'S' else row['parts']) and main['natural'] == row['natural'],
            'not the same automatic incumbent')
    spec = backend.arguments(recipe, cell)
    require(spec['arch'] == 'gfx1201' and spec['hardware'] == g1_wire.census()['hardware'], 'different hardware')
    api = backend.binding(gsu.PRODUCT)
    inputs = backend.native(spec, revision=gsu.PRODUCT)
    stock = api.compute_total_latency(*inputs)
    if not backend.valid_cost(stock):
        return None
    context = api.context_t(*inputs)
    result = api.estimate_with_mechanisms(*inputs, extensions.options(api, launch, 'fixup'))
    expected = 4 * 2 * cell['M'] * cell['N'] * parts if posts else 0
    require(result.stock_cycles == stock and backend.valid_cost(result.cycles) and result.grid == main['groups']
            and context.num_output_tiles == row['tiles'] and result.fixup_cycles == result.queue_cycles == 0
            and result.partial_reads == result.partial_writes == (main['groups'] if posts else 0)
            and isclose(result.partial_bytes, expected, rel_tol=1.e-12)
            and (posts or stock == result.cycles), 'stock or native schedule mismatch')
    return dict(cycles=result.cycles, raw_stock_cycles=stock, raw_stock_grid=context.num_wgs,
                grid=result.grid, gsu=parts, rounds=result.rounds, partial_bytes=result.partial_bytes,
                input_sha256=sha(encode(spec)), packet_sha256=[entry['sha'] for entry in item['launches']])


def price(frame, bound):
    rows, bills, refusals = {}, {}, {}
    for row in frame['rows']:
        case = row['id']
        kernel = frame['kernels'][row['uid']]
        arms = bound[case]
        require(list(arms) == ['S', 'T'] and row['body'] == kernel['abi']['body'] and row['ga'] == 2,
                'not GA2 ST')
        details = {arm: endpoint(row, kernel, arm, arms[arm]) for arm in 'ST'}
        if not all(details.values()):
            refusals[case] = 'stock_refused_' + ''.join(key for key, value in details.items() if not value)
            continue
        bills[case] = details
        cycles = {arm: [details[arm]['cycles']] for arm in 'ST'}
        vector = percentages(cycles, METHODS)
        fields = ('uid', 'index', 'body', 'code', 'symbol', 'problem', 'ga', 'natural', 'parts', 'tiles', 'out')
        rows[case] = dict({key: row[key] for key in fields}, batch=1, dtype=row['cell']['dtype'], cycles=cycles,
                          delta_pct={EDIT: dict(edit=vector)}, comparisons={EDIT: dict(edit='ST')},
                          delta_cycles=cycles['T'][0] - cycles['S'][0],
                          packets_sha256=sha(compact(arms)), ops={arm: item['ops'] for arm, item in arms.items()},
                          packet_sha256={arm: details[arm]['packet_sha256'] for arm in 'ST'})
    require(set(rows) | set(refusals) == bound.keys(), 'incomplete price coverage')
    validate(dict(rows=rows, methods=METHODS))
    return rows, bills, refusals


def candidates():
    path = g1.DATA / 'g1-candidates.jsonl'
    raw = path.read_bytes() if path.is_file() else g1.census()[1]
    require(sha(raw) == g1_wire.census()['candidate_sha256'], 'different census')
    return [dict(entry, id=f'gs-{index}') for index, entry in enumerate(map(parse, raw.splitlines()))
            if entry['stored'] != 1]


def support(write):
    samples = candidates()
    frame = g1_wire.plan(samples)
    text = g1_wire.pack(frame)
    bound = g1_wire.bind(frame, text)
    prices, details, refusals = price(frame, bound)
    selected = [sample for sample in samples if sample['id'] in prices]
    supply = b''.join(map(compact, selected))
    result = dict(schema='add11/g1-support/1', census=g1_wire.CENSUS, method=METHODS, path=PATH,
                  scope='CPU only, structural support, not held-out forecasts or gates',
                  build=runtime(gsu.PRODUCT), graph_sha256=sha(verified(GRAPH, g1.BASE)),
                  pack_sha256=sha(g1_wire.PACK.read_bytes()), helper_sha256=sha(g1_wire.HELPERS.read_bytes()),
                  launches=len(text.splitlines()), launches_sha256=sha(text.encode()),
                  counts=Counter(sample['band'] for sample in selected), total=len(samples),
                  supported=len(selected), bodies=len({sample['code'] for sample in selected}),
                  problems=len({tuple(sample['shape']) for sample in selected}),
                  schedule_changed=sum(item['raw_stock_grid'] != item['grid']
                                       for ends in details.values() for item in ends.values()),
                  refusal_counts=Counter(refusals.values()), refusals=refusals, supply_sha256=sha(supply))
    print({key: result[key] for key in ('counts', 'refusal_counts', 'bodies', 'problems', 'schedule_changed')})
    publish(SUPPLY, supply, write)
    publish(PROOF, encode(result), write)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    support(parser.parse_args().write)
