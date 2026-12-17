#!/usr/bin/env python3
"""Usage: python3 tools/codex_mech_bridge.py [--check]  # graph-core closure and keyed comparison plan."""

import argparse
from dataclasses import asdict, replace
from functools import cache
from hashlib import sha256
import json
from math import isclose
from pathlib import Path
import tempfile

from codex_mech import Services, require
from codex_mech_forecast import forecast
from codex_mech_graph import BASE, OUT, publish, source
from codex_mech_replay import exact, index, pinned, table
from codex_mech_score import FREEZE
from codex_mech_sensitivity import SCORE, scored
import graph_core as core


DIAGNOSTIC = '729b8a9d9a1f6b07bfd55a5b5e96f12fbd832f1c'
IDLE = 'perf:IDLE_SERVICE->TIME'
UNIT = 'perf:PARTIAL_TILE_FIXUP->EXPOSED_SPAN'
UNPRICED = {'perf:PARTIAL_TILE_FIXUP->PARTIAL_PANEL_SERVICE', 'perf:PARTIAL_PANEL_SERVICE->EXPOSED_SPAN'}


def merge(doc, overlay):
    before = index(doc['edges'], 'id')
    deleted = set(overlay['replaces'])
    require(deleted <= before.keys() and len(deleted) == len(overlay['replaces']), 'invalid replacements')
    doc['nodes'].extend(overlay['nodes'])
    doc['edges'] = [edge for name, edge in before.items() if name not in deleted] + overlay['edges']
    index(doc['nodes'], 'id')
    index(doc['edges'], 'id')
    for edge in overlay['edges']:
        require(core._external(core._internal(edge)) == edge, 'schema round trip')
        if edge['type'] == 'perf':
            require(edge['confidence'] in ('high', 'medium', 'low', 'unrated') and edge['provenance']
                    and edge['regime'] and edge['magnitude']['form'] and edge['sign'] in ('+', '-', '+/-', '0'),
                    'incomplete graph price')


def document(guard, cut):
    graph = json.loads(source('graph/graph-v2.json'))
    frozen = json.loads(pinned('graph/edits/codex-mech-frozen.json', FREEZE))
    merge(graph, frozen['overlay'])
    if guard:
        merge(graph, json.loads(pinned('graph/edits/codex-mech-guard.json', DIAGNOSTIC))['overlay'])
    if cut:
        graph['edges'] = [edge for edge in graph['edges'] if edge['id'] != IDLE]
    return graph


def projection(guard=False, cut=False):
    graph = document(guard, cut)
    with tempfile.TemporaryDirectory() as directory:
        primary = Path(directory) / 'graph-v2.json'
        legacy = Path(directory) / 'param-graph.json'
        primary.write_text(json.dumps(graph, allow_nan=False))
        legacy.write_bytes(source('graph/param-graph.json'))
        result = core.Graph(primary, legacy)
    for edge in result.v2['edges']:
        require(edge['src'] in result.nodes and edge['dst'] in result.nodes, 'unresolved endpoint')
    return result


def fingerprint(value):
    return sha256(json.dumps(value, sort_keys=True, allow_nan=False).encode()).digest()


@cache
def seals():
    """Only these pinned trials, services and normalized graph views are implemented by price()."""
    trials = frozenset(fingerprint(row) for row in scored().values())
    params = json.loads(pinned('graph/edits/codex-mech-frozen.json', FREEZE))['constants']
    views = set()
    for guard in (False, True):
        for cut in (False, True):
            view = document(guard, cut)
            view['edges'] = [core._internal(edge) for edge in view['edges']]
            views.add(fingerprint(view))
    return trials, fingerprint(params), frozenset(views)


def closure(graph, row):
    tile, regime = row['tile'], row['regime']
    cell = dict(arch=row['arch'], dtype=regime['dtype'], M=tile['rows'], N=tile['cols'], K=tile['depth'],
                MT0=tile['height'], MT1=tile['width'], DU=tile['step'], batch=1, TPS='DP', GSU=1, GA=2)
    if row['route'] == 'split':
        cell.update(SU=32, shift=1, mapping=0)
    base, _, blocked = core.apply_edit(cell, core.parse_edit(row['base_edit']), graph)
    edited, _, refused = core.apply_edit(cell, core.parse_edit(row['edit']), graph)
    require(not blocked and not refused, 'canonical gate refused edit')
    require(all(cell[key] == edited[key] for key in ('M', 'N', 'K', 'MT0', 'MT1', 'DU')), 'kernel changed')
    if row['route'] == 'split':
        require((edited['uso'], edited['SU'], edited['mapping'], edited['shift'], edited['GA']) == (1, 0, 0, 0, 2)
                and edited['GSU'] == regime['g'] and edited['GSUC'] == int(regime['GSUC'])
                and base['SU'] == (0 if row['reference'] == 'clamp' else 32) and base['GSU'] == 1,
                'split closure mismatch')
    else:
        require((edited['TPS'], edited['WA'], edited['GSU_inc'], edited['GSU'], edited['GA'])
                == ('SK', 'static', 1, 1, 'PartialsBuffer') and base['TPS'] == 'DP', 'stream closure mismatch')


