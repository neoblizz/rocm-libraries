#!/usr/bin/env python3
"""Usage: HIP_VISIBLE_DEVICES=-1 PYTHONPATH=I_TOOLS:tools:RATE/py python3 -B -m busyrate9.p20_bills [--write]."""

import argparse
from collections import Counter
from pathlib import Path
import subprocess

from busyrate9 import inline, inline_context, inline_replay
from busyrate9.predict import compact
from graph_origami.evidence import GRAPH, ROOT, encode, parse, publish, require, sha, unique, verified


PROTOCOL = '380f41c9e8843ab197461f51e067f0c1bfdad9f8'
MAPPING = '0817fd8a25bba33cd7458536705865ef45fa3e4d'
MAP = ROOT / 'graph/edits/codex-busyrate9-inline-p20-map.json'
BILLS = inline.OUT / 'p20-bills.jsonl'
HASHES = inline.OUT / 'p20-inputs.json'
METHODS = ('F0', 'F1', 'F2')


def blob(name, pin=PROTOCOL):
    return subprocess.check_output(['git', 'show', f'{pin}:polymorphic-tensile/{name}'], cwd=ROOT)


def panel():
    from perfwave9 import forecast, inventory, panel as exposed, protocol, schedule, trace, worker
    from perfwave9 import inline as peer

    for module in (forecast, inventory, exposed, protocol, schedule, trace, worker, peer):
        source = Path(module.__file__)
        require(source.read_bytes() == blob('tools/perfwave9/' + source.name), 'wrong decoder')
    raw = {name: blob('graph/perfwave9/' + name + '.json') for name in
           ('plan', 'c-plan', 'inline-plan', 'inline-prices', 'inline-freeze', 'inline-run')}
    hashes = {name: sha(data) for name, data in raw.items()}
    first, third, plan, prices, freeze, run = map(parse, raw.values())
    require(hashes['plan'] == protocol.PANEL_DIGEST and hashes['c-plan'] == protocol.C_DIGEST
            and hashes['inline-plan'] == worker.INLINE_BOUND == freeze['plan_sha256'] == run['plan_sha256']
            == prices['plan_sha256'] and hashes['inline-prices'] == freeze['price_sha256'] == run['price_sha256']
            and hashes['inline-run'] == worker.INLINE_RUN and run['original_sha256'] == worker.INLINE_JOBS
            and hashes['inline-freeze'] == '668b9dde75aa23cc461b9f5b353f3c80d548419be49aa8401ac0a30d22c07122'
            and run['workspace_refusals'] == freeze['workspace_refusals'] and freeze['methods'] ==
            prices['ordered_methods'] == ['stock', 'ext', 'F0', 'zero'], 'unbound protocol')
    shapes = parse(verified(inline.OUT / 'inline.json', inline.FIRST))['design']['shapes']
    by_case = unique((shape['case'], shape) for shape in shapes)
    rows = [dict(row, origin=by_case[row['id']]['panel']) for frame in (first, third)
            for row in frame['rows'] if row['ga'] == 3]
    kernels = unique((row['uid'], frame['kernels'][row['uid']]) for frame in (first, third)
                     for row in frame['rows'] if row['ga'] == 3)
    require(len(kernels) == len(rows) == 883 and set(by_case) == set(freeze['admit']['I']) ==
            plan['cases'].keys() == prices['rows'].keys() == run['jobs'].keys(), 'panel coverage')
    packet_bytes = peer.PACKED.read_bytes()
    require(sha(packet_bytes) == prices['packets_sha256'] == run['build']['packets_sha256'], 'packet drift')
    hashes['packets'] = sha(packet_bytes)
    images = protocol.bind(dict(rows=rows, kernels=kernels), packet_bytes.decode('ascii'), resolve=peer.arms)
    for row in rows:
        case, cell = row['id'], row['cell']
        shape, kernel, design = by_case[case], kernels[row['uid']], plan['cases'][case]
        require(row['uid'] == shape['uid'] and row['out'] == shape['out'] and row['tiles'] == shape['tiles']
                and kernel['threads'] == shape['width'] and (cell['M'], cell['N'], cell['MT0'], cell['MT1']) ==
                (shape['rows'], shape['cols'], shape['mt0'], shape['mt1']) and peer.design(row, kernel) == design,
                'different incumbent')
        require(sha(compact(images[case])) == prices['rows'][case]['packets_sha256'], 'packet set mismatch')
        refused = {arm for arm, parts in design['arms'].items() if peer.workspace_refused(row, parts)}
        require(refused == set(freeze['workspace_refusals'].get(case, [])), 'workspace disagreement')
        legal = [pair for pair in design['pairs'] if refused.isdisjoint(pair)]
        images[case] = {arm: item for arm, item in images[case].items() if arm not in refused}
        job = run['jobs'][case]
        require(job['tranche'] == 'I' and job['release'] == row['release']
                and schedule.command(row, images[case], legal) == job['command'], 'different admitted command')
    return rows, by_case, kernels, images, plan, prices, hashes


