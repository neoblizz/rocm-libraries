#!/usr/bin/env python3
"""Usage: tools/sk11/cpu.sh price [--preview | --write] [--ledger]. Price the resolved pair, never rank."""

import argparse
from collections import Counter
import math
from statistics import median
import sys

from graph_origami import backend, extensions, gsu
from graph_origami.evidence import ROOT, encode, parse, require, sha, unique
from perfwave9.panel import compact, save
from sk11 import census, controller, jobs, packets


OUTPUT = census.OUT / 'prices.json'
ALL = census.DATA / 'all-prices.json'
EDIT = ROOT / 'graph/edits/codex-sk11-workspace.json'
CAVEAT = 'Double: actual 8 B; unmodified F0 split store charges 4 B (shared/origami/src/origami/gemm.cpp:2560-2567).'
PATH = ('USO1 + WorkspaceBudget -> StaticGrid/StreamK uniform split -> serialized grid, reduction, partial traffic '
        'and conversion -> Origami static_region_model (fixup only) -> TIME')
REGIME = 'gfx942, 304 CU, stock dense Double SK3 GA4, batch one, USO1, no override, S=256 MiB, T=0'
HINT_REFUSAL = 'stock_is_config_feasible_cache_hints'


def refusal(row):
    if row.get('assignment', 'StaticGrid') != 'StaticGrid':
        return 'dynamic_or_unresolved_assignment'
    if not row.get('recipe') or set(row.get('arms', {})) != set(packets.ARMS):
        return 'missing_serialized_endpoint'
    if row.get('kind') not in packets.KINDS or row.get('parts', 0) <= 1:
        return 'not_a_native_removal'
    if any(end.get('reduction') not in packets.KINDS or not end.get('grid') or not end.get('launches')
           for end in row['arms'].values()):
        return 'unresolved_static_region'
    return None


def hints(row):
    return [backend.cache_hint(row['recipe']['size'], operand) for operand in 'AB']


def rejects_hint(row):
    """is_config_feasible for gfx942 Double with both availability flags false and matrix instructions."""
    height, width, _, depth = row['shape']
    tile_m, tile_n, tile_k = row['tile']
    aligned = depth % 16 == tile_k % 16 == 0
    wide_n = height <= 2 * tile_m and row['layout'][1] == 'N' and width // height > 5
    wide_m = width <= 2 * tile_n and row['layout'][0] == 'T' and height // width > 5
    return any(hints(row)) and not (aligned and (wide_n or wide_m))


