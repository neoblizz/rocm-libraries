#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools:$HOME/pt-data/codex-splitx/ext/py python3 -B -m perfwave9.queue_price [--write]"""

import argparse
from collections import Counter
import math
from statistics import median

from graph_origami import backend, extensions
from graph_origami.evidence import BASE, GRAPH, ROOT, parse, require, sha, unique
from perfwave9.forecast import METHODS, NATIVE, PRICES, contrast, graph_input, independent, native, runtime
from perfwave9.inventory import DATA, OUT
from perfwave9.panel import compact, regime, save
from perfwave9.protocol import BLOCKS, HOT, PANEL_DIGEST, WARM, endpoint, packets, plan, validate
from perfwave9.queue_registry import QUEUE_EDITS, REGISTRY, REPAIRS, inputs, variants
from perfwave9.schedule import HISTORICAL_FLOOR, receipt, task
from steer8.regime import structural


JOBS = OUT / 'sk-jobs.json'
QUOTES = OUT / 'sk-prices.json'
PATHS = dict(streamk='StaticGrid->StreamK.DynamicWorkQueue->grid+partial slots+arrival tree+queue tickets->TIME',
             streamk_ws='StaticGrid->StreamK.DynamicWorkQueue+WorkQueueStealing->partials+tickets+steal probe->TIME',
             stealing='WorkQueueStealing->QUEUE_ATOMIC+STEAL_BOUND->TIME at fixed split and grid',
             repair='WorkGroupMapping->SHARED_OPERAND_REUSE->TIME')


def queue_arm(row, kernel, arm, width, item, main, info, base):
    cell = row['cell']
    tiles = row['tiles']
    items, split_tiles, wire, per_item, grid, slots, workspace = info
    parts = wire if split_tiles else 1
    loops = math.ceil(cell['K'] / cell['DU'])
    require(split_tiles in (0, tiles) and wire >= 2 and items == grid == tiles * parts
            and per_item == loops // wire and slots == split_tiles * wire
            and workspace == slots * 4 * cell['MT0'] * cell['MT1'] <= 256 << 20,
            f"{row['id']} {arm} unresolved split {info}, {loops} loops")
    require(main['symbol'] == item['symbol'] and main['natural'] == main['gsu'] == 0
            and main['groups'] == grid and main['width'] == kernel['threads'] and main['space'] == workspace,
            'wrong queue target')
    reference = base['raw']
    control = reference[1] & ~0x3fff
    traversal = (reference[2] & 0xffff0000) | width if width else reference[2]
    expected = [1, control, traversal, grid] + reference[4:16] + [6, 0, loops, items, split_tiles, wire, per_item, grid]
    expected += [0x3f800000, 0, 4 if workspace else 0, 0, 3, 0, 3, 0] + reference[22:35] + [0] * 8
    require(main['raw'] == expected, f"{row['id']} {arm} queue ABI")
    resolved = structural(regime(kernel, gsu=1), cell['M'], cell['N'], cell['K'])
    mask = sum(1 << index for index, axis in enumerate(('rows', 'cols')) if axis in resolved['preserved'])
    stealing = REPAIRS.get(arm, arm) == 'W'
    ops = [f'add_node(StreamK,WA=queue,grid={grid},parts={parts})']
    if stealing:
        ops.append('add_node(WorkQueueStealing)')
    if width:
        ops.append(f'set(WorkGroupMapping={width})')
    return dict(mode=0, force=0, wgm=width, gsu=parts, control=control, traversal=traversal, mask=3 if slots else mask,
                effective=0 if slots else resolved['su_eff'], ops='; '.join(ops), index=item['index'], uid=item['uid'],
                launches=[main], wire=wire, split_tiles=split_tiles, stealing=stealing, slots=slots)


def bind(frame, registry, packed, decompositions):
    require(registry['plan_sha256'] == PANEL_DIGEST, 'queue registry')
    images = packets(packed)
    schedules = unique(((case, arm), list(map(int, values))) for case, arm, *values in
                       (line.split() for line in decompositions.splitlines()))
    original = packets((DATA / 'packed.tsv').read_text())
    require(sha((DATA / 'packed.tsv').read_bytes()) == parse(PRICES.read_bytes())['packets_sha256'], 'DP base changed')
    bound = {}
    for row in frame['rows']:
        case = row['id']
        if case in registry['refused']:
            continue
        kernel = frame['kernels'][row['uid']]
        controls = registry['rows'][case]['arms']
        base = images.pop((case, 'A', 0))
        helper = images.pop((case, 'A', 1), None)
        require(base == original[case, 'A', 0] and helper == original.get((case, 'A', 1)), 'control differs from DP')
        control = endpoint(row, kernel, 'A')
        validate(row, kernel, 'A', control, base, helper)
        control.update(index=controls['A']['index'], launches=[base, helper] if helper else [base])
        bound[case] = endpoints = {'A': control}
        for arm, width in variants(row, kernel).items():
            if arm != 'A':
                item = controls[REPAIRS.get(arm, arm)]
                endpoints[arm] = queue_arm(row, kernel, arm, width, item, images.pop((case, arm, 0)),
                                           schedules.pop((case, arm)), base)
        for first, second in [('Q', 'W'), ('L', 'V')]:
            if first in endpoints:
                require(endpoints[first]['launches'][0]['sha'] == endpoints[second]['launches'][0]['sha'],
                        'work stealing changed inputs')
    require(not images and not schedules, 'extra metadata')
    return bound


