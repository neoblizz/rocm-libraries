#!/usr/bin/env python3
"""Usage: codex_review_structure4.py MAG_REV [--diagnose] [--cycles] [--cut] [--compare MAG_BASE]."""

import argparse
from collections import Counter
from contextlib import contextmanager
import math
from pathlib import Path
from tempfile import TemporaryDirectory

from codex_review_corefolds import cell_of, load
from codex_review_cross4 import read
from codex_review_d0build4 import BASE, V2
from codex_review_efreeze4 import LEDGER, MODEL
from codex_review_fill4 import PLAN, PROBE, action, cell, table
from codex_review_id4 import near
from codex_review_pub4 import published
from codex_review_queue import require
from codex_review_support4 import archive


SCHEMA = 'polymorphic-tensile/graph-core-predict/1'
QUEUE = {'perf:WorkQueueStealing->QUEUE_ATOMIC', 'perf:QUEUE_ATOMIC->TIME',
         'perf:WorkQueueStealing->STEAL_BOUND', 'perf:STEAL_BOUND->TIME'}
KRING = 'perf:KRing->SCALAR_LOOP_OVERHEAD'
CALIBRATION = 'graph/constants-v2.json'


@contextmanager
def graphs(target):
    with load(target) as model, TemporaryDirectory() as folder:
        root = Path(folder)
        for path in (BASE, V2, CALIBRATION, 'graph/graph-delta.json', 'graph/streamk-graph-edit.json'):
            (root / Path(path).name).write_text(target.text(path))
        model.GRAPH_DIR = folder
        model.V1_PATH = str(root / 'param-graph.json')
        original = root / 'original.json'
        original.write_text(archive().text(BASE))
        model.build_graph(root / 'rebuild.json')
        current = model.Graph(root / 'graph-v2.json', model.V1_PATH)
        previous = model.Graph(root / 'graph-v2.json', original)
        rebuilt = model.Graph(root / 'rebuild.json', model.V1_PATH)
        yield model, model.load_constants(root / 'constants-v2.json'), current, previous, rebuilt


def invoke(model, graph, constants, base, edit):
    return model.predict(base, model.parse_edit(edit), k=constants, base_us=base.get('base_us'), graph=graph)


def row_result(model, graph, constants, row):
    base, _, refused = model.apply_edit(cell_of(row, True), model.parse_edit(row['base_edit']), graph)
    require(not refused, row['mid'])
    return base, invoke(model, graph, constants, base, row['edit'])


def verify(result, known):
    record = result['structured']
    require(record['schema'] == SCHEMA, 'prediction schema')
    terms, gaps = record['priced_terms'], record['unpriced_nodes']
    fired = [item[0] for item in result['closure'] if item[0].startswith(('clamp:', 'gate:'))]
    edges = {key for term in terms + gaps for key in term['edge_ids']} | set(fired)
    require(record['closure_edge_ids'] == fired and sorted(edges) == record['mechanism_edge_ids'] and
            edges <= known and all(term['edge_ids'] for term in terms + gaps), 'edge coverage')
    missing = result['dlog'] is None
    require(record['partial'] is (missing or bool(gaps)) and
            record['unpriced'] is (missing or (not terms and bool(gaps))), 'price flags')
    if not missing:
        total = math.fsum(term['dlog'] for term in terms)
        near(result['dlog'], total)
        near(result['delta_pct'], 100 * math.expm1(total))
    return edges


def history(model, prices, current, previous, rebuilt, rows):
    counts, dropped = Counter(), Counter()
    known = {edge['id'] for edge in current.v2['edges']}
    for row in rows:
        base, result = row_result(model, current, prices, row)
        _, old = row_result(model, previous, prices, row)
        _, updated = row_result(model, rebuilt, prices, row)
        require(result == old, ('metadata changed result', row['mid']))
        near(updated['delta_pct'], result['delta_pct'])
        edges = verify(result, known)
        counts['matched'] += 1
        if result['structured']['partial']:
            counts['partial'] += 1
        if bool(base.get('WQS')) != bool(result['edited'].get('WQS')):
            counts['toggles'] += 1
            if not QUEUE <= edges:
                dropped[row['edit_id']] += 1
        if bool(base.get('kring')) != bool(result['edited'].get('kring')):
            require(KRING in edges and result['structured']['partial'], 'unpriced KRing')
    print('ledger', dict(counts), 'queue toggles missing queue edges', dict(dropped))
    return bool(dropped)


