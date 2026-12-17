#!/usr/bin/env python3
"""Usage: PYTHONPATH=C_PEER_TOOLS:tools:RATE/py python3 -B -m busyrate9.forecast_c [--write]. CPU only."""

import argparse
from collections import Counter
import os
from pathlib import Path
import subprocess
import sys

from busyrate9 import cohort, held, predict, reduction
from busyrate9.acquire import OUT
from busyrate9.predict import compact
from busyrate9.score import EDITS, NODES, PATH
from graph_origami import extensions
from graph_origami.evidence import GRAPH, ROOT, encode, parse, publish, require, sha
from perfwave9 import forecast, worker
from splitx.forecast import runtime


HELD = OUT / 'held-c.json'
DETAILS = OUT / 'c-components.jsonl'
EDIT = EDITS / 'codex-busyrate9-c-forecast.json'
METHODS = ['stock', 'ext', 'F0', 'F1', 'F2', 'zero']
PRIMARY = dict(edit='gsu_strict', contrast='edit', arms='ST', metric='median absolute log-ratio error',
               method='F2', comparator='F0', inference=dict(seed=9315, draws=10000),
               rule='paired plan-order body bootstrap percentile 95% CI upper(F2 minus F0) < 0',
               population='all valid C primary pairs once, no sign, floor, replicate or novelty selection',
               secondary=['F1-F0 service', 'F2-F1 intensity', 'F2-ext', 'F2-stock', 'F2-zero', 'AG',
                          'by GA and direction', 'novel macro', 'same-GPU repeat sensitivity'])
OPS = [held.EDGE,
       dict(op='replace performance weights', name='F1', structural_changes=[],
            GA2='credit the native post; add fresh synthetic PostGSU; impose independent write floor on paid epilogue',
            GA3='credit only inline tree; add one handoff, finalist partial reads/adds and final D if not in base'),
       dict(op='rewire clock input', name='F2', structural_changes=[],
            intensity='512 * warm L2 miss bytes / padded matrix FLOPs; f16 or bf16 only, f32 retains F1',
            cost='four profiles, no kernel or workspace changes; interpolate GHz in pressure then grid fill')]
C_PATH = dict(F0='GRID_FILL -> compute_clock_ghz -> compute -> overlap -> TIME',
              F1='F0 + GA and GSU -> partial store / reducer topology -> service replacement -> TIME',
              F2='F1 with L2_MISS_BYTES per padded MFMA FLOP -> clock profile -> compute -> overlap -> TIME')


def independent(lane, data=None):
    modules = Path(forecast.__file__).resolve().parents[1]
    build = forecast.PREVIOUS / lane
    env = dict(os.environ, PYTHONPATH=f'{modules}:tools:{build}/py', HIP_VISIBLE_DEVICES='-1')
    return parse(subprocess.check_output([sys.executable, '-B', '-m', 'busyrate9.forecast_c', '--lane', lane],
                                         cwd=ROOT, env=env, input=compact(data)))


def load():
    frame, prices, jobs, hashes = cohort.roster()
    proof = parse(cohort.PROOF.read_bytes())
    require(proof['sources'] == hashes and proof['history'] == frame['history']
            and proof['packets_sha256'] == prices['packets_sha256']
            and all(item == dict(unique=512, overlap=0) for item in proof['identity'].values())
            and proof['mbsk'] == {row['id']: 0 for row in frame['rows'] if row['ga'] == 3}, 'exposure or logic drift')
    images = cohort.bind(frame, prices, jobs, cohort.PACKETS.read_bytes())
    graph = (ROOT / GRAPH).read_bytes()
    require(prices['graph_sha256'] == sha(graph) and prices['constants_sha256'] == extensions.constants()[1],
            'changed graph or constants')
    return frame, prices, jobs, hashes, proof, images, parse(graph)


def endpoint(row, recipe, item, graph, control, prior, mbsk):
    cell = forecast.graph_input(row, recipe, item, graph, predict.NATIVE)[0]
    require(cell['GA'] == row['ga'] == recipe['size']['globalAccumulation'] and row['arch'] == 'gfx942'
            and cell['batch'] == 1 and cell['GSU'] == item['gsu'] and cell['dtype'] == row['cell']['dtype']
            and ((cell['dtype'] == 'f32' and recipe['size']['matrixInstruction'] == [16, 16, 8, 1])
                 or (cell['dtype'] in ('f16', 'bf16') and recipe['size']['matrixInstruction'] == [16, 16, 16, 1])),
            'unresolved matrix work')
    prices, diagnostics = reduction.price(row, cell, recipe, item, control, prior, mbsk)
    rate, service, mixed = prices[2:]
    if item['gsu'] == 1:
        require(rate == service, 'service on unsplit')
    if cell['dtype'] == 'f32':
        require(service == mixed and diagnostics['pressure'] is None, 'unsupported F32 intensity')
    return prices, diagnostics


