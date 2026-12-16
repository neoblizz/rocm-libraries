#!/usr/bin/env python3
"""Usage: python3 tools/codex_graph2_freeze.py [--check] (CPU only; no scoring).

Bind an off-menu service estimate to a read-only snapshot of historical
launch descriptors. Never pass experiment identity or measured time to predict.
"""

import argparse
import csv
import hashlib
import io
import json
from collections import Counter
from dataclasses import asdict, dataclass

from codex_graph2 import IDENTIFY, PRIOR, predict, probe_predictions
from codex_graph_evidence import ROOT, Regime, check, publish, table


BASE = '6b6fb711d5e985ab14e7c54e0b82518558bfdc0a'
OUT = ROOT / 'graph/codex-2'
SOURCES = {
    'graph/codex/measurements.csv': 'ffa844cb8fd661507afa745279dd591fe25028f2b1e242da65bad4a91ee2398d',
    'graph/codex/p3-replay.csv': 'b114ece36902ce2dfba718738b3b851bc152bb6ba649d27548dd6dd6392ef939',
    'graph/measurements.csv': '29ce0ee56410c112a1d93adf4d3224b53035b1907f555d8dc23c0f85ef82cb85',
    'data/feature_enable_p3_frozen_gfx942.csv': '1b196af47b2c7886d39a9fbf9272b2e2a40937d3f4d1064fd166395ddeb40026',
    'data/feature_enable_p3_frozen_gfx950.csv': '8ac957414a88f084bb64d50b1ef9480145f488ff829d8dc29648a4b0c5499a16',
    'data/codex_ws_plan.json': '6cf10654b7e4cb19cb1e05269f85ea89f9c1525d14dd133b7eeeddd1ebbbf605',
    'data/codex_ws_slots.csv': '25f16a1f498e0a89db05c4853fc987931adbc33b39129ba2ea1c3cbf9b91b437',
    'tools/codex_graph_model.py': '963f8cda6f77f785bc0d9e00ab70bbf334b0a502c2d42f427df4040d44e952f3',
    'tools/codex_graph_evidence.py': '96e40317a9b9cd52a661099708f2f9908599723a483c5a4e1d87813e81a52cb5',
}
LEDGERS = {'predecessor': 'graph/codex/measurements.csv', 'transfer': 'graph/codex/p3-replay.csv'}


def digest(payload):
    return hashlib.sha256(payload).hexdigest()


def snapshot(path):
    check(path in SOURCES, 'unknown snapshot')
    payload = (ROOT / path).read_bytes()
    check(digest(payload) == SOURCES[path], 'base snapshot drift: ' + path)
    return payload


def records(payload):
    stream = io.StringIO(payload.decode(), newline='')
    reader = csv.reader(stream, strict=True)
    fields = next(reader)
    check(fields and all(fields) and len(fields) == len(set(fields)), 'bad header')
    for values in reader:
        check(len(values) == len(fields), 'wrong row arity')
        yield reader.line_num, dict(zip(fields, values))


def check_disjoint(shapes):
    reserved = {(cell.rows, cell.cols, cell.depth) for cell, _ in IDENTIFY.values()}
    check(len(reserved) == len(IDENTIFY) and not reserved.intersection(shapes), 'identification leakage')


@dataclass(frozen=True)
class Point:
    frame: str
    line: int
    key: str
    family: str
    scope: str
    pin: int
    geometry: Regime
    action: str
    parts: int


def decode(row):
    values = {name: row[name] for name in ('mt', 'dtype', 'layout', 'arch')}
    values.update({name: int(row[name]) for name in ('rows', 'cols', 'depth', 'cu', 'batch', 'stagger',
                                                     'mapping', 'shift', 'gsu', 'grid', 'ws_bytes')})
    check(row['auto_gsu'] in ('True', 'False'), 'wrong auto-GSU type')
    return Regime(**values, auto_gsu=row['auto_gsu'] == 'True')


def dynamic_parts(row, cell, dynamic, work):
    if row['edit'] not in ('queue', 'steal', 'steal_increment'):
        return 1
    if row['study'] == 'ws':
        arms = work[row['cell']]['arms']
        check(arms['Q']['grid'] == arms['S']['grid'] == cell.grid and
              arms['Q']['parts'] == arms['S']['parts'], 'different queue plans')
        return arms['Q']['parts']
    plan = dynamic[cell.arch, row['cell']]
    check((plan['solution'], int(plan['tiles']), int(plan['iters'])) == (row['pin'], cell.tiles, cell.iters),
          'P3 queue binding')
    check(plan['sk4_dyn_grid'] == plan['sk4_ws_dyn_grid'] == str(cell.grid), 'wrong P3 grid')
    check(plan['sk4_dyn_items'] == plan['sk4_ws_dyn_items'], 'different queue decomposition')
    parts, remainder = divmod(int(plan['sk4_dyn_items']), cell.tiles)
    check(not remainder and parts >= 1, 'partial P3 decomposition')
    return parts


