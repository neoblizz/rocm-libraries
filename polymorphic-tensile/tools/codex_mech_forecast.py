#!/usr/bin/env python3
"""Usage: python3 tools/codex_mech_forecast.py [--check]  # freeze graph prices without scoring."""

import argparse
from dataclasses import asdict, replace
import json
from math import isclose, isfinite

from codex_mech import (PRIOR, Services, Tile, mix, require, split_ratio, split_terms, stream_ratio,
                        structural_anchor)
from codex_mech_graph import (BASE, EDITS, LOCAL_PATH, MODEL, REMOTE_PATH, SCHEMA, admitted_work,
                               overlay, publish, source, validate)
from codex_mech_panel import MAPPING, REPLAY, build
from codex_mech_receipts import record
from codex_mech_replay import pinned
from graph_core import parse_edit


FROZEN = EDITS / 'codex-mech-frozen.json'
STAMP = '2026-12-16T16:28:07-08:00'
CLAMP = ['clamp:USO1->StaggerU', 'clamp:USO1->StaggerUMapping', 'clamp:USO1->strideShift']
LOCAL_EDGES = CLAMP + LOCAL_PATH + [
    'req:SummationSplit->WORKSPACE', 'der:SummationSplit->K_START_SPREAD',
    'gd:4:GlobalSplitUCoalesced->K_START_SPREAD', 'der:K_START_SPREAD->CHANNEL_DIVERSITY',
    'perf:CHANNEL_DIVERSITY->CHANNEL_CAMPING', 'perf:CHANNEL_CAMPING->TIME',
    'der:occupancy->IDLE_SERVICE', 'der:tiles0->IDLE_SERVICE', 'der:tiles1->IDLE_SERVICE',
    'der:WorkGroupMapping->STRIDE_REPLAY', 'der:DepthU->STRIDE_REPLAY']
REMOTE_EDGES = REMOTE_PATH + ['req:StreamK->WORKSPACE', 'clamp:StreamK->GlobalSplitU',
                              'perf:SK_SETUP_COST->TIME', 'der:cu_count->EXPOSED_SPAN']


def percent(ratio):
    require(isfinite(ratio) and ratio > 0, 'invalid latency ratio')
    return 100 * (ratio - 1)


def split(tile, regime, params):
    occupancy = regime['occupancy']
    base = split_terms(tile, occupancy, 1, wgm=regime['WGM'], starts=regime['starts'], shift=regime['shift'])
    edit = split_terms(tile, occupancy, regime['g'], regime['GSUC'], regime['WGM'])
    predicted = percent(split_ratio(base, edit, params))
    amount = 2 * tile.rows * tile.depth
    scale = 100 / (base['serial'] + params.rdna_private * base['idle'])
    effects = dict(CHANNEL_CAMPING=scale * amount * base['cold'] * (edit['pairs'] - base['pairs']) / 2,
                   STRIDE_REPLAY=scale * amount * (edit['replay'] - base['replay']),
                   REDUCTION_TRAFFIC=scale * (edit['post'] - base['post']),
                   IDLE_SERVICE=scale * params.rdna_private * (edit['idle'] - base['idle']))
    return dict(pred_pct=predicted, pred_structure_pct=predicted, prior_pct=percent(split_ratio(base, edit)),
                off_pct=percent(split_ratio(base, edit, replace(params, rdna_private=0))), terms_pp=effects,
                details=dict(base=base, edit=edit))