def component(row, recipe, item, graph, expected):
    from busyrate9 import forecast_c, predict
    from graph_origami import backend, extensions
    from perfwave9 import forecast

    cell = forecast.graph_input(row, recipe, item, graph, predict.NATIVE)[0]
    launch, _ = extensions.resolved_launch(cell, recipe)
    launch['warm'] = True
    main, = item['launches']
    require(item['mask'] == 3 and item['mode'] == 1 and not item['wgm'] and
            launch['stagger']['staggerU'] == item['effective'] == 0 and
            main['raw'][1] == 0xc000 | item['gsu'], 'different protected launch')
    control = dict(launch=launch, spec=sha(encode(backend.arguments(recipe, cell))))
    values, bill = forecast_c.endpoint(row, recipe, item, graph, control, expected[:2], 0)
    require(values[:3] == expected, 'stock, extension or F0 drift')
    return values, bill


def build(write=False):
    from busyrate9 import forecast_c, predict, reduction, score_c
    from graph_origami import extensions
    from splitx.forecast import runtime

    rows, shapes, kernels, images, plan, prices, hashes = panel()
    original = parse(verified(forecast_c.HELD, score_c.PIN))
    graph_raw = (ROOT / GRAPH).read_bytes()
    require(all(sha(verified(name, score_c.PIN)) == value for name, value in original['sources'].items())
            and sha(graph_raw) == prices['graph_sha256'] == original['graph_sha256']
            and extensions.constants()[1] == prices['constants_sha256'] == original['constants_sha256']
            and runtime(predict.NATIVE) == prices['F0'] == original['rate'] and
            reduction.native()[1] == original['native'] and reduction.profiles()[0] == prices['compute_clocks_ghz'],
            'changed C source, graph, constants, clocks, or binary')
    graph = parse(graph_raw)
    instrument = verified(inline_replay.EVENTS, inline_context.AUDIT)
    controls = unique(((event['case'], event['variant']), event) for event in map(parse, instrument.splitlines()))
    results, endpoints, aliases, cross_checks = [], 0, 0, 0
    for row in rows:
        case = row['id']
        design = plan['cases'][case]
        reference = prices['rows'][case]
        recipe = kernels[row['uid']]['recipe']
        cycles, bills = {}, {}
        for arm, item in images[case].items():
            cycles[arm], bills[arm] = component(row, recipe, item, graph, reference['cycles'][arm])
            require(bills[arm]['f1']['clock'] == reference['clock_ghz'][arm], 'F0 clock drift')
            endpoints += 1
        if row['origin'] == 'C':
            for arm, prior in [('S', 'S'), (str(row['parts']), 'T')]:
                require(cycles[arm] == original['rows'][case]['cycles'][prior], 'changed original C price')
                cross_checks += 1
        for count in design['aliases']:
            require(cycles['S'] == cycles[str(count)] and images[case]['S']['launches'] ==
                    images[case][str(count)]['launches'], 'nonidentical alias')
            aliases += 1
        comparisons = {}
        for count, name in inline_context.VARIANT.items():
            pair = design['from_one'].get(str(count))
            if not pair or not set(pair) <= cycles.keys():
                continue
            anchor, split = pair[::-1] if pair == 'S1' else pair
            require([images[case][side]['gsu'] for side in (anchor, split)] == [1, count], 'anchor mismatch')
            event = controls[case, name]
            terms = shapes[case]['predicted_us'][name]
            require(all(abs(bills[split][model]['new'] / 2100 - terms['full_minus_writers']) < 1.e-10
                        for model in ('f1', 'f2')), 'service mismatch')
            comparisons[str(count)] = dict(pair=pair, anchor=anchor, split=split, floor=event['us']['floor'],
                                            handoff=event['us']['EW'] - terms['sync'],
                                            full=event['us']['FW'] - terms['full_minus_writers'])
        results.append(dict(case=case, uid=row['uid'], origin=row['origin'], natural=row['natural'],
                            packets_sha256=reference['packets_sha256'], comparisons=comparisons,
                            cycles={arm: values[2:] for arm, values in cycles.items()}))
    coverage = Counter(count for item in results for count in item['comparisons'])
    require(coverage == {'2': 883, '4': 737, '8': 528} and aliases == 208 and cross_checks == 512,
            'unmatched curves')
    raw = b''.join(map(compact, results))
    metadata = dict(protocol=PROTOCOL, original_c=score_c.PIN, mapping=MAPPING, mapping_sha256=sha(verified(MAP, MAPPING)),
                    synthetic=inline_context.AUDIT, synthetic_sha256=sha(instrument), sources=hashes, cycles=METHODS,
                    bills_sha256=sha(raw), counts=coverage, endpoints=endpoints, aliases=aliases, prior_c=cross_checks,
                    scope='post hoc, exposed GA3 only. No fitted terms, no timed inputs from P20.')
    publish(BILLS, raw, write)
    publish(HASHES, encode(metadata), write)
    print('P20 reference accounting:', endpoints, 'endpoints;', coverage, 'direct comparisons')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    build(parser.parse_args().write)
