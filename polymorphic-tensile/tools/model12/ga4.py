"""Usage: tools/model12/cpu.sh ga4 [PLAN PACKETS --power-cap-w 750 --cus 304] (K2 after evaluator gate)."""

import argparse
from bisect import bisect_left
from collections import Counter
from math import isclose, isfinite
from pathlib import Path
import sys

from graph_origami import backend, extensions, gsu
from graph_origami.evidence import ROOT, encode, parse, publish, require, sha, unique, verified
from model12 import calibration, probe
from perfwave9.panel import compact
from sk11 import jobs, packets, price, project


METHODS = ['F0', 'main-only', 'helper-only', 'both', 'zero']
RECORD = ROOT / 'graph/edits/codex-model12-ga4.json'
PRIOR = '972265e34ed276bd0812d52f929017e0c40d5cab'
SERVICE = '5da3cdde2314ec0036150053645a443c3a361b48'
SOURCES = ['tools/model12/' + name for name in ('ga4.py', 'cpu.sh', 'probe.py', 'calibration.py')]
SOURCES += ['tools/sk11/' + name for name in ('price.py', 'project.py', 'packets.py', 'jobs.py')]
SOURCES += ['tools/graph_origami/' + name for name in ('backend.py', 'extensions.py', 'gsu.py')]


def interpolate(knots, point, at):
    require(knots[0] <= point <= knots[-1], 'outside measured support')
    index = bisect_left(knots, point)
    if knots[index] == point:
        return at(point)
    lower, upper = knots[index - 1], knots[index]
    position = (point - lower) / (upper - lower)
    return (1 - position) * at(lower) + position * at(upper)


class Service:
    def __init__(self, rates):
        self.loop = {}
        for mode in ('matrix', 'stage'):
            cells = unique(((cell['threads'], cell['grid']), cell['cycles']) for cell in rates[mode])
            require(cells.keys() == {(width, grid) for width in probe.THREADS for grid in probe.GRIDS}
                    and all(isfinite(value) and value > 0 for value in cells.values()), 'invalid main table')
            self.loop[mode] = cells
        cells = unique(((cell['vw'], cell['groups'], cell['parts']), cell['cycles']) for cell in rates['helper'])
        require(cells.keys() == {(width, groups, parts) for width in (1, 2) for groups in probe.GROUPS
                                 for parts in probe.PLANES}
                and all(isfinite(value) and value > 0 for value in cells.values()), 'invalid helper table')
        self.helper = cells

    def iteration(self, mode, threads, grid):
        require(threads in probe.THREADS, 'unsupported wave count')
        return interpolate(probe.GRIDS, grid, lambda knot: self.loop[mode][threads, knot])

    def post(self, vw, groups, parts):
        require(vw in (1, 2), 'unsupported vector width')
        return interpolate(probe.GROUPS, groups, lambda grid: interpolate(
            probe.PLANES, parts, lambda planes: self.helper[vw, grid, planes]))