def endpoint(row, arm, wgm):
    recipe, item = row['recipe'], row['arms'][arm]
    size = recipe['size']
    height, width, batch, depth = row['shape']
    require(recipe['arch'] == 'gfx942' and recipe['types'] == dict.fromkeys(('a', 'b', 'c', 'd', 'mi'), 'Double')
            and size['workspaceSizePerElemC'] == 8 and size['CUOccupancy'] > 0 and not size['globalSplitUCoalesced']
            and not size['globalSplitUWorkGroupMappingRoundRobin'], 'not plain Double SK3')
    cell = dict(arch='gfx942', M=height, N=width, batch=batch, K=depth, transA=recipe['transA'], transB=recipe['transB'],
                MT0=size['macroTile'][0], MT1=size['macroTile'][1], DU=size['depthU'], dtype='f64', dtypeB='f64',
                GA=4, GSU=0, GSUC=0, GSUWGMRR=0, PGR=size['PrefetchGlobalRead'], SU=0, mapping=0, shift=0,
                uso=1, ws_bpe=8, occupancy=size['CUOccupancy'], TPS='SK', WA='static', sk_grid=item['grid'],
                planned_reduction=item['reduction'], WGM=wgm)
    launch, flags = extensions.resolved_launch(cell, recipe)
    require(flags == ['static_region_model'] and launch['parts'] == 1 and not launch['dynamic']
            and not any(launch['stagger'].values()), 'not the bound static region')
    main = item['launches'][0]
    parallel = item['reduction'] == 'parallel'
    tiles = row['tiles']
    parts = item['grid'] // tiles
    require(main['raw'][23] == (parts if parallel else tiles) and main['raw'][20] & 1 << 29, 'unbound SK slots')
    launch['sk_tiles'] = tiles
    spec = backend.arguments(recipe, cell)
    spec['config']['workspace_size'] = item['budget']
    spec['tensile']['stream_k_per_tile_extra_iters'] = True
    inputs = backend.native(spec, revision=gsu.PRODUCT)
    api = backend.binding(gsu.PRODUCT)
    stock = api.compute_total_latency(*inputs)
    context = api.context_t(*inputs)
    estimate = api.estimate_with_mechanisms(*inputs, extensions.options(api, launch, 'fixup'))
    evidence = dict(grid=item['grid'], reduction=item['reduction'], parts=parts, budget=item['budget'],
                    workspace=item['workspace'], calls=len(item['launches']), wgm=wgm,
                    inputs=sha(encode(dict(spec=spec, launch=launch))), packets=[entry['sha'] for entry in item['launches']])
    if rejects_hint(row):
        require(stock == estimate.stock_cycles == estimate.cycles == sys.float_info.max and estimate.grid == 0,
                'not an exact pre-cost rejection')
        return dict(evidence, cycles=None, stock_cycles=None, sentinel='DBL_MAX', abstain=HINT_REFUSAL)
    require(backend.valid_cost(estimate.cycles) and backend.valid_cost(stock) and estimate.stock_cycles == stock
            and estimate.grid == item['grid'] and context.num_output_tiles == tiles and not estimate.queue_cycles,
            'unpriced launch or different grid')
    writes = tiles * (parts if parallel else parts - 1)
    elements = height * width * parts if parallel else writes * cell['MT0'] * cell['MT1']
    require(estimate.partial_reads == estimate.partial_writes == writes and estimate.peak_peers == parts - 1
            and math.isclose(estimate.partial_bytes, elements * 16, rel_tol=1.e-12), 'wrong fixup traffic')
    return dict(evidence, cycles=estimate.cycles, stock_cycles=stock, partial_writes=writes,
                partial_bytes=estimate.partial_bytes, fixup_cycles=estimate.fixup_cycles)


def pair(row):
    reason = refusal(row)
    if reason:
        return dict(abstain=reason, F0=None, zero=None)
    wgm = packets.check_pair(row)
    bills = {arm: endpoint(row, arm, wgm) for arm in packets.ARMS}
    evidence = dict(uid=row['uid'], body=row['body'], kind=row['kind'], hints=hints(row), caveat=CAVEAT, endpoints=bills,
                    zero=dict(delta_cycles=0.0, delta_pct=0.0, log_ratio=0.0))
    if rejects_hint(row):
        require(all(entry['abstain'] == HINT_REFUSAL for entry in bills.values()), 'unpaired rejection')
        return dict(evidence, F0=None, abstain=HINT_REFUSAL)
    before, after = [bills[arm]['cycles'] for arm in packets.ARMS]
    ratio = after / before
    return dict(evidence, F0=dict(delta_cycles=after - before, delta_ns_at_model_clock=(after - before) / 2.1,
                                  delta_pct=100 * (ratio - 1), log_ratio=math.log(ratio)))


def summarize(values):
    result = {}
    for kind in (*packets.KINDS, 'all'):
        subset = [item for item in values if kind in (item['kind'], 'all')]
        changes = [item['F0']['delta_pct'] for item in subset if item['F0'] is not None]
        result[kind] = dict(caveat=CAVEAT, cases=len(subset), priced=len(changes), no_ab_hints=sum(not any(item['hints'])
                            for item in subset), abstain=Counter(item['abstain'] for item in subset if item['F0'] is None),
                            predicted_faster=sum(value < 0 for value in changes),
                            median_pct=median(changes), min_pct=min(changes), max_pct=max(changes),
                            parts=Counter(str(item['endpoints']['S']['parts']) for item in subset))
    return result


