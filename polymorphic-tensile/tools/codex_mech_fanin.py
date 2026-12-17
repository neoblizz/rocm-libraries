#!/usr/bin/env python3
"""Usage: python3 tools/codex_mech_fanin.py [--check]  # proposed v2 S projection; not enablement."""

import argparse
from dataclasses import asdict
import json
from math import isclose, isfinite
from pathlib import Path
from tempfile import TemporaryDirectory

from codex_mech import Services, Tile, mix, positive, require
from codex_mech_bridge import closure, merge
from codex_mech_graph import BASE, EDITS, MODEL, SCHEMA, STREAM, publish, source
from codex_mech_peer_sk import OURS
from codex_mech_replay import digest, index, pinned
from codex_mech_score import FREEZE, loss, summarize
from codex_mech_sensitivity import scored
import graph_core as core


CROSS = 'ec2f98f29d4d6a49af71cec6915a7b760ac00b0e'
REFERENCE = 'bf363edd51e7c779d02efe86bcd5b8aeaa022cb0'
PUBLISHED = 'graph/edits/graph-mag2-sk-split-chain-saturation.json'
SHA = '36664cd8b629efbcac3c6e061e5e0067565edc9a1720c96173827e8ba3b5d385'
SCOPE = dict(arch='gfx942', batch=1, GSU_inc=1, WA='static', SKFTR=0, USO=0, granularity=1,
             grid_max=304, schedule='1 < G/T <= I integral; tree divides I or parallel(DP)')
CONTRACTS = ['clamp:StreamK->GlobalSplitU', 'req:StreamK->WORKSPACE']


def overlay():
    nodes = [dict(id='SK_REALIZATION', label='Realized static schedule', kind='regime', in_v1=False,
                  expr='grid G, packed, split, reduction from validated launch'),
             dict(id='SK_FAN_IN', label='Contributors per tile', kind='derived_runtime', in_v1=False,
                  expr='f=G/T; P=1 if parallel; transfers=T*(f-1+P); owner peers=(1-P)*(f-1)'),
             dict(id='EXPOSED_SPAN', label='Mean work plus exposed tail', kind='mechanism', in_v1=False,
                  expr='Q=mean+cdna_private*(span-mean)', hypothesis=True),
             dict(id='SERIAL_HANDOFF', label='Dependent reads or conversion', kind='mechanism', in_v1=False,
                  expr='peer_us*peers + P*dispatch_us', hypothesis=True)]
    cited = [dict(type='derivation', at='tools/codex_mech_fanin.py:counts')]
    edges = [dict(id=f'der:{name}->SK_FAN_IN', source=name, target='SK_FAN_IN', type='derivation',
                  provenance=cited) for name in ('StreamK', 'SK_REALIZATION', 'tiles0', 'tiles1', 'Ksize', 'DepthU')]
    for src, dst, sign, formula, params in [
        ('SK_FAN_IN', 'TAIL_WAVE_FILL', '-', 'raw=ceil(I/f); mean_dp=T*I/304; span_dp=I', []),
        ('SK_FAN_IN', 'PARTIAL_TILE_FIXUP', '+', 'transfer pairs=T*(f-1+P), logical bytes=8*MT0*MT1*pairs', []),
        ('TAIL_WAVE_FILL', 'EXPOSED_SPAN', '-', 'replace I by raw, same mean before transfers', []),
        ('PARTIAL_TILE_FIXUP', 'EXPOSED_SPAN', '+', 'unit=4*MT0*MT1/panel; add 2*pairs*unit/304 to mean '
         'and (f+P)*unit to raw span', []),
        ('EXPOSED_SPAN', 'TIME', '+/-', '(anchor-dispatch_us)*(Q_sk/Q_dp-1)', ['cdna_private', 'dispatch_us']),
        ('SK_FAN_IN', 'SERIAL_HANDOFF', '+', '(1-P)*(f-1) serial peers, P conversion launches', []),
        ('SERIAL_HANDOFF', 'TIME', '+', 'peer_us*peers + P*dispatch_us', ['peer_us', 'dispatch_us']),
        ('StreamK', 'SK_SETUP_COST', '+', 'one static path setup', []),
        ('SK_SETUP_COST', 'TIME', '+', 'setup_us', ['setup_us']),
    ]:
        edges.append(dict(id=f'perf:{src}->{dst}', source=src, target=dst, type='perf', sign=sign,
                          magnitude=dict(form=formula, params=params), regime=SCOPE, confidence='low',
                          provenance=[dict(type='derivation', at='tools/codex_mech_fanin.py:price')]))
    replaces = ['perf:' + name for name in ('StreamK->TAIL_WAVE_FILL', 'StreamK->PARTIAL_TILE_FIXUP',
                'StreamK->PERSISTENT_TILE_OVERHEAD', 'PERSISTENT_TILE_OVERHEAD->TIME', 'BW_SATURATION->TIME',
                'TAIL_WAVE_FILL->TIME', 'PARTIAL_TILE_FIXUP->TIME', 'StreamK->SK_SETUP_COST', 'SK_SETUP_COST->TIME')]
    return dict(extends='graph/graph-v2.json', nodes=nodes, edges=edges, replaces=replaces,
                execution='Alternative in scope only, not additive. Sum three us terms, divide by anchor, then log1p.')


