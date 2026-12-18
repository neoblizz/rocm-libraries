#!/usr/bin/env python3
"""Usage: bash tools/ga3_10/blind.sh forecast --rehearse | --write (one joint E/F publication)."""

import argparse
from collections import Counter
import os
import subprocess
import sys

from busyrate9 import cohort, forecast_c, forecast_d, held, neighbors, predict, reduction
from ga3_10 import conditional, frontier, replay, roster
from ga3_10.factorial import factorial
from ga3_10.frame import OUT, TOOLS
from graph_origami import backend, extensions
from graph_origami.evidence import BASE, GRAPH, ROOT, encode, git, parse, publish, require, sha, verified
from perfwave9 import forecast, protocol
from perfwave9.panel import compact
from splitx.forecast import runtime


NEW = {'E': 'F2+GA3', 'F': 'F2+M'}
SEEDS = {'E': 10030, 'F': 10031}
EDIT = 'gsu_strict'
PATHS = {group: OUT / ('held-' + group.lower() + '.json') for group in NEW}
COMPONENTS = {group: OUT / (group.lower() + '-components.jsonl') for group in NEW}
RECORD = ROOT / 'graph/edits/codex-ga3-10-forecast.json'


def methods(group):
    return ['stock', 'ext', 'F0', 'Fp', 'F1', 'F2', NEW[group], 'zero']


def primary(group, secondary=False):
    candidate = NEW[group] if secondary or group == 'E' else 'F2'
    baseline = 'F2' if secondary else 'F0'
    return dict(edit=EDIT, contrast='edit', arms='ST', metric='median absolute log-ratio error',
                method=candidate, comparator=baseline, inference=dict(seed=SEEDS[group], draws=10000),
                population=f'all {group} first passes in plan order, one per body; no filtering, no repeat pooling',
                rule=f'paired body percentile 95% CI upper({candidate} minus {baseline}) < 0',
                cells='also report per exact registered cell; empty cells cannot pass')


def expectation():
    calibration = parse(verified(replay.RECORD, roster.TERM))['measured_delta']
    cells = {}
    for natural in (1, 2, 4, 8):
        source = calibration[str(max(2, natural))]['natural_one' if natural == 1 else 'natural_split']
        cells[f'GA3/g{natural}'] = {name: source['methods'][name]['median_abs_log']
                                  for name in ('F0', 'F2', 'F2+GA3')}
    return dict(P20=cells, origin='graph/edits/codex-ga3-10-frontier.json:measured_delta',
                interpretation='Calibration is g/1; natural split pools all natural counts. Absolute log error is '
                               'invariant to reciprocating both ratios. These are analogues, not forecasts of error.',
                E='Expect primary failure unless E differs from P20: worse than F0 in all four analogues. '
                  'Expect improvement vs F2 on 4/8; no extra resident refill on P20 natural-split 2.',
                F='GA2, only g=2 vs 1. Transfer of the same refill price is unvalidated; no GA2 service extrapolation.')


def model():
    git('merge-base', '--is-ancestor', roster.TERM, 'origin/pt/codex-ga3-10')
    parent = parse(verified(forecast_c.HELD, forecast_d.PARENT))
    require(sha(forecast_c.HELD.read_bytes()) == forecast_d.PARENT_SHA and parent['ops'] == forecast_c.OPS,
            'not the C ladder')
    for name, digest in parent['sources'].items():
        require(sha(verified(name, forecast_d.PARENT)) == digest, 'changed C source: ' + name)
    for path, digest in reduction.TABLES.items():
        require(sha(verified(path, forecast_d.PARENT)) == digest == parent['profiles'][path.name], 'probe drift')
    require(sha((ROOT / GRAPH).read_bytes()) == parent['graph_sha256'] and extensions.constants()[1] ==
            parent['constants_sha256'] and runtime(predict.NATIVE) == parent['rate']
            and reduction.native()[1] == parent['native'], 'graph, constants or native drift')
    for name in ('frontier.py', 'replay.py'):
        verified(TOOLS / name, roster.TERM)
    profile = parse(verified(frontier.PROFILE, roster.TERM))
    require(profile['cycles_per_us'] == frontier.CYCLES_PER_US and profile['cus'] == frontier.CU,
            'different reference device')
    return parent, profile


