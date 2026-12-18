#!/usr/bin/env python3
"""Usage: HIP_VISIBLE_DEVICES=-1 PYTHONPATH=tools:tools/demand:$HOME/pt-data/codex-gfx1201-10/native/py python3 -B -m gfx1201_10.predict [--write]."""

import argparse
from collections import Counter

from codex_review_library import read
from gfx1201_9.panel import LIB, json_lines, read_lines
from gfx1201_9.predict import GAP, OPS, predict
from gfx1201_10.panel import BASE, CASES, INVENTORY, MANIFEST, PRICES, RULE, SCREEN, SESSION, replicas
from graph_origami import backend, extensions
from graph_origami.evidence import GRAPH, ROOT, encode, parse, publish, require, sha, unique, verified


NATIVE = '43941be1dd518a18b62be68ca57557768a793f8b'
METHODS = ('stock', 'traffic', 'serial_l2')


def endpoint(incumbent, cell):
    api = backend.binding(NATIVE)
    spec = backend.arguments(incumbent, cell)
    args = backend.native(spec, revision=NATIVE)
    stock = api.compute_total_latency(*args)
    off = api.estimate_with_mechanisms(*args, api.mechanisms_t())
    require(backend.valid_cost(stock) and stock == off.stock_cycles == off.cycles, 'stock refusal or drift')
    stock_plan = backend.launch(cell, incumbent, api.context_t(*args))
    launch, flags = extensions.resolved_launch(cell, incumbent)
    if launch['strip_a']:
        launch['panel_gap_a_bytes'] = cell['panel_pitch']
    require(launch['panel_gap_a_bytes'] == (GAP if cell.get('layoutA') in ('StripA', 'PanelPitchA') else 0)
            and set(flags) <= {'packing_unpriced'} and launch['parts'] == 1 and launch['warm'], 'unsupported packet')
    options = extensions.options(api, launch, 'traffic')
    normal = api.estimate_with_mechanisms(*args, options)
    serial = api.estimate_with_serial_l2(*args, options)
    traffic = extensions.observations(normal, cell, 'traffic', launch)
    require(traffic == extensions.observations(serial, cell, 'traffic', launch)
            and normal.stock_cycles == serial.stock_cycles == stock
            and backend.valid_cost(normal.cycles) and backend.valid_cost(serial.cycles), 'not just composition')
    return dict(cycles=dict(stock=stock, traffic=normal.cycles, serial_l2=serial.cycles),
                input_sha256=sha(encode([spec, launch])), grid=launch['grid'], flags=flags,
                stock_flags=stock_plan['flags'],
                traffic={key: traffic[key] for key in ('l2_miss_bytes', 'dram_read_bytes', 'concentration')})


def prices():
    graph = parse(verified(GRAPH, BASE))
    inventory = parse(verified(INVENTORY, NATIVE))
    screen = parse(verified(SCREEN, NATIVE))
    proof = parse(MANIFEST.read_bytes())
    rows = read_lines(CASES)
    require(inventory['sample_sha256'] == sha(verified(CASES, NATIVE)) and not any(screen['hits'].values())
            and screen['inventory'] == sha(encode(inventory)) and [row['id'] for row in rows] == screen['cleared']
            and screen['replicas'] == replicas(rows), 'wrong registration')
    require(proof.keys() == {row['uid'] for row in rows if row['cohort'].startswith('pack')}, 'assembly scope')
    require(extensions.constants()[1] == sha(verified('graph/origami/constants-ext.json', BASE)), 'constants')
    records = {}
    for info in inventory['tables'].values():
        library = LIB / info['release']
        require(sha(library.read_bytes()) == info['release_sha256'], 'library changed')
        records.update(unique((item['index'], item) for item in read(library)['solutions']))
    return [predict(row, records[row['solution_index']], proof.get(row['uid']), graph,
                    revision=NATIVE, price=endpoint, methods=METHODS, calls=1) for row in rows]


def freeze(forecasts):
    prior = parse(verified('graph/edits/codex-gfx1201-9-freeze.json', BASE))
    proposals = Counter(row['proposal'] for row in forecasts)
    paths = [CASES, SCREEN, INVENTORY, MANIFEST, PRICES, ROOT / GRAPH,
             ROOT / 'graph/origami/constants.json', ROOT / 'graph/origami/constants-ext.json']
    return dict(session=SESSION, edit_ops=[OPS[tag] for tag in OPS if tag != 'on' and
                                          any(tag in row['arms'] for row in forecasts)] +
                ['rewire_perf(L2,lower,max->serial)'], nodes=prior['nodes'] + ['L2_SERVICE', 'LOWER_SERVICE'],
                edges=prior['edges'] + ['perf:L2_SERVICE+LOWER_SERVICE->TIME'],
                regime=dict(prior['regime'], population='264 fresh ExactLogic bodies; refuse OFF mismatch, no swaps',
                            main='240 multi-start; 24 single-start controls separate',
                            timing='one timed replay per slot; prepared A, no packing in event'),
                recovery_patterns=[dict(pattern, n=proposals[pattern['proposal']])
                                   for pattern in prior['recovery_patterns'] if proposals[pattern['proposal']]],
                predicted_delta=dict(native=NATIVE, primary='serial_l2 strict/on, active; positive means slower',
                                     path='StaggerU/mapping, A remap -> starts/reuse -> misses and phase -> '
                                          'L2 + max(MALL, DRAM) -> unchanged Origami tile overlap -> total cycles',
                                     definition='after minus before, same incumbent; score ln(after/before)',
                                     arms=['zero', *METHODS],
                                     predictions=str(PRICES.relative_to(ROOT)),
                                     strict_nonzero={method: sum(bool(row['contrasts']['strict/on']['log_ratio'][method])
                                                                 for row in forecasts) for method in METHODS}),
                protocol=dict(order='panel order, then screen.replicas in hash order, no pooling/replacement',
                              gates='packed v3 identity + exact, duplicate rows/cols, mixed and poisoned replay; '
                                    'compare every timed D with gated D; strict == remove == panel == strip',
                              abba='2*width mirrored rotations including A/A, median paired log latency per body',
                              within='max(clone sample SD, median absolute clone, each arm median mirror gap)',
                              between='per contrast median of absolute (replica log ratio minus primary log ratio); '
                                      'active only, same term for controls; absent replica sample fails closed',
                              floor='max(within, between); resolve above floor; <3% absolute change requires '
                                    'same-sign resolution also on replica. Magnitude above twice floor.',
                              score='midrank Spearman and median absolute log error on all, signs on resolved, '
                                    'zero not a hit. Primary paired median gap vs zero bootstrap 10000 seed 1217.',
                              gain='resolved wins over ALL negative predictions, unresolved not wins',
                              enable='predicted log gain > 2*between AND >=20 negative predictions for this contrast '
                                     'AND precision >=0.8. Never auto-promote from experiment.',
                              recovery='only resolved trigger/on losses. Inside floor = parity, resolved faster '
                                       'separate. Strict: resolved direct win, parity/faster, floors <=.03, '
                                       'absolute median clone <=.01. Also report cap8 vs column trigger.'),
                measured_delta=None, evidence={str(path.relative_to(ROOT)): sha(path.read_bytes()) for path in paths})


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    write = parser.parse_args().write
    forecasts = prices()
    publish(PRICES, json_lines(forecasts), write)
    record = freeze(forecasts)
    publish(RULE, encode(record), write)
    print('nonzero strict/on', record['predicted_delta']['strict_nonzero'])
    print('proposals', Counter(row['proposal'] for row in forecasts))