def graph():
    doc = json.loads(source('graph/graph-v2.json'))
    merge(doc, overlay())
    with TemporaryDirectory() as directory:
        base, legacy = [Path(directory) / name for name in ('graph-v2.json', 'param-graph.json')]
        base.write_text(json.dumps(doc, allow_nan=False))
        legacy.write_bytes(source('graph/param-graph.json'))
        result = core.Graph(base, legacy)
    require({'SK_FAN_IN', 'TIME'} <= result.reach(['StreamK'], kinds=['derivation', 'perf']), 'broken fan-in')
    return result


def counts(tile, regime):
    for key in ('arch', 'batch', 'GSU_inc', 'WA', 'SKFTR', 'USO', 'granularity'):
        require(type(regime[key]) is type(SCOPE[key]) and regime[key] == SCOPE[key], 'wrong scope: ' + key)
    grid, packed, split = [regime[key] for key in ('grid', 'packed', 'factor')]
    positive(grid, packed, split, regime['workspace_bytes'])
    factor, remainder = divmod(grid, tile.tiles)
    require(grid <= 304 and not remainder and 1 < factor <= tile.iters and
            regime['workspace_bytes'] == grid * tile.partial, 'not a supported S schedule or workspace')
    parallel = int(regime['reduction'] == 'parallel(DP)')
    if parallel:
        require(packed == split == factor, 'parallel packing')
    else:
        require(regime['reduction'] == 'tree' and packed == tile.tiles and split == 1
                and not tile.iters % factor, 'uneven extras or tree packing')
    cuts = grid - tile.tiles
    transfers = cuts + parallel * tile.tiles
    return dict(cuts=cuts, transfers=transfers, fix_bytes=2 * transfers * tile.partial, parallel=parallel,
                rounds=(1 - parallel) * (factor - 1), segments=grid, peak_segments=1,
                raw=(tile.iters + factor - 1) // factor, factor=factor)


def price(view, tile, regime, services):
    """Closed form for S, independent of interval enumeration, inputs are launch facts and incumbent only."""
    edges = index(view.v2['edges'], 'id')
    require(set(CONTRACTS) <= edges.keys() and all(edges.get(edge['id']) == core._internal(edge)
            for edge in overlay()['edges']), 'unpriced or changed fan-in path')
    schedule = counts(tile, regime)
    anchor = regime['anchor_us']
    require(type(anchor) in (int, float) and isfinite(anchor) and anchor > services.dispatch_us, 'anchor')
    unit = tile.partial / tile.panel
    average = tile.tiles * tile.iters / 304
    before = mix(average, tile.iters, services.cdna_private)
    after = mix(average + schedule['fix_bytes'] / tile.panel / 304,
                schedule['raw'] + (schedule['factor'] + schedule['parallel']) * unit, services.cdna_private)
    terms = dict(EXPOSED_SPAN=(anchor - services.dispatch_us) * (after / before - 1),
                 SERIAL_HANDOFF=schedule['rounds'] * services.peer_us + schedule['parallel'] * services.dispatch_us,
                 SK_SETUP_COST=services.setup_us)
    return schedule, terms, 100 * sum(terms.values()) / anchor


def reference(rows):
    raw = source(PUBLISHED, REFERENCE)
    require(digest(raw) == SHA, 'wrong peer report')
    published = index(json.loads(raw)['cells'], 'cell')
    results = []
    for row in rows:
        item = published[int(row['cell'])]
        prices = item['predicted_frozen_pct']
        require(item['base_us'] == row['anchor_us'] and item['measured_pct'] == row['measured_pct'] and
                item['kernel'] == row['kernel'] and item['stratum'] == row['stratum'], 'peer support drift')
        for variant in ('A', 'B'):
            require(round(row['predictions'][variant], 4) == prices[variant + '_anchored'] and
                    abs(row['structure'][variant] - prices[variant + '_structure']) <= .000051, 'peer price drift')
        results.append(dict(row, losses=dict(row['losses'], phase2=loss(prices['phase2_anchored'],
                                                                     row['measured_pct']))))
    return {name: summarize([row for row in results if row['stratum'] in name], ['ours', 'phase2', 'zero'],
                            ['phase2']) for name in ('SP', 'S', 'P')}


def proposal():
    view = graph()
    alternative = overlay()
    cross = json.loads(pinned('graph/edits/codex-mech-cross-score.json', CROSS))
    require(cross['forecast_commit'] == OURS and cross['constants'] == json.loads(pinned(
        'graph/edits/codex-mech-frozen.json', FREEZE))['constants'], 'wrong constants')
    services = Services(**cross['constants'])
    external = cross['edits'][0]['predictions']
    records = []
    for row in list(scored().values()) + external:
        if row.get('route', 'stream') != 'stream':
            continue
        tile = Tile(**row['tile'])
        regime = dict(row['regime'], arch='gfx942', batch=1, USO=0)
        if regime['grid'] <= tile.tiles:
            continue
        require(row.get('edit', cross['edits'][0]['edit']) == STREAM and
                row.get('base_edit', cross['edits'][0]['base_edit']) == '', 'not a DP to static Stream-K action')
        closure(view, dict(row, arch='gfx942', route='stream', edit=STREAM, base_edit=''))
        schedule, terms, prediction = price(view, tile, regime, services)
        require(all(row['details'][key] == value for key, value in schedule.items() if key != 'factor')
                and isclose(prediction, row['pred_anchored_pct'], abs_tol=1e-10), 'closed form differs from freeze')
        for name, value in terms.items():
            require(isclose(100 * value / regime['anchor_us'], row['terms_pp'][name], abs_tol=1e-10), 'wrong term')
        records.append(dict(mid=row['mid'], cell=row['cell'], kernel=row['kernel'], arm='sk3', edit=STREAM,
                            base_edit='', shape=row['problem'], N=tile.cols, dtype=regime['dtype'], tile=row['tile'],
                            regime=regime, identity=row['identity'], schedule=schedule, terms_us=terms,
                            pred_anchored_pct=prediction,
                            pred_structure_pct=row['pred_structure_pct'], meas_pct=row['meas_pct'],
                            noise_pct=row['noise_pct'] if 'noise_pct' in row else row['check_margin_pp'],
                            noise_is_floor=True, evidence=row['evidence']))
    require(len(index(records, 'mid')) == 14, 'not the full S support')
    route = CONTRACTS + [edge['id'] for edge in alternative['edges']]
    edges = index(view.v2['edges'], 'id')
    nodes = sorted({edges[key][end] for key in route for end in ('src', 'dst')})
    require(set(nodes) <= view.nodes.keys(), 'missing node')
    edit = dict(edit_id='sk3', edit=STREAM, base_edit='', node_ids=nodes, edge_ids=route, base_node_ids=[],
                base_edge_ids=[], n=len(records), predictions=records)
    return dict(schema=SCHEMA, id='codex-mech-static-fanin', session='codex-mech', model_commit=MODEL,
                base=BASE, status='retrodiction', fold='fixed S specialization: historical, P3, M3 separately',
                forecast_commits=[FREEZE, OURS], constants=asdict(services), overlay=alternative,
                edits=[edit], units='latency %, + slower; floor as reported for archives, both-arm max for M3',
                peer_report=dict(commit=REFERENCE, path=PUBLISHED, sha256=SHA), phase2_control=reference(external),
                evidence=['graph/codex-mech/scores.json:panels.S', 'graph/edits/codex-mech-cross-score.json:panels.S'],
                decision='Propose exact count semantics, not a latency gate. P stays unpriced under the guard.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    report = proposal()
    publish(EDITS / 'codex-mech-static-fanin.json', report, parser.parse_args().check)
    for name, panel in report['phase2_control'].items():
        print(name, panel['scores'], panel['against']['phase2']['ours'])