def reference(lane):
    inputs = parse(sys.stdin.buffer.read())
    revision = BASE if lane == 'stock' else extensions.NATIVE
    require(runtime(revision) == inputs['build'], 'different comparator')
    graph = parse((ROOT / GRAPH).read_bytes())
    result = {}
    for row, recipe, arms in inputs['inputs']:
        case = row['id']
        require(case not in result, 'duplicate reference case')
        result[case] = endpoints = {}
        for arm, item in arms.items():
            if lane == 'stock':
                cell, _ = forecast.graph_input(row, recipe, item, graph, revision)
                control = backend.endpoint(recipe, cell)
                refused = control.get('refusal') == 'DBL_MAX' and control['cycles'] is None
                require(control['effective_su'] == 0 and (refused if conditional.eligible(row, recipe)
                                                        else control['cycles'] is not None), 'unexpected stock result')
                endpoints[arm] = control
            else:
                control = inputs['stock'][case][arm]
                if control['cycles'] is None:
                    endpoints[arm] = conditional.refusal(row, recipe, item, graph, control)
                    continue
                costs, flags, details = forecast.endpoint(row, recipe, item, graph, control)
                endpoints[arm] = dict(base=costs, spec=control['input_sha256'], launch=details[2],
                                      flags=flags, stock_flags=control['launch']['flags'],
                                      misses=details[3]['l2_miss_bytes'], diagnostic=sha(compact(details)))
    sys.stdout.buffer.write(compact(result))


def references(parent, inputs):
    result = None
    for lane in ('stock', 'ext'):
        directory = forecast.PREVIOUS / lane / 'py'
        env = dict(os.environ, PYTHONPATH=os.environ['PYTHONPATH'].rsplit(':', 1)[0] + ':' + str(directory))
        data = compact(dict(inputs=inputs, stock=result, build=parent[lane]))
        result = parse(subprocess.check_output([sys.executable, '-B', '-m', 'ga3_10.forecast', '--lane', lane],
                                               input=data, cwd=ROOT, env=env))
    return result


def native_post(row, recipe, item, graph, control):
    clocks, _, table, _ = reduction.profiles()
    load = reduction.pressure(row, control['misses'])
    mixed = clocks if load is None else neighbors.rates(table, load)
    arms = []
    for rates in (clocks, mixed):
        costs, frequency = held.price(row, recipe, item, graph, control['base'], control, rates)
        arms.append(dict(original=costs[2], total=costs[2], clock=frequency))
    return [*control['base'], arms[0]['total'], arms[0]['total'], arms[1]['total']], dict(
        pressure=load, f1=arms[0], f2=arms[1])


def protected(row, recipe, item, grid):
    main = item['launches'][0]
    size = recipe['size']
    flags = (size['globalSplitUCoalesced'] << 15) | (size['globalSplitUWorkGroupMappingRoundRobin'] << 14)
    require(main['raw'][1] == item['control'] == flags | item['gsu'] and item['mask'] == 3
            and item['mode'] == 1 and item['effective'] == 0 and not item['wgm']
            and main['groups'] == row['tiles'] * item['gsu'] == grid, 'not protected ST')


