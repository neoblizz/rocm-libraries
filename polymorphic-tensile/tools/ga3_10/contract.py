#!/usr/bin/env python3
"""Usage: HIP_VISIBLE_DEVICES=-1 PYTHONPATH=tools:$HOME/pt-data/codex-busyrate9/native/py python3 -B -m ga3_10.contract [--write]."""

import argparse
import math

from busyrate9 import p20_bills, predict, reduction
from ga3_10.frame import DATA, OUT, PARTS, PIN, TOOLS, exposed
from ga3_10.observer import MANIFEST
from graph_origami.evidence import GRAPH, ROOT, encode, parse, publish, require, sha, unique, verified
from perfwave9 import inline, worker
from perfwave9.panel import compact
from splitx.forecast import runtime


FROZEN = ROOT / 'graph/edits/codex-ga3-10-attribution.json'
JOBS = OUT / 'attribution-jobs.json'
PRICES = OUT / 'attribution-prices.jsonl'
METHODS = ('F0', 'F1', 'F2')


def references(rows):
    prices = parse(verified(inline.PRICES, PIN))
    model = parse(verified(ROOT / 'graph/busyrate9/held-c.json', '1d39f7aea2a'))
    require(runtime(predict.NATIVE) == prices['F0'] == model['rate'] and reduction.native()[1] == model['native']
            and sha((ROOT / GRAPH).read_bytes()) == prices['graph_sha256'] == model['graph_sha256'], 'changed model')
    previous = unique((item['case'], item) for item in map(parse, verified(p20_bills.BILLS, '917600935d9').splitlines()))
    graph = parse((ROOT / GRAPH).read_bytes())
    for case, (row, kernel, arms, _) in rows.items():
        points = {}
        for side, image in arms.items():
            control = prices['rows'][case]['cycles'][side]
            cycles, diagnostics = p20_bills.component(row, kernel['recipe'], image, graph, control)
            require(previous[case]['cycles'][side] == cycles[2:], 'not the prior exposed prices')
            bill = diagnostics['f2']
            paid = bill.get('epilogue', 0) - bill.get('old', 0)
            parts = image['gsu']
            points[parts] = dict(cycles=dict(zip(METHODS, cycles[2:], strict=True)),
                                 packet=image['launches'][0]['sha'], clock=bill['clock'],
                                 pre_service_us=(bill['total'] - bill.get('new', 0)) / 2100,
                                 epilogue_us=paid / 2100 if parts > 1 else None,
                                 service_us={key: bill.get(key, 0) / 2100 for key in
                                             ('new', 'sync', 'reads', 'adds', 'final_store')})
        require(tuple(points) == PARTS, 'wrong order')
        for point in points.values():
            point['delta_pct'] = {name: 100 * (cost / points[1]['cycles'][name] - 1)
                                  for name, cost in point['cycles'].items()}
        yield compact(dict(case=case, uid=row['uid'], body=row['body'], natural=row['natural'], arms=points))


def selection(rows, manifest):
    pilots = {min(case for case, (row, *_) in rows.items() if row['release'] == release)
              for release in {row['release'] for row, *_ in rows.values()}}
    pilots.update(('pw9-01c88876abdc5dc9', 'pw9-023028ad28d67534'))
    pilots.update(case for case, (_, kernel, *_) in rows.items()
                  if kernel['threads'] == 128 or manifest[case]['sgprs'] == 92)
    pilots.add(min(case for case in rows if 'fast' in manifest[case]['sites']))
    replicas = []
    for natural_one in (True, False):
        group = [case for case, (row, *_) in rows.items() if (row['natural'] == 1) == natural_one]
        ordered = sorted(group, key=lambda case: sha(('ga3-10:' + rows[case][0]['uid']).encode('ascii')))
        replicas.extend(ordered[:math.ceil(len(group) / 10)])
    return sorted(pilots), sorted(replicas)