def stream(tile, regime, params):
    work = admitted_work(tile, regime['grid'], regime['packed'], regime['factor'], regime['reduction'])
    _, _, dest, peak = MAPPING[regime['dtype']]
    anchor = regime['anchor_us']
    scenario = structural_anchor(tile, work, peak, dest, params)
    fraction = params.cdna_private
    baseline = mix(work['avg_dp'], work['longest_dp'], fraction)
    raw = mix(work['avg_dp'], work['raw'], fraction)
    edited = mix(work['avg_sk'], work['longest'], fraction)
    unit_us = (anchor - params.dispatch_us) / baseline
    fill = (raw - baseline) * unit_us
    partial = (edited - raw) * unit_us
    serial = work['rounds'] * params.peer_us + work['parallel'] * params.dispatch_us
    effects = dict(EXPOSED_SPAN=100 * (fill + partial) / anchor,
                   SK_SETUP_COST=100 * params.setup_us / anchor, SERIAL_HANDOFF=100 * serial / anchor)
    return dict(pred_pct=percent(stream_ratio(work, anchor, params)),
                pred_structure_pct=percent(stream_ratio(work, scenario, params)),
                prior_pct=percent(stream_ratio(work, anchor)),
                off_pct=percent(stream_ratio(work, anchor, replace(params, cdna_private=1))), terms_pp=effects,
                details=dict(**work, raw_ratio=raw / baseline, path_ratio=edited / baseline,
                             structural_anchor_us=scenario, panel_us=unit_us, fill_us=fill, transfer_us=partial,
                             handoff_us=serial, setup_us=params.setup_us))


def paths(graph):
    validate(graph)
    base = json.loads(source('graph/graph-v2.json'))
    edges = {edge['id']: edge for edge in base['edges'] + graph['edges']}
    return {name: dict(edge_ids=items, node_ids=sorted({edges[item][key] for item in items
                                                       for key in ('source', 'target')}))
            for name, items in [('split', LOCAL_EDGES), ('stream', REMOTE_EDGES), ('clamp', CLAMP)]}


def forecast(row, params):
    require(parse_edit(row['edit']) and bool(parse_edit(row['base_edit'])) == (row['reference'] == 'clamp'),
            'invalid edit')
    family = 'split' if row['arch'] == 'gfx1201' else 'stream'
    function = split if family == 'split' else stream
    result = function(Tile(**row['tile']), row['regime'], params)
    require(isclose(sum(result['terms_pp'].values()), result['pred_pct'], abs_tol=1e-10), 'lost price term')
    edge_ids = LOCAL_EDGES if family == 'split' else REMOTE_EDGES
    require(all(f'perf:{name}->TIME' in edge_ids for name in result['terms_pp']), 'missing price edge')
    return dict(**row, **result, route=family, paths=edge_ids, measured_pct=None)


def document(panel):
    for name in ('receipts', 'guard', 'graph', 'id', 'pins', 'replay'):
        pinned(f'tools/codex_mech_{name}.py', REPLAY)
    identification = record()
    publish(EDITS / 'codex-mech-identification.json', identification, True)
    params = Services(**identification['identified'])
    graph = overlay()
    for edge in graph['edges']:
        if edge['type'] == 'perf':
            edge['confidence'] = 'unrated'
    routes = paths(graph)
    records = [forecast(row, params) for row in panel.rows.values()]
    return dict(schema=SCHEMA, id='codex-mech-frozen', session='codex-mech', model_commit=MODEL,
                status='retrodiction', frozen_at=STAMP, base=BASE, input_receipt_commit=REPLAY,
                constants=asdict(params), prior=asdict(PRIOR), overlay=graph, routes=routes,
                nodes=sorted(set(routes['split']['node_ids'] + routes['stream']['node_ids'])),
                edges=LOCAL_EDGES + REMOTE_EDGES, edit=sorted({row['edit'] for row in records}),
                units='latency percent vs reference; negative faster; terms_pp sum to pred_pct',
                controls=dict(off_pct='u_R=0 for split, u_C=1 for stream',
                              pred_structure_pct='replace only incumbent anchor; split has none',
                              prior_pct='same reference with all pre-identification services'),
                admission='Only admitted=true is measurement support. label rows are catalogue diagnostics.',
                geometry=panel.geometry, exclusions=panel.excluded, predictions=records)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    publish(FROZEN, document(build()), parser.parse_args().check)