def endpoint(row, recipe, item, graph, control, reason, refill, rehearsal):
    main = item['launches'][0]
    protected(row, recipe, item, control['launch']['grid'])
    if 'refusal' in control:
        require(reason == 'batch' and not rehearsal, 'wrong refusal regime')
        values, bill = conditional.costs(row, recipe, item, graph, control)
    elif reason:
        require(row['ga'] == 2, 'unexpected service fallback')
        values, bill = native_post(row, recipe, item, graph, control)
    else:
        values, bill = forecast_c.endpoint(row, recipe, item, graph, control, control['base'], 0 if row['ga'] == 3 else -1)
    ladder = factorial(values, bill, inline=row['ga'] == 3 and item['gsu'] > 1)
    if rehearsal and row['ga'] == 2:
        native = factorial(*native_post(row, recipe, item, graph, control))
        require(native['F0'] == ladder['F0'] and native['Fp'] == ladder['Fp'], 'fallback changed native reduction')
    if rehearsal and row['ga'] == 3 and row['cell']['dtype'] == 'f32':
        conditional.rehearse(row, recipe, item, graph)
    term = frontier.price(ladder['F2'], row['tiles'], recipe['size']['CUOccupancy'], main['groups'],
                          item['gsu'], refill)
    cycles = [*values[:2], ladder['F0'], ladder['Fp'], ladder['F1'], ladder['F2'], term['total']]
    require(all(backend.valid_cost(value) for value in cycles), 'invalid endpoint')
    bill.update(refill=term, input_sha256=control['spec'], diagnostic=control['diagnostic'],
                packet_sha256=[launch['sha'] for launch in item['launches']])
    if 'refusal' not in control:
        bill['misses'] = control['misses']
    return cycles, bill


def priced(frame, images, reasons, parent, profile, rehearsal=False):
    inputs = [(row, frame['kernels'][row['uid']]['recipe'], images[row['id']]) for row in frame['rows']]
    controls = references(parent, inputs)
    graph = parse((ROOT / GRAPH).read_bytes())
    result, details = {}, []
    for row, recipe, arms in inputs:
        case = row['id']
        require(set(arms) == set(controls[case]) == {'S', 'T'}, 'strict endpoints only')
        cycles, bills = {}, {}
        for arm, item in arms.items():
            cycles[arm], bills[arm] = endpoint(row, recipe, item, graph, controls[case][arm], reasons.get(case),
                                                profile['refill_us'], rehearsal)
        delta = forecast.delta(cycles['S'], cycles['T'])
        details.append(compact(dict(case=case, arms=bills)))
        result[case] = dict(uid=row['uid'], body=row['body'], ga=row['ga'], natural=row['natural'], parts=row['parts'],
                            tiles=row['tiles'], dtype=row['cell']['dtype'], out=row['out'], novel_macro=row['novel_macro'],
                            flags={arm: data['flags'] for arm, data in controls[case].items()},
                            stock_flags={arm: data['stock_flags'] for arm, data in controls[case].items()},
                            cycles=cycles, delta_pct={EDIT: dict(edit=delta)}, comparisons={EDIT: dict(edit='ST')},
                            ops={arm: item['ops'] for arm, item in arms.items()}, packets_sha256=sha(compact(arms)),
                            native_fallback=reasons.get(case))
        refused = {arm: bill['stock_refusal'] for arm, bill in bills.items() if 'stock_refusal' in bill}
        if refused:
            require(conditional.eligible(row, recipe) and refused == conditional.REFUSAL
                    and all(len(set(values[2:])) == 1 for values in cycles.values()), 'wrong conditional ladder')
            result[case].update(stock_refusal=refused, conditional=True)
    require(len(result) == len(inputs), 'incomplete panel')
    return result, b''.join(details)


def rehearse(parent, profile):
    frame = protocol.plan('C')
    packets = verified(cohort.PACKETS, forecast_d.PARENT)
    require(sha(packets) == parent['packets_sha256'], 'wrong C packet stream')
    images = protocol.bind(frame, packets.decode('ascii'))
    frame['rows'] = [row for row in frame['rows'] if max(row['natural'], row['parts']) in frontier.PARTS]
    terms = {row['id']: {arm: images[row['id']][arm] for arm in 'ST'} for row in frame['rows']}
    result, _ = priced(frame, terms, {}, parent, profile, rehearsal=True)
    for case, item in result.items():
        frozen = parent['rows'][case]
        for arm in 'ST':
            require([item['cycles'][arm][index] for index in (0, 1, 2, 4, 5)] == frozen['cycles'][arm],
                    'C endpoint drift')
        require([item['delta_pct'][EDIT]['edit'][index] for index in (0, 1, 2, 4, 5, 7)] ==
                frozen['delta_pct'][EDIT]['edit'], 'C forecast drift')
    checks = 2 * sum(row['ga'] == 3 and row['dtype'] == 'f32' for row in result.values())
    require(checks > 0, 'no F32 controls')
    print('exposed C power-of-two contrasts', len(result), Counter(row['ga'] for row in result.values()),
          'synthetic F32 batch controls', checks)