def worker_slots(work):
    counts, indices = Counter(), {}
    for _, slot in records(snapshot('data/codex_ws_slots.csv')):
        cell, arm = slot['cell'], slot['arm']
        contract = work[cell]['arms'][arm]
        index = int(slot['index'])
        check(index >= 0 and indices.setdefault((cell, arm), index) == index, 'inconsistent WS index')
        check(slot['uid'] and all(slot[key] == str(contract[key]) for key in ('uid', 'grid', 'items', 'workspace')),
              'WS identity or launch mismatch')
        counts[cell, arm, slot['phase'], int(slot['block'])] += 1
    expected = Counter({(cell, arm, 'time', block): 2 for cell in work for arm in 'AQS' for block in range(6)})
    expected.update((cell, arm, 'verify', -1) for cell in work for arm in 'AQS')
    expected.update((cell, 'S', 'witness', -1) for cell in work)
    check(counts == expected and len(set(indices.values())) == 12, 'incomplete WS panel')


def population():
    snapshot('tools/codex_graph_model.py')
    snapshot('tools/codex_graph_evidence.py')
    work = json.loads(snapshot('data/codex_ws_plan.json'))
    worker_slots(work)
    dynamic = {(arch, row['cell']): row for arch in ('gfx942', 'gfx950')
               for _, row in records(snapshot(f'data/feature_enable_p3_frozen_{arch}.csv'))}
    shapes = {tuple(int(row[key]) for key in ('M', 'N', 'K'))
              for _, row in records(snapshot('graph/measurements.csv'))}
    points = []
    for frame, path in LEDGERS.items():
        for line, row in records(snapshot(path)):
            shapes.add(tuple(int(row[key]) for key in ('rows', 'cols', 'depth')))
            if row['scope'] != 'test':
                continue
            cell = decode(row)
            key = '/'.join(row[name] for name in ('study', 'cell', 'edit'))
            parts = dynamic_parts(row, cell, dynamic, work)
            check(row['pin'] and row['source'] and row['geometry'], 'unbound historical observation')
            if row['case'] == 'stream':
                observed = work[row['cell']]['arms']['Q']['grid'] if row['study'] == 'ws' else row['realized_grid']
                check(int(observed) == cell.grid and row['count'] == '6', 'grid/repeat mismatch')
                check((row['reference'] == 'queue') == (row['edit'] == 'steal_increment'), 'wrong denominator')
            scope = 'legacy-heuristic' if row['pin'] == '-1' else 'indexed'
            points.append(Point(frame, line, key, row['case'], scope, int(row['pin']), cell, row['edit'], parts))
    check_disjoint(shapes)
    check(len(points) == len({point.key for point in points}), 'duplicate launch')
    check(Counter(point.frame for point in points) == dict(predecessor=720, transfer=89), 'changed cohort')
    return points


def forecasts(services):
    for point in population():
        price = predict(point.geometry, point.action, services, point.parts)
        yield dict(frame=point.frame, line=point.line, key=point.key, family=point.family,
                   scope=point.scope, pin=point.pin, parts=point.parts, path=price.path,
                   lower_pct=100 * (price.lower - 1), upper_pct=100 * (price.upper - 1), predicted_pct=price.pct)


def freeze(services, name, verify):
    check(name in ('prior', 'identified'), 'unknown freeze')
    rows = list(forecasts(services))
    content = table(rows)
    manifest = dict(base=BASE, model='tools/codex_graph2.py', sources=SOURCES, services=asdict(services),
                    model_sha256=digest((ROOT / 'tools/codex_graph2.py').read_bytes()),
                    predictions_sha256=digest(content.encode()), ledgers=LEDGERS, n=len(rows),
                    pre_measurement=probe_predictions())
    publish(OUT / f'{name}.csv', content, verify)
    publish(OUT / f'{name}.json', json.dumps(manifest, indent=2) + '\n', verify)
    print(name, len(rows), manifest['predictions_sha256'])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    freeze(PRIOR, 'prior', parser.parse_args().check)