def inverse(model, prices, graph, rows):
    known = {edge['id'] for edge in graph.v2['edges']}
    ring = next(item for item in rows if item['edit'] == 'add_node(KRing)')
    queue = next(item for item in rows if item['edit_id'] == 'ws_SQ')
    _, enable = row_result(model, graph, prices, ring)
    _, steal = row_result(model, graph, prices, queue)
    require(enable['structured']['partial'] and enable['edited']['kring'] and steal['edited']['WQS'], 'activation')
    failed = []
    for label, base, edit in [('KRing inverse', enable['edited'], 'remove_node(KRing)'),
                              ('KRing composite', enable['edited'], 'remove_node(KRing);remove_node(USO)'),
                              ('queue inverse', steal['edited'], 'remove_node(WorkQueueStealing)')]:
        result = invoke(model, graph, prices, base, edit)
        require(not result['refusals'], (label, result['refusals']))
        ids, structure = verify(result, known), result['structured']
        ring_case = label.startswith('KRing')
        require(not result['edited'].get('kring' if ring_case else 'WQS'), 'not toggled')
        valid = KRING in ids and structure['partial'] if ring_case else QUEUE <= ids
        print(label, ring['mid'] if ring_case else queue['mid'], 'price', result['delta_pct'],
              'partial', structure['partial'], 'unpriced', structure['unpriced'], 'coverage', valid)
        if not valid:
            failed.append(label)
    return failed


def split(model, target, current, rebuilt):
    key = 'm2-f16-2048x128x11008'
    base = cell(table(target, PLAN)[key], table(target, PROBE)[key])
    params = {name: item['value'] for name, item in model.PRIOR_CONSTANTS.items()} | read(target, MODEL)['p3_constants']
    edit = action(2)
    receipts = [invoke(model, graph, params, base, edit) for graph in (current, rebuilt, None)]
    saved, fresh, compiled = receipts
    for result, graph in zip(receipts[:2], (current, rebuilt), strict=True):
        verify(result, {edge['id'] for edge in graph.v2['edges']})
    near(fresh['delta_pct'], compiled['delta_pct'])
    require('perf:GRID_FILL->TIME' in fresh['structured']['mechanism_edge_ids'], 'inert control')
    print(key, 'g=2 at p3 constants, archived / rebuilt / compiled', *(row['delta_pct'] for row in receipts),
          'archived cuts', saved['cut_terms'])
    return saved['delta_pct'] != fresh['delta_pct']


def cycles(model, prices, graph, rows):
    known = {edge['id'] for edge in graph.v2['edges']}
    tests = [row for row in rows if row['edit_id'] in ('ws_SQ', 'p3_SQ')]
    require(len(tests) == 27, 'queue coverage')
    gaps, skipped, missing, residuals = [], [], Counter(), []
    for row in tests:
        original = cell_of(row, False)
        require('base_us' not in original, 'structural only')
        first = invoke(model, graph, prices, original, row['base_edit'])
        forward = invoke(model, graph, prices, first['edited'], row['edit'])
        reverse = invoke(model, graph, prices, forward['edited'], 'remove_node(WorkQueueStealing)')
        direct = invoke(model, graph, prices, original, row['base_edit'] + ';' + row['edit'])
        results = {'first': first, 'forward': forward, 'reverse': reverse, 'direct': direct}
        incomplete = []
        for label, record in results.items():
            edges = verify(record, known)
            if record['refusals'] or record['structured']['partial']:
                incomplete.append(label)
            elif label != 'first' and not QUEUE <= edges:
                missing[label] += 1
        if incomplete:
            skipped.append((row['mid'], incomplete))
            continue
        queue, stealing, undo, combined = [model._sk_key(item['edited']) for item in results.values()]
        require(queue == undo and stealing == combined and queue[:4] == stealing[:4] and
                queue[0] and queue[1] == 'queue' and not queue[4] and stealing[4], 'queue state mismatch')
        residual = max(abs(forward['dlog'] + reverse['dlog']),
                       abs(first['dlog'] + forward['dlog'] - direct['dlog']))
        residuals.append(residual)
        if not math.isfinite(residual) or residual > 1e-11:
            gaps.append((row['mid'], residual))
    print('queue cycles', len(residuals), 'max absolute dlog residual', max(residuals, default=None),
          'omitted provenance', dict(missing), 'incomplete', skipped, 'nonreciprocal', gaps)
    require(residuals and not gaps, 'structural pricing does not compose')
    return bool(missing)