def freeze(write):
    rows, build = exposed()
    copies = parse(MANIFEST.read_bytes())
    require(copies.keys() == rows.keys() and all(copies[case]['body'] == row['body'] and
            copies[case]['copy'] == worker.digest(DATA / 'copies' / (case + '.hsaco'))
            for case, (row, *_) in rows.items()), 'observer drift')
    pilots, replicas = selection(rows, copies)
    jobs = {case: dict(job, tiles=row['tiles'], width=kernel['threads'], uid=row['uid'], natural=row['natural'])
            for case, (row, kernel, _, job) in rows.items()}
    build_copy = dict(zip(('probe.cpp', 'probe', 'runtime', 'observe.hpp'),
                          (DATA / 'build2.log').read_text().splitlines(), strict=True))
    require(build_copy['probe.cpp'] == worker.digest(DATA / 'v2/probe.cpp') and build_copy['runtime'] == build['hip']
            and build_copy['observe.hpp'] == worker.digest(TOOLS / 'observe.hpp'), 'unknown build')
    publish(JOBS, compact(dict(jobs=jobs, build=build, observer=build_copy)), write and not JOBS.exists())
    publish(PRICES, b''.join(references(rows)), write and not PRICES.exists())
    paths = [worker.PTQ, worker.POOL, ROOT / 'tools/perfwave9/worker.py', ROOT / 'tools/graph_origami/evidence.py',
             JOBS, PRICES, MANIFEST, *(TOOLS / filename for filename in ('frame.py', 'extract.py', 'observer.py',
             'build.sh', 'observe.hpp', 'observe.patch', 'contract.py', 'capture.py'))]
    descriptor = dict(schema='ga3-10/attribution/1', status='prospective calibration; no enablement or E prices',
        regime='P20 GA3 only, 528 exposed common-support UIDs, USO1, 1->2/4/8; 750 W MI300X',
        nodes=['GlobalAccumulation', 'GlobalSplitU', 'GRID_FILL', 'PARTIAL_BYTES', 'REDUCTION_TRAFFIC', 'TIME'],
        edges=['perf:SummationSplit->GRID_FILL', 'perf:GRID_FILL->TIME', 'perf:GlobalAccumulation->PARTIAL_BYTES',
               'perf:PARTIAL_BYTES->TIME', 'perf:REDUCTION_TRAFFIC->TIME'],
        ops=['set g on same body; follow serialized grid, protected mode, workspace and inline reduction',
             'observe stage boundaries in a measurement-only copy; never a dispatch option'], structural_changes=[],
        graph_path='g -> tiles*g, K per part -> compute/overlap + GA3 write -> sync -> winner reads/adds -> D -> TIME',
        predicted_delta='graph/ga3-10/attribution-prices.jsonl:arms[g].delta_pct vs 1, positive slower',
        prediction='F2 sync is fixed per output round. Hypothesis: 8 minus 4 grows beyond that proxy on real waves. '
                   'Contrast partial readiness, handoff, read/add, output and main separately. No synthetic charge.',
        measured_delta=None, evidence=dict(p20=PIN, packets=build['packets_sha256'], rate=predict.NATIVE),
        profile=dict(method='stochastic', interval_cycles=8192, gates=8, extra=24, trace='kernel dispatch ID + grid',
                     regions='observers.json:regions, half-open byte offsets relative to the hash-checked entry; '
                             'loop is inside main and fast is an alternate direct exit. Count samples, not wall time.'),
        timer=dict(gates='two poison replays of both original and copy for exact, identical rows/columns and general; '
                         'all elements vs original; reject on nonfinite, zero witness, changed packet or mismatch',
                   visits='all four g in the same process and GPU, rotating palindrome, 8 blocks, 4 warm + 16 hot '
                          'per original and copy per visit, alternating order; one separate clocked copy per visit',
                   units='s_memrealtime low 32, modular per wave; wall clock from device. Observe inflation, not speedup.',
                   boundaries=['common entry', 'post-summation GSU check or fast direct', 'pre-sync role decision',
                               'post partial-store fence', 'winner reducer entry', 'reduction end or direct output',
                               'drained wave exit', 'wave synchronizer byte offset'],
                   cost='prefix, setup, writer to fence, election or fixed wait, reducer, output; per-wave medians '
                        'and same-key last-ready to winner. Distinguish on-wave and whole dispatch; do not sum overlapping waves.',
                   refusal='one invalid clock vector rejects that capture, no replacement or outlier trimming; report counts'),
        floor='Fresh same-GPU process after primary barrier, first ceil(10%) per natural-one/split by SHA256(ga3-10:UID). '
              'Larger of mirrored gap and other-UID median log drift; below 3% require same sign resolved twice. Never pool.',
        pilots=pilots, replicas=replicas, pilot_use='instrument validation only, not stage calibration',
        assignment=[0, 1, 2, 3, 4, 5], cutoff='2026-12-17T17:40:00-08:00',
        staged={str(path.relative_to(ROOT)): worker.digest(path) for path in paths})
    publish(FROZEN, encode(descriptor), write)
    print('exposed bodies', len(rows), 'pilot', len(pilots), 'repeat', len(replicas))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    freeze(parser.parse_args().write)