def document(group, frame, images, proof, parent, profile):
    reasons = proof['native_fallback']
    rows, components = priced(frame, images, reasons, parent, profile)
    paths = {key: parent['graph_paths'][key] for key in (EDIT, 'F0', 'F1', 'F2')}
    paths.update(Fp='F0 with L2_MISS_BYTES per padded MFMA FLOP -> clock -> compute -> overlap -> TIME; native post')
    paths[NEW[group]] = 'F2 + ' + replay.PATH
    ops = [*parent['ops'], dict(op='cross clock and service inputs', name='Fp', structural_changes=[]), replay.OP]
    sources = {path.name: sha(path.read_bytes()) for path in (TOOLS / name for name in
               ('forecast.py', 'roster.py', 'frontier.py', 'factorial.py', 'replay.py', 'blind.sh',
                'conditional.cpp', 'conditional.py'))}
    refusals = {case: item['stock_refusal'] for case, item in rows.items() if item.get('conditional')}
    require(refusals == ({conditional.CASE: conditional.REFUSAL} if group == 'F' else {}), 'changed stock support')
    result = dict(schema='ga3-10/held/1', tranche=group, plan=proof['plan'], plan_sha256=proof['plan_sha256'],
                  peer=roster.PEER, peer_sha256=proof['peer_sha256'], packets_sha256=proof['peer_sha256']['packets.tsv'],
                  decoder=roster.DECODER, disjoint_sha256=sha(roster.PROOF.read_bytes()), components_sha256=sha(components),
                  parent=forecast_d.PARENT, parent_sha256=forecast_d.PARENT_SHA, term=roster.TERM, adapter=sources,
                  methods=methods(group), primary=primary(group), key_secondary=primary(group, True),
                  stock_refusals=refusals, strict_stock_bodies=len(rows) - len(refusals),
                  calibration_expectation=expectation(), arms={EDIT: 'ST'}, graph_paths=paths, ops=ops,
                  reference_ghz=2.1, units='100*(T-S)/S reference latency percent, positive slower; zero has no cycles',
                  fallback='Unsupported R17 helper identity/size or batch>1 retains native post (F1=F0, F2=Fp). '
                           'No f32 pressure (Fp=F0, F2=F1). No substitutions or drops. For stock_refusals only, '
                           'all nonzero methods including the stock slot are conditional on the recorded dispatch, '
                           'after the NT ranking filter with unchanged hints. Report strict stock separately.',
                  refill=profile, rows=rows)
    for key in ('stock', 'ext', 'rate', 'native', 'graph_sha256', 'constants_sha256', 'sources', 'profiles'):
        result[key] = parent[key]
    return result, components


def record(documents):
    panels = {}
    for group, (document, _) in documents.items():
        panels[group] = dict(bodies=len(document['rows']), methods=document['methods'], primary=document['primary'],
                             stock_refusals=document['stock_refusals'], strict_stock_bodies=document['strict_stock_bodies'],
                             fallback=document['fallback'],
                             key_secondary=document['key_secondary'], graph_paths=document['graph_paths'],
                             plan_sha256=document['plan_sha256'], packets_sha256=document['packets_sha256'],
                             forecast_sha256=sha(compact(document)), components_sha256=document['components_sha256'],
                             predicted_delta=str(PATHS[group].relative_to(ROOT)) + ':rows[case].delta_pct.gsu_strict.edit',
                             measured_delta=None)
    return dict(schema='ga3-10/forecast/1', regime='MI300X gfx942, 750 W, static GA3 E / GA2 F, protected S -> T',
                status='prospective joint E/F price freeze; no timings or labels; no enablement',
                nodes=['USO', 'GlobalSplitU', 'GlobalAccumulation', 'GRID_FILL', 'PARTIAL_BYTES', 'POSTGSU',
                       'L2_MISS_BYTES', 'REDUCTION_TRAFFIC', 'TIME'],
                edges=['perf:SummationSplit->GRID_FILL', 'perf:GRID_FILL->TIME', 'perf:POSTGSU->TIME',
                       'perf:GlobalAccumulation->PARTIAL_BYTES', 'perf:PARTIAL_BYTES->TIME',
                       'perf:L2_MISS_BYTES->TIME', 'perf:REDUCTION_TRAFFIC->TIME'],
                structural_changes=[], ops=documents['E'][0]['ops'], calibration_expectation=expectation(), panels=panels,
                primary='Difference of medians of absolute natural log ratio errors in each paired draw. '
                        'NumPy default_rng, registration order, 10000 draws, 95% percentile, upper < 0. '
                        'Same procedure and seed restarted for key secondary and per cell. No pooling.',
                sensitivity='Leave-one-UID-out median absolute log-ratio drift d on hash replicas. Require '
                            '|observed| > max(mirror,(100+observed)*expm1(d)); below 3% require same sign twice.',
                gate='Sign hits over resolved; resolved wins over all predicted gains. Exact cell precision >= .8 '
                     'on >=20 calls and saving strictly above 200*expm1(d) pp. Unresolved gains miss.',
                evidence=dict(term=roster.TERM, decoder=roster.DECODER, gate=roster.PEER,
                              admission=sha(roster.PROOF.read_bytes()), refill=sha(frontier.PROFILE.read_bytes())))