def predict_c(lane):
    frame, prices, jobs, hashes, proof, images, graph = load()
    if lane:
        return held.reference(lane, frame, images, graph, prices)
    controls = independent('ext', independent('stock'))
    rows, details = {}, []
    for row in frame['rows']:
        case = row['id']
        recipe = frame['kernels'][row['uid']]['recipe']
        prior = prices['rows'][case]
        cycles, bills = {}, {}
        terms = held.logical(images[case])
        for arm, item in terms.items():
            cycles[arm], bills[arm] = endpoint(row, recipe, item, graph, controls[case][arm], prior['cycles'][arm],
                                                proof['mbsk'].get(case, -1))
        for alias, source in (('X', 'S'), ('Y', 'R')):
            if alias in terms:
                require(cycles[alias] == cycles[source] and bills[alias] == bills[source], 'same packet, different cost')
                del bills[alias]
        changes = {key: forecast.contrast(cycles, *arms) for key, arms in held.LOGICAL.items()}
        for name, contrasts in changes.items():
            for key, values in contrasts.items():
                require([values[index] for index in (0, 1, 5)] == prior['delta_pct'][name][key], 'comparator delta')
        details.append(compact(dict(case=case, arms=bills)))
        rows[case] = dict(uid=row['uid'], body=row['body'], ga=row['ga'], natural=row['natural'], parts=row['parts'],
                          tiles=row['tiles'], dtype=row['cell']['dtype'], out=row['out'], novel_macro=row['novel_macro'],
                          flags=prior['flags'], cycles=cycles, delta_pct=changes, comparisons=jobs['jobs'][case]['pairs'],
                          ops={arm: item['ops'] for arm, item in terms.items()}, packets_sha256=sha(compact(images[case])))
    components = b''.join(details)
    sources = ['tools/busyrate9/' + name + '.py' for name in
               ('cohort', 'forecast_c', 'held', 'neighbors', 'post', 'predict', 'reduction', 'score', 'traffic')]
    sources += ['tools/graph_core.py', 'tools/graph_origami/backend.py', 'tools/graph_origami/extensions.py',
                'tools/busyrate9/reduction.cpp', 'tools/split8/score.py', 'tools/splitx/score.py']
    result = dict(schema='busyrate9/held-c/1', peer=cohort.SNAPSHOT, plan=cohort.PLAN, tranche='C', primary=PRIMARY,
                  peer_sha256=hashes, packets_sha256=prices['packets_sha256'], disjoint_sha256=sha(cohort.PROOF.read_bytes()),
                  sources={name: sha((ROOT / name).read_bytes()) for name in sources}, components_sha256=sha(components),
                  stock=prices['stock'], ext=prices['native'], rate=runtime(predict.NATIVE), native=reduction.native()[1],
                  graph_sha256=prices['graph_sha256'], constants_sha256=prices['constants_sha256'],
                  profiles={path.name: value for path, value in reduction.TABLES.items()}, reference_ghz=2.1,
                  units='latency: 100 * (after - before) / before, positive slower; cycles omit zero predictor',
                  graph_paths=dict(prices['graph_paths'], **C_PATH), ops=OPS, arms=held.LOGICAL, methods=METHODS, rows=rows)
    worker.validate_peer('C', dict(forecast_sha256=sha(compact(result))), compact(result), frame)
    return result, components


def record(result):
    return dict(schema='busyrate9/edit/1', status='prospective nested ablations; not an enable rule',
                regime='gfx942, static incumbent, 750W, held-out C: 512 unique bodies, four balanced GA/direction cells',
                nodes=NODES + ['WorkGroupMapping', 'GlobalAccumulation', 'PARTIAL_BYTES', 'POSTGSU', 'L2_MISS_BYTES'],
                edges=PATH + ['perf:GlobalAccumulation->PARTIAL_BYTES', 'perf:PARTIAL_BYTES->TIME',
                              'perf:POSTGSU->TIME', 'perf:L2_MISS_BYTES->TIME'], ops=OPS, paths=result['graph_paths'],
                methods=METHODS, primary=PRIMARY, predicted_delta='held-c.json:rows[case].delta_pct[edit][contrast]',
                measured_delta=None, units=result['units'], evidence=dict(held=sha(compact(result)),
                details=result['components_sha256'], profiles=result['profiles'], plan=cohort.DIGEST))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--lane', choices=('stock', 'ext'), help=argparse.SUPPRESS)
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    result = predict_c(args.lane)
    if args.lane:
        sys.stdout.buffer.write(compact(result))
    else:
        document, components = result
        publish(HELD, compact(document), args.write)
        publish(DETAILS, components, args.write)
        publish(EDIT, encode(record(document)), args.write)
        print(len(document['rows']), 'profiles', Counter(row['dtype'] for row in document['rows'].values()))