def price(graph, row, params):
    """Sealed replay, not a generic predictor. Unknown evidence or edge semantics must not be priced."""
    trials, constants, views = seals()
    require(fingerprint(row) in trials, 'unverified trial binding')
    require(fingerprint(graph.v2) in views, 'invalid partial-service replacement or changed graph definition')
    require(type(params) is Services and fingerprint(asdict(params)) == constants, 'unverified service parameters')
    closure(graph, row)
    inputs = {key: row[key] for key in ('key', 'cohort', 'arm', 'reference', 'arch', 'kernel', 'tile',
                                       'regime', 'edit', 'base_edit')}
    edges = index(graph.v2['edges'], 'id')
    required = forecast(inputs, params)
    require(required['paths'] == row['paths'] and required['route'] == row['route'], 'incorrect route')
    missing = set(required['paths']) - edges.keys()
    if missing == {IDLE} and row['route'] == 'split':
        params = replace(params, rdna_private=0)
    elif missing == {UNIT} and row['route'] == 'stream':
        require(UNPRICED <= edges.keys() and all(edges[key]['magnitude']['form'] == 'unpriced' for key in UNPRICED),
                'invalid partial-service replacement')
        if required['details']['transfers']:
            return None
    else:
        require(not missing, 'incomplete graph path')
    return forecast(inputs, params)['pred_pct']


def links(rows):
    catalogue = index(table('graph/measurements.csv'), 'mid')
    by_source = index([item for item in catalogue.values() if item['arch'] == 'gfx942'
                       and item['edit_id'] == 'p3_sk3'], 'source')
    result = {}
    for key, row in rows.items():
        if row['cohort'] != 'p3':
            continue
        ref = by_source['; '.join(reversed(row['evidence']))]
        tile, regime = row['tile'], row['regime']
        exact(ref, case='streamk', selection='pinned', arch='gfx942', solution=regime['logic_solution'],
              transA=regime['layout'][0], transB=regime['layout'][1], MT0=tile['height'], MT1=tile['width'],
              M=tile['rows'], N=tile['cols'], K=tile['depth'], DU=tile['step'], batch=1, valid='yes',
              base_edit='', edit=row['edit'], base_ref='incumbent', GSU_inc=1, n=12)
        require(ref['exclude'].startswith('held-out only') and float(ref['base_us']) == regime['anchor_us']
                and isclose(float(ref['meas_pct']), row['measured_pct'], abs_tol=1e-9), 'unmatched P3 contrast')
        result[key] = dict(mid=ref['mid'], source=ref['citation'], only='historical test, never fit')
    require(len(result) == len({entry['mid'] for entry in result.values()}) == 7, 'missing or duplicate P3 MID')
    return result


def check():
    rows = scored()
    params = Services(**json.loads(pinned('graph/edits/codex-mech-heldout.json', SCORE))['constants'])
    ordinary, without_idle, guarded = projection(), projection(cut=True), projection(guard=True)
    require({'IDLE_SERVICE', 'TIME'} <= ordinary.reach(['SummationSplit'], kinds=['perf'])
            and 'TIME' in guarded.reach(['PARTIAL_PANEL_SERVICE'], kinds=['perf']), 'broken propagation')
    changed, abstain = [], []
    for key, row in rows.items():
        require(price(ordinary, row, params) == row['pred_pct'], 'forecast drift')
        cut = price(without_idle, row, params)
        if cut != row['pred_pct']:
            require(row['route'] == 'split' and cut == row['off_pct'], 'unexpected idle cut impact')
            changed.append(key)
        price_after = price(guarded, row, params)
        if price_after is None:
            abstain.append(key)
        else:
            require(price_after == row['pred_pct'], 'unrelated guard impact')
    return dict(base=BASE, forecast_commit=FREEZE, score_commit=SCORE, diagnostic_commit=DIAGNOSTIC,
                canonical_closures=len(rows), changed_on_idle_cut=changed, unpriced_after_partial_guard=abstain,
                p3_mid=links(rows), eligibility='Same problem, acquisition, pin and denominator only. '
                'No label-only arm is measurement evidence. No pricing of missing launch data.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    publish(OUT / 'bridge.json', check(), parser.parse_args().check)