def queue_cut(model, prices, graph, rows):
    edge_id = 'perf:QUEUE_ATOMIC->TIME'
    original = graph.v2['edges']
    cut = dict(graph.v2, edges=[edge for edge in original if edge['id'] != edge_id])
    require(len(cut['edges']) + 1 == len(original), 'expected a single atomic edge')
    touched, totals = Counter(), []
    for row in rows:
        if row['edit_id'] not in ('ws_SQ', 'p3_SQ'):
            continue
        base = cell_of(row, False)
        reference = invoke(model, graph, prices, base, row['base_edit'])
        queue = invoke(model, cut, prices, base, row['base_edit'])
        forward = invoke(model, cut, prices, queue['edited'], row['edit'])
        reverse = invoke(model, cut, prices, forward['edited'], 'remove_node(WorkQueueStealing)')
        direct = invoke(model, cut, prices, base, row['base_edit'] + ';' + row['edit'])
        for label, item in [('queue', queue), ('forward', forward), ('reverse', reverse), ('direct', direct)]:
            require(not item['refusals'] and not item['structured']['partial'], 'unpriced queue transition')
            require('QUEUE_ATOMIC' in item['cut_terms'], 'cut not registered')
            if 'cut_edge_ids' in item['structured']:
                near(item['structured']['cut_edge_ids'], [edge_id])
                near(item['structured']['cut_terms'], item['cut_terms'])
            if edge_id in item['structured']['mechanism_edge_ids']:
                touched[label] += 1
        near(queue['dlog'], reference['dlog'])
        near(direct['dlog'], reference['dlog'])
        near(forward['dlog'], 0.)
        near(reverse['dlog'], 0.)
        totals.append(abs(forward['delta_pct']))
    require(len(totals) == 27, 'queue support')
    print('queue cut', len(totals), 'max |incremental pp|', max(totals), 'cut ID still named', dict(touched))
    return bool(touched)


def historical_prices(target):
    with graphs(target) as (model, prices, graph, _, _):
        values = {}
        for row in target.csv(LEDGER).values():
            _, result = row_result(model, graph, prices, row)
            values[row['mid']] = (result['delta_pct'], result['dlog'], result['refusals'])
        require(len(values) == 1026, 'incomplete comparison')
        return values


def check(target, diagnose, run_cycles=False, run_cut=False):
    rows = list(target.csv(LEDGER).values())
    require(len(rows) == len({item['mid'] for item in rows}) == 1026, 'ledger')
    with graphs(target) as settings:
        model, prices, current, _, rebuilt = settings
        missing = history(*settings, rows)
        failed = inverse(model, prices, current, rows)
        stale = split(model, target, current, rebuilt)
        broken = run_cycles and cycles(model, prices, current, rows)
        removed = run_cut and queue_cut(model, prices, current, rows)
        require(diagnose or not (missing or failed or stale or broken or removed), 'incomplete receipt coverage')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('graph')
    parser.add_argument('--diagnose', action='store_true')
    parser.add_argument('--cycles', action='store_true', help='also check structural queue inverse and direct path prices')
    parser.add_argument('--cut', action='store_true', help='remove only the atomic edge to TIME')
    parser.add_argument('--compare', metavar='MAG_BASE', help='also compare all historical prices before the repair')
    options = parser.parse_args()
    current = published('graph-mag-2', options.graph)
    check(current, options.diagnose, options.cycles, options.cut)
    if options.compare:
        previous = published('graph-mag-2', options.compare)
        require(current.text(LEDGER) == previous.text(LEDGER), 'ledger changed')
        require(current.text(CALIBRATION) == previous.text(CALIBRATION), 'calibration changed')
        require(historical_prices(previous) == historical_prices(current), 'numeric price or refusal changed')
        print('all 1026 historical prices and refusals unchanged since', previous.rev[:11])