def prices():
    report = parse(packets.REPORT.read_bytes())
    require(sha(packets.BOUND.read_bytes()) == report['bound_sha256'], 'different CPU inventory')
    supply = parse(packets.BOUND.read_bytes())
    roster = parse(packets.EXPOSED.read_bytes())['rows']
    lookup = unique((row['id'], row) for row in supply)
    require(all(lookup[row['id']] == row for row in roster), 'reservation drift')
    gate = parse(controller.GATE.read_bytes())
    require(gate['passed'] and gate['staged'] == controller.pins() and gate['cases'].keys() == {row['id'] for row in roster},
            'no complete untimed gate')
    all_rows = {case: pair(row) for case, row in lookup.items()}
    exposed = {row['id']: all_rows[row['id']] for row in roster}
    require(all(item['zero'] and (item['F0'] or item['abstain'] == HINT_REFUSAL) for item in all_rows.values()),
            'unexpected missing price')
    document = dict(schema='sk11/prices/1', product=gsu.PRODUCT, regime=REGIME, path=PATH, caveat=CAVEAT,
                    bound_sha256=report['bound_sha256'], all_sha256=sha(compact(all_rows)),
                    supply=summarize(all_rows.values()), exposed=summarize(exposed.values()),
                    unavailable={'dynamic': 'not a static region', 'unresolved': 'missing serialized split',
                                 'other_real': 'two CPU controls outside the Double release',
                                 'complex': 'no gfx942 Origami complex MFMA', 'Fp': 'no static SK pressure clock'})
    freeze = dict(schema='sk11/freeze/1', product=gsu.PRODUCT, path=PATH, caveat=CAVEAT, regime=REGIME,
                  staged=controller.pins(), gate_sha256=sha(controller.GATE.read_bytes()),
                  prices_sha256=sha(compact(document)), jobs_sha256=sha(jobs.JOBS.read_bytes()), predictions=exposed,
                  noise='SA=0; in each stratum majority |ST| above own GPU max |SA|; median block log ratios',
                  protocol='64 preregistered exposed bodies; one SA and one ST per body; 8 blocks, 4 warm, 48 hot')
    return all_rows, document, freeze


def edit(freeze):
    return dict(id='codex-sk11-workspace', regime=REGIME, caveat=CAVEAT,
                ops=[dict(op='rewire', node='WorkspaceBudget', before=census.AMPLE, after=0),
                     dict(op='remove', node='PartialReduction', condition='uniform split p>1'),
                     dict(op='remove', node='OutputConversion', condition='parallel only')],
                nodes=['WorkspaceBudget', 'StaticGrid', 'StreamK', 'USO', 'PartialReduction', 'OutputConversion', 'TIME'],
                edges=[['WorkspaceBudget', 'StaticGrid', 'constraint'], ['USO', 'StaticGrid', 'constraint'],
                       ['StaticGrid', 'PartialReduction', 'derivation'], ['PartialReduction', 'OutputConversion', 'codegen'],
                       ['StaticGrid', 'TIME', 'performance'], ['PartialReduction', 'TIME', 'performance'],
                       ['OutputConversion', 'TIME', 'performance']],
                invariant='same UID, image, main, tile, DU, GSU 0, USO1, WGM; no search or new assembly',
                predicted_delta=dict(path=PATH, units='T-S cycles and ln(T/S)', zero=0.0,
                                     cases={case: dict(F0=item['F0'], abstain=item.get('abstain'), kind=item['kind'], uid=item['uid'])
                                            for case, item in freeze['predictions'].items()}),
                measured_delta=None, evidence=['graph/sk11/binding.json', 'graph/sk11/exposed.json', 'graph/sk11/gate.json',
                                               'graph/sk11/freeze.json', 'notes/codex-sk11.md'],
                freeze_sha256=sha(compact(freeze)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    parser.add_argument('--preview', action='store_true')
    parser.add_argument('--ledger', action='store_true')
    args = parser.parse_args()
    require(not args.preview or not (args.write or args.ledger), 'preview is read only')
    all_rows, document, freeze = prices()
    print(CAVEAT, sha(compact(freeze)))
    for name in ('supply', 'exposed'):
        for label, record in document[name].items():
            print(name, label, *[record[field] for field in ('cases', 'priced', 'no_ab_hints', 'predicted_faster',
                                                              'median_pct', 'min_pct', 'max_pct')])
    if args.preview:
        return
    for path, value in ((ALL, all_rows), (OUTPUT, document), (controller.FREEZE, freeze)):
        save(path, compact(value), args.write)
    if args.write:
        save(EDIT, compact(edit(freeze)), True)
    else:
        recorded = parse(EDIT.read_bytes())
        require(dict(recorded, measured_delta=None) == edit(freeze), 'graph prediction changed')
    if args.ledger:
        census.ledger('forecast', controller.FREEZE, 'K3b F0 vs zero. ' + CAVEAT, exposed=64, masked_supply=len(all_rows))


if __name__ == '__main__':
    main()