def closure(row, kernel, arm, item, graph, revision):
    if arm == 'A':
        return graph_input(row, kernel, item, graph, revision)
    _, cell, _, trace = backend.close(kernel, row['cell'], '', item['ops'], graph, revision=revision)
    control = item['control']
    require(cell['GSU'] == 1 and cell['GA'] == 'PartialsBuffer' and cell['TPS'] == 'SK'
            and cell['WA'] == 'queue' and bool(cell.get('WQS')) == item['stealing']
            and cell['sk_parts'] == item['gsu'] and cell['sk_grid'] == item['launches'][0]['groups']
            and cell['SU'] == control >> 16 & 255 and cell['shift'] == control >> 24 & 31
            and cell['mapping'] == control >> 29 and cell['WGM'] == item['traversal'] & 65535
            and kernel['size']['workGroupMappingXCC'] == (item['traversal'] >> 16 & 63), 'queue closure drift')
    return cell, trace


def evaluate(row, kernel, arms, graph, stock, counts):
    details, cycles, warnings = {}, {}, {}
    for arm, item in arms.items():
        cell, trace = closure(row, kernel, arm, item, graph, NATIVE)
        launch, flags = extensions.resolved_launch(cell, kernel)
        launch['warm'] = True
        require(launch['parts'] == item['gsu'] and launch['grid'] == item['launches'][0]['groups']
                and launch['dynamic'] == (arm != 'A'), 'pricing the wrong launch')
        if launch['stagger']['staggerU'] != item['effective']:
            if arm == 'A':
                require(cell['K'] // cell['DU'] % cell['GSU'] and launch['stagger']['staggerU'] < item['effective'],
                        'unexpected DP clamp')
                flags.append('longest_split_proxy')
            else:
                require(item['split_tiles'] == row['tiles'] and item['effective'] == 0, 'unexpected queue clamp')
                flags.append('all_partial_stagger_off')
            launch['stagger']['staggerU'] = item['effective']
        cycles[arm], evidence = native(kernel, cell, stock[arm], launch)
        details[arm] = [trace, stock[arm], launch, evidence]
        if flags:
            warnings[arm] = flags
        counts.update(flags)
        counts.update('stock:' + tag for tag in stock[arm]['launch']['flags'])
    return dict(cycles=cycles, delta_pct={key: contrast(cycles, *names) for key, names in QUEUE_EDITS.items()},
                split={arm: item['gsu'] for arm, item in arms.items()}, ops={arm: item['ops'] for arm, item in arms.items()},
                queue_words=arms['Q']['launches'][0]['raw'][18:24], flags=warnings, diagnostics_sha256=sha(compact(details)))


def calculate(stock_only=False):
    frame = plan()
    registry = parse(REGISTRY.read_bytes())
    packed = (DATA / 'sk-packed2.tsv').read_text()
    decompositions = (DATA / 'sk-info2.tsv').read_text()
    bound = bind(frame, registry, packed, decompositions)
    graph = parse((ROOT / GRAPH).read_bytes())
    stock = {} if stock_only else independent('perfwave9.queue_price')
    original = parse(PRICES.read_bytes())
    forecasts, jobs, flags = {}, {}, Counter()
    for row in frame['rows']:
        case = row['id']
        if case not in bound:
            continue
        arms = bound[case]
        kernel = frame['kernels'][row['uid']]['recipe']
        if stock_only:
            forecasts[case] = {arm: backend.endpoint(kernel, closure(row, kernel, arm, item, graph, BASE)[0])
                               for arm, item in arms.items()}
            continue
        quote = forecasts[case] = evaluate(row, kernel, arms, graph, stock['rows'][case], flags)
        require(quote['cycles']['A'] == original['rows'][case]['cycles']['A'], 'repriced incumbent')
        jobs[case] = task(dict(row, release='Queue'), arms, quote['delta_pct'], QUEUE_EDITS)
    if stock_only:
        return dict(build=runtime(BASE), rows=forecasts)
    prices = dict(schema='perfwave9/prices/1', plan_sha256=PANEL_DIGEST, packets_sha256=sha(packed.encode()),
                  decomposition_sha256=sha(decompositions.encode()), registry_sha256=sha(REGISTRY.read_bytes()),
                  stock=stock['build'], native=runtime(NATIVE), ordered_methods=METHODS, graph_paths=PATHS,
                  graph_sha256=sha((ROOT / GRAPH).read_bytes()), constants_sha256=extensions.constants()[1],
                  zero_pct=0., flags=flags, arms=QUEUE_EDITS, rows=forecasts)
    build = receipt('sk-', packed, {'Queue': registry['images']})
    build.update(input_sha256=sha(('\n'.join(inputs(frame, registry)) + '\n').encode()))
    tasks = dict(schema='perfwave9/jobs/1', build=build, plan_sha256=PANEL_DIGEST, price_sha256=sha(compact(prices)),
                 blocks=BLOCKS, hot=HOT, warm=WARM, proposal_floor_pct=HISTORICAL_FLOOR, edits=QUEUE_EDITS, jobs=jobs)
    return prices, tasks


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    parser.add_argument('--stock', action='store_true')
    args = parser.parse_args()
    if args.stock:
        print(compact(calculate(True)).decode(), end='')
    else:
        prices, tasks = calculate()
        save(QUOTES, compact(prices), args.write)
        save(JOBS, compact(tasks), args.write)
        print(sha(compact(prices)), len(tasks['jobs']), prices['flags'])
        for name in QUEUE_EDITS:
            for method in range(2):
                values = [row['delta_pct'][name]['edit'][method] for row in prices['rows'].values()]
                print(name, METHODS[method], median(values), Counter((value > 0) - (value < 0) for value in values))