def helper_grid(height, width, batch):
    elements = height * width * batch
    vw = 2 if elements > 2048 and height % 2 == 0 else 1
    return vw, -(-elements // (256 * vw))


def geometry(row):
    packets.check_pair(row)
    require(row['kind'] == 'parallel' and price.hints(row) == [0, 0], 'K2 is parallel zero-hint only')
    size = row['recipe']['size']
    before, helper = row['arms']['S']['launches']
    after, = row['arms']['T']['launches']
    height, width, batch, depth = after['raw'][4:8]
    elements = height * width * batch
    parts = before['raw'][23]
    vw, groups = helper_grid(height, width, batch)
    require(helper['raw'][16:20] == [height, width, 1, parts] and helper['symbol'] == row['helper']
            and helper['groups'] == groups and helper['width'] == 256, 'wrong helper packet')
    tile_m, tile_n, depth_u = row['tile']
    threads, grid = after['width'], after['groups']
    require(threads == before['width'] == size['waveNum'] * size['WavefrontSize']
            and size['WavefrontSize'] == 64 and threads in probe.THREADS and size['PrefetchGlobalRead'] == 2
            and size['matrixInstruction'] == [16, 16, 4, 1] and [tile_m, tile_n, 1] == size['macroTile']
            and size['depthU'] == depth_u and depth == depth_u * row['iters'] == depth_u * after['raw'][18]
            and grid == row['tiles'] == after['raw'][23] and before['groups'] == grid * parts,
            'not an exact single-round K2 geometry')
    instructions, remainder = divmod(tile_m * tile_n * depth_u, 16 * 16 * 4 * (threads // 64))
    require(not remainder and instructions > 0 and probe.GRIDS[0] <= grid <= probe.GRIDS[-1]
            and probe.GROUPS[0] <= groups <= probe.GROUPS[-1] and probe.PLANES[0] <= parts <= probe.PLANES[-1],
            'unmeasured geometry')
    return dict(vw=vw, groups=groups, parts=parts, elements=elements, threads=threads, grid=grid,
                mfma_per_wave=instructions, panel_bytes=8 * (tile_m + tile_n) * depth_u, iters=row['iters'])


def native_terms(row, arm, bill):
    recipe, launch = row['recipe'], row['arms'][arm]
    size = recipe['size']
    height, width, batch, depth = row['shape']
    tile_m, tile_n, depth_u = row['tile']
    cell = dict(arch='gfx942', M=height, N=width, batch=batch, K=depth, transA=recipe['transA'], transB=recipe['transB'],
                MT0=tile_m, MT1=tile_n, DU=depth_u, dtype='f64', dtypeB='f64', GA=4, GSU=0, GSUC=0, GSUWGMRR=0,
                PGR=size['PrefetchGlobalRead'], SU=0, mapping=0, shift=0, uso=1, ws_bpe=8, occupancy=size['CUOccupancy'],
                TPS='SK', WA='static', sk_grid=launch['grid'], planned_reduction=launch['reduction'], WGM=bill['wgm'])
    resolved, flags = extensions.resolved_launch(cell, recipe)
    resolved['sk_tiles'] = row['tiles']
    spec = backend.arguments(recipe, cell)
    spec['config']['workspace_size'] = launch['budget']
    spec['tensile']['stream_k_per_tile_extra_iters'] = True
    require(flags == ['static_region_model'] and sha(encode(dict(spec=spec, launch=resolved))) == bill['inputs'],
            'different K4 Origami arguments')
    api = backend.binding(gsu.PRODUCT)
    inputs = backend.native(spec, revision=gsu.PRODUCT)
    native = api.compute_gemm_intermediates(*inputs)
    context, tile = native.context, native.tile
    total, post = native.total_latency, native.L_parallel_reduce_residual
    weight = tile.weight_tile_total
    parallel = arm == 'S'
    require(total == bill['cycles'] == bill['stock_cycles'] and bill['fixup_cycles'] == 0
            and context.splitting_factor == bill['parts'] and context.num_output_tiles == row['tiles']
            and context.num_wgs == bill['grid'] and context.num_timesteps == 1
            and context.reduction_strategy == (api.reduction_t.Parallel if parallel else api.reduction_t.Tree)
            and tile.L_tile_total == api.compute_tile_latency(*inputs, context) > 0
            and 0 <= post < total and (post > 0) == parallel and weight > 0
            and isclose(weight * (tile.L_prologue + tile.L_mainloop + tile.L_epilogue + tile.L_lsu_reduce),
                        tile.L_tile_total, rel_tol=1e-12)
            and isclose(tile.L_tile_total + 9900 + post, total, rel_tol=1e-12), 'K4 native decomposition drift')
    return dict(cycles=total, post=post, loop=weight * tile.L_mainloop, weight=weight, lds=tile.L_lds_read,
                prologue=tile.L_prologue, epilogue=tile.L_epilogue, lsu=tile.L_lsu_reduce)


def replace(shape, before, after, service):
    terms = dict(mfma=shape['mfma_per_wave'] * service.iteration('matrix', shape['threads'], shape['grid']),
                 stage=shape['panel_bytes'] * service.iteration('stage', shape['threads'], shape['grid']),
                 lds=after['lds'])
    require(all(isfinite(value) and value >= 0 for value in terms.values())
            and before['post'] > 0 and after['post'] == 0 and after['loop'] > 0, 'wrong replacement slots')
    new_loop = after['weight'] * shape['iters'] * max(terms.values())
    new_post = service.post(shape['vw'], shape['groups'], shape['parts'])
    corrected_s = before['cycles'] - before['post'] + new_post
    corrected_t = after['cycles'] - after['loop'] + new_loop
    cycles = dict(S=dict(zip(METHODS[:-1], [before['cycles'], before['cycles'], corrected_s, corrected_s], strict=True)),
                  T=dict(zip(METHODS[:-1], [after['cycles'], corrected_t, after['cycles'], corrected_t], strict=True)))
    require(all(backend.valid_cost(value) for arm in cycles.values() for value in arm.values()), 'invalid cost')
    delta = {name: 100 * (cycles['T'][name] / cycles['S'][name] - 1) for name in METHODS[:-1]}
    delta['zero'] = 0.
    return dict(cycles=cycles, delta_pct=delta, components=dict(geometry=shape, S=before, T=after, per_iter=terms,
                                                               replacement_post=new_post, replacement_loop=new_loop))


def pair(row, bill, service):
    shape = geometry(row)
    projection = project.project(row, bill, price.CAVEAT)
    require(price.pair(row) == bill, 'stock endpoints no longer reproduce')
    result = replace(shape, *(native_terms(row, arm, bill['endpoints'][arm]) for arm in packets.ARMS), service)
    require(result['delta_pct']['F0'] == bill['F0']['delta_pct'], 'F0 drift')
    return dict(result, **{key: row[key] for key in (*packets.KEYS, 'kind', 'code_object')},
                ga=4, natural=row['parts'], parts=1, row_sha256=sha(compact(row)),
                packets_sha256=sha(compact(row['arms'])), bill_sha256=projection['bill_sha256'])


def service_table():
    evidence = parse(verified(calibration.RESULT, SERVICE))
    raw = verified(calibration.RATES, SERVICE)
    table = parse(raw)
    require(sha(raw) == evidence['rates_sha256'] and table['freeze'] == evidence['receipt']['freeze']
            and table['ledger_sha256'] == evidence['receipt']['ledger_sha256'], 'unbound independent service')
    return Service(table['rates']), evidence


def bind(frame, traces, rows):
    request = unique((item['id'], item) for item in frame['rows'])
    require(request and traces.keys() == request.keys() <= rows.keys(), 'missing or extra launch')
    for case, item in request.items():
        row = rows[case]
        require(traces[case] == row['arms'] and item['row_sha256'] == sha(compact(row))
                and all(item[key] == row[key] for key in (*packets.KEYS, 'kind', 'shape', 'tile', 'parts'))
                and all(row[key] == item[key] for key in row.keys() & item.keys())
                and item['command_sha256'] == sha(jobs.command(row, aa=False).encode()), 'changed job or packets')
        geometry(row)
    return request


def prices(plan, packets_raw, *, power_cap_w, cus):
    frame, traces = parse(plan), parse(packets_raw)
    require((power_cap_w, cus) == (750, 304) and frame['cohort'] == 'K2' and 1 <= len(frame['rows']) <= 32,
            'expected a gated K2 plan on the registered device')
    if 'packets_sha256' in frame:
        require(frame['packets_sha256'] == sha(packets_raw), 'packet stream drift')
    source, rows, bills = project.source()
    require(source['product'] == gsu.PRODUCT, 'wrong product')
    cases = bind(frame, traces, rows)
    service, evidence = service_table()
    forecasts = {case: pair(rows[case], bills[case], service) for case in cases}
    return dict(schema='model12/ga4-prices/1', cohort='K2', methods=METHODS, rows=forecasts,
                plan_sha256=sha(plan), packets_sha256=sha(packets_raw), source=source,
                service_revision=SERVICE, rates_sha256=evidence['rates_sha256'])


def audit():
    service, evidence = service_table()
    runs, receipt = calibration.archive(evidence['receipt']['freeze'])
    rates, noise = calibration.estimate(runs)
    require(receipt == evidence['receipt'] and noise == evidence['measured_delta']
            and rates == parse(verified(calibration.RATES, SERVICE))['rates'], 'service replay drift')
    source, rows, bills = project.source()
    census, widths = Counter(), Counter()
    for case, row in rows.items():
        bill = bills[case]
        require(price.pair(row) == bill, 'K4 product or coverage drift')
        if bill['F0'] is None:
            census['stock_refusal'] += 1
        elif any(bill['hints']):
            census['finite_hinted'] += 1
        elif row['kind'] == 'tree':
            census['tree'] += 1
        else:
            census['parallel'] += 1
            widths[str(geometry(row)['vw'])] += 1
    require(census == dict(stock_refusal=1241, finite_hinted=800, tree=343, parallel=709)
            and widths == {'1': 60, '2': 649}, 'K4 geometry drift')
    historical = {key: verified(project.FILES[key], PRIOR) for key in ('plan', 'jobs', 'packets', 'gate')}
    prior = parse(historical['plan'])
    traces = parse(historical['packets'])
    project.check_blind(parse(historical['jobs'])['jobs'], parse(historical['gate']))
    old = [item for item in prior['rows'] if item['kind'] == 'parallel']
    subset = {item['id']: traces[item['id']] for item in old}
    cases = bind(dict(rows=old), subset, rows)
    results = {case: pair(rows[case], bills[case], service) for case in cases}
    require(len(results) == 168, 'wrong historical coverage')
    for row in results.values():
        before, after = row['cycles']['S'], row['cycles']['T']
        require(before['F0'] == before['main-only'] and after['F0'] == after['helper-only']
                and before['helper-only'] == before['both'] and after['main-only'] == after['both']
                and row['delta_pct']['zero'] == 0, 'factorial isolation failure')
    return dict(schema='model12/ga4/1', deployment=False, edit='workspace_budget', structural_changes=[],
                nodes=['WorkspaceBudget', 'WorkAssignment', 'GRID_FILL', 'K_LOOP', 'REDUCTION_TRAFFIC', 'TIME'],
                edges=['perf:GRID_FILL->TIME', 'perf:REDUCTION_TRAFFIC->TIME'],
                ops=['K4 S -> T: remove workspace on the incumbent; protected USO, GSU=0 and SK3 fixed',
                     'Replace T weighted mainloop and/or S complete conversion once; keep every other K4 charge'],
                regime='K2 only: gfx942 750 W 304 CU Double parallel, no A/B hints, no K tail, single round, PGR2',
                predicted_delta=dict(methods=METHODS, units='100*(T/S - 1)',
                                     path='GRID_FILL -> max(mfma,stage,lds) per T K step; S packet VW,groups,parts '
                                          '-> conversion including launch. Same serialized pair, no substitution.',
                                     command='tools/model12/cpu.sh ga4 PLAN PACKETS --power-cap-w 750 --cus 304',
                                     primary='paired median absolute log error: both minus helper-only; upper 97.5% < 0',
                                     panel='Evaluator gates and freezes fresh prices independently before timing.'),
                measured_delta=None, limits='Analytical only. S main keeps the native split-store proxy. No tree transfer.',
                evidence=dict(source=source, service_revision=SERVICE, rates_sha256=evidence['rates_sha256'],
                              ledger_sha256=receipt['ledger_sha256'], k4_census=census, parallel_vw=widths,
                              legacy_l15=dict(count=len(results), projection_sha256=sha(compact(results)),
                                              input_sha256={key: sha(data) for key, data in historical.items()}),
                              builder_sha256={path: sha((ROOT / path).read_bytes()) for path in SOURCES}))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('plan', type=Path, nargs='?')
    parser.add_argument('packets', type=Path, nargs='?')
    parser.add_argument('--power-cap-w', type=int)
    parser.add_argument('--cus', type=int)
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    if args.plan is None:
        require(args.packets is args.power_cap_w is args.cus is None, 'incomplete forecast command')
        publish(RECORD, encode(audit()), args.write)
    else:
        require(args.packets and not args.write, 'supply PLAN PACKETS without --write')
        result = prices(args.plan.read_bytes(), args.packets.read_bytes(), power_cap_w=args.power_cap_w, cus=args.cus)
        sys.stdout.buffer.write(compact(result))


if __name__ == '__main__':
    main()
