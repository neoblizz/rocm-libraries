#!/usr/bin/env python3
"""Usage: python3 tools/codex_mech_bounds.py [--check]  # algebraic model falsification, no fit."""

import argparse
from collections import defaultdict
import json
from math import isclose

from codex_mech import Services, Tile, require
from codex_mech_graph import BASE, EDITS, MODEL, OUT, SCHEMA, overlay, publish, validate
from codex_mech_replay import pinned
from codex_mech_sensitivity import SCORE, diagnose, scored


def ratio_interval(top, bottom, low, high):
    """Intersect [0,1] with two linear halfspaces, without grid search."""
    require(low <= high and min(bottom[0], sum(bottom)) > 0, 'invalid target or denominator')
    left, right = 0., 1.
    for sign, bound in ((1, low), (-1, high)):
        intercept = sign * (top[0] - bottom[0] * bound)
        slope = sign * (top[1] - bottom[1] * bound)
        if slope > 0:
            left = max(left, -intercept / slope)
        elif slope < 0:
            right = min(right, -intercept / slope)
        elif intercept < 0:
            return None
    return [left, right] if left <= right else None


def path_lines(tile, regime):
    """Return the undominated (panel iterations, partial reads+writes) span paths."""
    grid, packed = regime['grid'], regime['packed']
    if regime['reduction'] == 'parallel(DP)':
        factor = regime['factor']
        return [((tile.iters + factor - 1) // factor, factor + 1)]
    waves, extra = divmod(tile.tiles - packed, grid)
    require(extra == 0 and regime['reduction'] == 'tree', 'not an admitted static path')
    steps = tile.iters
    length, extras = divmod(steps * packed, grid)
    starts = [length * worker + min(worker, extras) for worker in range(grid + 1)]
    segments = defaultdict(list)
    paths = []
    for worker, (start, end) in enumerate(zip(starts[:-1], starts[1:], strict=True)):
        for tile_id in range(start // steps, 1 + (end - 1) // steps):
            size = min(end, steps * (tile_id + 1)) - max(start, steps * tile_id)
            segments[tile_id].append((worker, size))
        paths.append((waves * steps + end - start, int(start % steps != 0)))
    candidates = list(paths)
    for fragments in segments.values():
        if len(fragments) == 1:
            continue
        owner = fragments[0][0]
        iterations, operations = paths[owner]
        candidates.append((iterations, operations + len(fragments) - 1))
        for order, (_, size) in enumerate(fragments[1:]):
            candidates.append((waves * steps + size, len(fragments) - order))
    return sorted(line for line in set(candidates) if not any(
        other != line and other[0] >= line[0] and other[1] >= line[1] for other in candidates))


def split_bounds(row, margin):
    base, edit = (row['details'][field] for field in ('base', 'edit'))
    top, bottom = [(part['serial'], part['idle']) for part in (edit, base)]
    target = 1 + row['measured_pct'] / 100
    bounds = ratio_interval(top, bottom, target - margin / 100, target + margin / 100)
    endpoints = [100 * ((top[0] + value * top[1]) / (bottom[0] + value * bottom[1]) - 1) for value in (0, 1)]
    return dict(exposure_interval=bounds, endpoints_pct=endpoints, edge_active=top[1] != 0 or bottom[1] != 0)


def stream_bounds(row, margin, params):
    tile, regime, work = Tile(**row['tile']), row['regime'], row['details']
    anchor = regime['anchor_us']
    dispatch = params.dispatch_us
    service = anchor - dispatch
    unit = tile.partial / tile.panel
    lines = path_lines(tile, regime)
    require(isclose(max(raw + count * unit for raw, count in lines), work['longest'])
            and max(raw for raw, _ in lines) == work['raw'], 'path envelope disagreement')
    target = anchor * (1 + row['measured_pct'] / 100)
    tolerance = anchor * margin / 100
    fixed = dispatch * (1 + work['parallel']) + params.setup_us + work['rounds'] * params.peer_us
    top = (work['avg_sk'], work['longest'] - work['avg_sk'])
    bottom = (work['avg_dp'], work['longest_dp'] - work['avg_dp'])
    low, high = [(target - fixed + sign * tolerance) / service for sign in (-1, 1)]
    bounds = ratio_interval(top, bottom, low, high)
    ratios = [top[0] / bottom[0], sum(top) / sum(bottom)]
    endpoints = [100 * ((fixed + service * ratio) / anchor - 1) for ratio in ratios]
    ceiling = (target + tolerance - dispatch) / service
    floor = 100 * ((dispatch + service * min(ratios)) / anchor - 1)
    impossible = min(ratios) > ceiling
    cap = None
    if impossible and work['transfers']:
        require(any(count for _, count in lines), 'missing transfer path')
        avg_cap = (ceiling - 1) * work['avg_dp'] / (work['avg_sk'] - work['avg_dp'])
        span_cap = min((ceiling * work['longest_dp'] - raw) / (count * unit)
                       for raw, count in lines if count > 0)
        if any(count == 0 and raw > ceiling * work['longest_dp'] for raw, count in lines):
            span_cap = -1.
        cap = max(0., avg_cap, span_cap)
        require(cap < 1, 'partial cap inconsistent with endpoints')
    return dict(exposure_interval=bounds, endpoints_pct=endpoints, paths=lines,
                min_pct_without_sk_charges=floor, unreachable_with_nonnegative_sk_cost=impossible,
                necessary_partial_ratio_cap=cap)


def limits():
    measurements = scored()
    sensitivity = diagnose()
    params = Services(**json.loads(pinned('graph/edits/codex-mech-heldout.json', SCORE))['constants'])
    cases = {}
    for key, row in measurements.items():
        margin = row['noise_pct']
        if row['cohort'] == 'split':
            result = split_bounds(row, margin)
        else:
            nulls = sensitivity['nulls'][key]
            margin = max(margin, nulls['inc_pct'], nulls['edit_pct'])
            result = stream_bounds(row, margin, params)
        cases[key] = dict(kernel=row['kernel'], observed_pct=row['measured_pct'], margin_pp=margin,
                          **result, evidence=row['evidence'])
    return dict(status='post hoc consistency bounds; not forecasts or calibrated constants', score_commit=SCORE,
                tolerance='symmetric original source floor in pp; also both arm nulls for SK; not a CI',
                endpoints='private fraction 0 then 1; all other services fixed',
                relaxed='drop all SK charges except common dispatch, allow any private fraction in [0,1]',
                cases=cases)


def guard(report):
    """Counterexample record. Do not use the held-out upper bounds as new constants."""
    graph = overlay()
    replaced = 'perf:PARTIAL_TILE_FIXUP->EXPOSED_SPAN'
    require(sum(edge['id'] == replaced for edge in graph['edges']) == 1, 'unknown source edge')
    node = dict(id='PARTIAL_PANEL_SERVICE', label='Effective partial relative to input panel service',
                kind='mechanism', in_v1=False, hypothesis=True,
                expr='kappa * (4*MT0*MT1)/(DepthU*(MT0*bA+MT1*bB)) panel iterations')
    edges = []
    for start, end, formula in [('PARTIAL_TILE_FIXUP', node['id'], node['expr']),
                                (node['id'], 'EXPOSED_SPAN', 'max(paths) and mean(work); not both serialized')]:
        edges.append(dict(id=f'perf:{start}->{end}', source=start, target=end, type='perf', sign='+',
                          magnitude=dict(form='unpriced', params=[]), confidence='unrated', derivation=formula,
                          regime=dict(arch='gfx942', WA='static', SKFTR=0, grid_max=304, GSU_inc=1),
                          provenance=[dict(type='derivation', at='tools/codex_mech_bounds.py:stream_bounds')]))
    graph['nodes'].append(node)
    graph['edges'].extend(edges)
    validate(graph)
    observed = scored()
    examples, controls = [], []
    for key, case in report['cases'].items():
        if not case.get('unreachable_with_nonnegative_sk_cost'):
            continue
        row = observed[key]
        example = {field: row[field] for field in ('key', 'cell', 'arm', 'edit', 'base_edit', 'regime',
                                                   'tile', 'paths', 'pred_pct', 'measured_pct')}
        example.update(consistency=case, evidence=case['evidence'],
                       reason='transfer coefficient too high' if row['details']['transfers'] else
                       'benefit with no cuts cannot be a nonnegative service')
        if row['details']['transfers']:
            examples.append(example)
        else:
            controls.append(example)
    return dict(schema=SCHEMA, id='codex-mech-guard', session='codex-mech', status='retrodiction',
                model_commit=MODEL, base=BASE, score_commit=SCORE,
                edit='add_node(StreamK)', nodes=['StreamK', 'PARTIAL_TILE_FIXUP', node['id'], 'EXPOSED_SPAN'],
                edges=[edge['id'] for edge in edges],
                overlay=dict(extends='graph/edits/codex-mech-frozen.json:overlay', replaces=[replaced],
                             nodes=[node], edges=edges), predictions=examples, zero_cut_controls=controls,
                action='Do not transport the unit partial/panel byte exchange on the failed paths. '
                       'Require independent service evidence or abstain, never use these caps as estimates.',
                decision='unpriced; no automatic enable', evidence='graph/codex-mech/bounds.json:cases')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    check = parser.parse_args().check
    report = limits()
    publish(OUT / 'bounds.json', report, check)
    publish(EDITS / 'codex-mech-guard.json', guard(report), check)