def admitted():
    from eval10 import panel

    proof = parse(roster.PROOF.read_bytes())
    require((proof['term'], proof['decoder'], proof['peer']) == (roster.TERM, roster.DECODER, roster.PEER),
            'wrong admission proof')
    bound = {}
    for group in ('F', 'E'):
        frame, images, hashes = roster.material(group)
        evidence = proof['panels'][group]
        require(all(value == evidence[key] for key, value in hashes.items()) and evidence['history'] == frame['history']
                and evidence['raw_packets'] == sha(compact(images)) and len(evidence['mbsk']) == (506 if group == 'E' else 0)
                and all(value == 0 for value in evidence['mbsk'].values()) and evidence['cells'] ==
                Counter(panel.category(row) for row in frame['rows']), 'admission drift')
        bound[group] = frame, images, evidence
    return bound


def preflight():
    graph = parse((ROOT / GRAPH).read_bytes())
    for group, (frame, images, evidence) in admitted().items():
        for row in frame['rows']:
            recipe = frame['kernels'][row['uid']]['recipe']
            require(conditional.eligible(row, recipe) == (row['id'] == conditional.CASE) ==
                    bool(backend.cache_hint(recipe['size'], 'A') or backend.cache_hint(recipe['size'], 'B')),
                    'different cache-hint support')
            for item in images[row['id']].values():
                cell, _ = forecast.graph_input(row, recipe, item, graph, predict.NATIVE)
                launch, _ = extensions.resolved_launch(cell, recipe)
                protected(row, recipe, item, launch['grid'])
                require(backend.arguments(recipe, cell)['problem']['batch'] == item['launches'][0]['raw'][6],
                        'wrong physical batch')
                if item['gsu'] > 1:
                    reason = roster.fallback(row, item, reduction.profiles()[3])
                    require(reason == evidence['native_fallback'].get(row['id']), 'changed service support')
        print(group, len(images), 'paired closures, no estimates')


def freeze():
    targets = [RECORD, *PATHS.values(), *COMPONENTS.values()]
    require(not any(path.exists() for path in targets), 'already published: do not reprice')
    parent, profile = model()
    bound = admitted()
    documents = {group: document(group, *data, parent, profile) for group, data in bound.items()}
    result = record(documents)
    for group, (frozen, components) in documents.items():
        publish(PATHS[group], compact(frozen), True)
        publish(COMPONENTS[group], components, True)
    publish(RECORD, encode(result), True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument('--lane', choices=('stock', 'ext'), help=argparse.SUPPRESS)
    action.add_argument('--rehearse', action='store_true')
    action.add_argument('--preflight', action='store_true')
    action.add_argument('--write', action='store_true')
    args = parser.parse_args()
    if args.lane:
        reference(args.lane)
    elif args.rehearse:
        rehearse(*model())
    elif args.preflight:
        preflight()
    else:
        freeze()
