#!/usr/bin/env python3
"""Usage: bash tools/gfx950_11/cpu.sh price [--write --ledger] (five exposed CPU controls only)."""

import argparse
from math import isclose
from pathlib import Path
import struct

from add11.g1_price import graph, graph_input
from cover11 import wire
from gfx950_11 import census, receipt, release, sk_packets
from graph_origami import backend, extensions, gsu
from graph_origami.evidence import ROOT, encode, parse, require, sha
from perfwave9.panel import compact, save


OUTPUT = census.OUT / 'prices.json'
EDIT = ROOT / 'graph/edits/codex-gfx950-11-price.json'
PRIMARY, ALTERNATE = 0x75a3, 0x75a8
CASES = {'GA2': ('S', 'T'), 'GA4': ('ample', 'zero')}
UNAVAILABLE = {
    'Fp': 'No gfx950 pressure-clock profile; compute_clock requires a static gfx942 grid.',
    'F2': 'No gfx950 pressure or service profile. The frozen B-gradient different-helper path requires Fp.',
    'F2+GA3': 'No gfx950 F2 or independently identified refill price. No GA3 cohort.',
}
PATHS = {
    'GA2': 'USO1 -> GSU 1→2 -> serialized grid + parallel PostGSU -> G1 native fixup -> TIME',
    'GA4': 'USO1 -> workspace ample→0 -> static uniform grid + inline fixup -> static_region_model -> TIME',
}


def ga2(row, kernel, arm, item):
    wire.identity(row, kernel)
    recipe = kernel['recipe']
    expected = wire.strict(row, kernel)[arm]
    expected['traversal'] = expected['traversal'] & ((1 << 22) - 1) | 256 << 22
    require(expected.items() <= item.items(), 'unexpected operation or packet')
    main, *post = item['launches']
    require(len(post) == (arm == 'T'), 'helper count')
    wire.validate(row, kernel, arm, item, main, post[0] if post else None)
    for entry in item['launches']:
        require(sha(struct.pack(f"<{len(entry['raw'])}I", *entry['raw'])) == entry['sha'], 'packet digest')
    cell, _ = graph_input(row, recipe, item, graph(), gsu.PRODUCT)
    launch, flags = extensions.resolved_launch(cell, recipe)
    require(cell['uso'] == 1 and item['mask'] == 3 and not flags and not launch['dynamic']
            and launch['parts'] == item['gsu'] and launch['grid'] == main['groups'] == row['tiles'] * item['gsu']
            and launch['reduction'] == ('parallel' if post else None), 'not the fixed G1 schedule')
    return cell, launch, dict(budget=256 << 20, tiles=row['tiles'], parts=item['gsu'], workspace=main['space'],
                              packets=[entry['sha'] for entry in item['launches']], flags=flags)


def ga4(kernel, arm, item):
    require(arm in CASES['GA4'] and item['assignment'] == 'static' and item['calls'] == 1 and
            item['natural'] == 0 and item['reduction'] == 'tree', 'static tree only')
    recipe = kernel['recipe']
    size = recipe['size']
    packet = struct.pack('<44I', *item['raw'])
    require(item['symbol'] == recipe['symbol_sha256'] and item['width'] == kernel['threads'] and
            sha(packet) == item['packet_sha256'], 'different launch')
    bound = sk_packets.check_words(item['raw'], arm, kernel, item['grid'], item['workspace'])
    require(bound.items() <= item.items() and size['globalAccumulation'] == 4 and size['globalSplitU'] == 0 and
            size['clusterDim'] == [1, 1] and not size['staggerU'] and size['CUOccupancy'] > 0, 'not a bound GA4')
    rows, cols, batch, depth = kernel['key'][:4]
    cell = dict(arch='gfx950', M=rows, N=cols, batch=batch, K=depth, transA=recipe['transA'], transB=recipe['transB'],
                MT0=size['macroTile'][0], MT1=size['macroTile'][1], DU=size['depthU'], dtype='i8', dtypeB='i8',
                GA=4, GSU=0, GSUC=0, GSUWGMRR=0, PGR=size['PrefetchGlobalRead'], SU=0, mapping=0, shift=0,
                uso=1, ws_bpe=size['workspaceSizePerElemC'], occupancy=size['CUOccupancy'], TPS='SK', WA='static',
                sk_grid=bound['grid'], planned_reduction=item['reduction'], WGM=size['workGroupMapping'])
    launch, flags = extensions.resolved_launch(cell, recipe)
    require(flags == ['static_region_model'] and launch['parts'] == 1 and launch['reduction'] == 'tree',
            'not a static SK region')
    launch['sk_tiles'] = bound['region']
    return cell, launch, dict(budget=bound['budget'], tiles=bound['region'], parts=bound['parts'], flags=flags,
                              workspace=bound['workspace'], packets=[item['packet_sha256']])


def f0(kernel, endpoint, pci):
    cell, launch, bound = endpoint
    require(not any(launch['stagger'].values()) and not launch['dynamic'] and cell['arch'] == 'gfx950' and
            launch['grid'] == bound['tiles'] * bound['parts'], 'different protected launch')
    spec = backend.arguments(kernel['recipe'], cell)
    spec['hardware'] = dict(spec['hardware'], pci_chip_id=pci)
    spec['config']['workspace_size'] = bound['budget']
    if cell['GA'] == 4:
        spec['tensile']['stream_k_per_tile_extra_iters'] = kernel['internal']['perTileExtraIters']
    api = backend.binding(gsu.PRODUCT)
    inputs = backend.native(spec, revision=gsu.PRODUCT)
    stock = api.compute_total_latency(*inputs)
    context = api.context_t(*inputs)
    result = api.estimate_with_mechanisms(*inputs, extensions.options(api, launch, 'fixup'))
    require(backend.valid_cost(stock) and result.stock_cycles == stock and backend.valid_cost(result.cycles)
            and result.grid == launch['grid'] and context.num_output_tiles == bound['tiles']
            and not result.queue_cycles, 'unpriced launch')
    writes = bound['tiles'] * (bound['parts'] - (cell['GA'] == 4)) if bound['parts'] > 1 else 0
    area = cell['M'] * cell['N'] / bound['tiles'] if cell['GA'] == 2 else cell['MT0'] * cell['MT1']
    require(result.partial_reads == result.partial_writes == writes and
            isclose(result.partial_bytes, 8 * area * writes, rel_tol=1.e-12), 'fixup drift')
    return dict(bound, cycles=result.cycles, grid=result.grid, raw_stock_cycles=stock, raw_stock_grid=context.num_wgs,
                rounds=result.rounds, partial_reads=result.partial_reads, partial_writes=writes,
                partial_bytes=result.partial_bytes, input_sha256=sha(encode(dict(spec=spec, launch=launch))))


def compare(kernel, regime, endpoints):
    before, after = CASES[regime]
    require(set(endpoints) == {before, after}, 'not one pair')
    rows = {}
    for name, pci in [('id75a0', PRIMARY), ('id75a8', ALTERNATE)]:
        bills = {arm: f0(kernel, endpoints[arm], pci) for arm in (before, after)}
        initial, final = bills[before], bills[after]
        delta = final['cycles'] - initial['cycles']
        rows[name] = dict(pci=hex(pci), endpoints=bills, delta_cycles=delta,
                          delta_ns_at_model_clock=delta / 2.4, delta_pct=100 * delta / initial['cycles'],
                          raw_stock_delta_cycles=final['raw_stock_cycles'] - initial['raw_stock_cycles'])
    return dict(F0=rows, zero=dict(delta_pct=0.0, delta_cycles=0.0), Fp=None, F2=None,
                **{'F2+GA3': None}, pci_shift_pp=rows['id75a8']['delta_pct'] - rows['id75a0']['delta_pct'])


def prices():
    require(Path('/dev/null').samefile('/dev/dxg'), 'run the WSL-masked wrapper')
    inventory = parse(receipt.OUTPUT.read_bytes())['binding']
    require(inventory['pci_chip_id'] == hex(PRIMARY) and inventory['cu'] == 256 and inventory['device'] == 'gfx950',
            'unbound hardware')
    api = backend.binding(gsu.PRODUCT)
    specs = backend.HARDWARE['gfx950']
    hardware = {}
    for chip in (0x75a0, PRIMARY, ALTERNATE):
        device = api.get_hardware_for_arch(api.architecture_t.gfx950, **specs, pci_chip_id=chip)
        require(device.compute_clock_ghz == 2.4 and device.N_CU == 256 and device.NUM_XCD == 8, 'device drift')
        hardware[hex(chip)] = [device.mem1_perf_ratio, device.mem2_perf_ratio, device.mem3_perf_ratio]
    require(hardware['0x75a0'] == hardware['0x75a3'] != hardware['0x75a8'], 'PCI switch drift')
    rows, sources = {}, {}
    for module in (release, sk_packets):
        exposure = parse(module.EXPOSURE.read_bytes())
        require(exposure['packets'] == sha(module.PLAN.read_bytes()) and exposure['build'] == sha(module.BUILD.read_bytes()),
                'changed release')
        for path in (module.PLAN, module.EXPOSURE, module.BUILD):
            sources[path.name] = sha(path.read_bytes())
        plan = parse(module.PLAN.read_bytes())
        for uid, kernel in plan['kernels'].items():
            identity, = [item for item in exposure['identities'] if item['uid'] == uid]
            require(uid == kernel['recipe']['uid'] and kernel['abi']['body'] == identity['body'] and
                    identity['symbol'] == kernel['recipe']['symbol_sha256'], 'kernel drift')
            if module is release:
                regime = 'GA2'
                row, = [entry for entry in plan['rows'] if entry['uid'] == uid]
                case, problem = row['id'], row['problem']
                endpoints = {arm: ga2(row, kernel, arm, plan['packets'][case][arm]) for arm in CASES[regime]}
            else:
                regime = 'GA4'
                case, problem = 'ga4-' + str(identity['logic_index']), kernel['problem']
                endpoints = {arm: ga4(kernel, arm, plan['packets'][uid][arm]) for arm in CASES[regime]}
            require(problem in identity['problems'] and case not in rows, 'exposure mismatch')
            rows[case] = dict(uid=uid, body=identity['body'], symbol=identity['symbol'], problem=problem,
                              regime=regime, **compare(kernel, regime, endpoints))
    require(set(rows) == {'p5-0', 'p5-1', 'p5-3', 'ga4-37', 'ga4-49'}, 'not the disclosed set')
    return dict(schema='gfx950-11/exposed-prices/1', primary='id75a0', scope='CPU only; not held-out forecasts',
                product=gsu.PRODUCT, graph_sha256=sha(encode(graph())), hardware=specs, memory_ratios=hardware,
                inventory_sha256=sha(receipt.OUTPUT.read_bytes()), sources=sources, comparisons=CASES,
                prediction_paths=PATHS, unavailable=UNAVAILABLE, rows=rows)


def edit(prices):
    cases = {case: dict(uid=row['uid'], body=row['body'], problem=row['problem'], regime=row['regime'],
                        predicted_delta_pct=row['F0'][prices['primary']]['delta_pct'], measured_delta=None)
             for case, row in prices['rows'].items()}
    return dict(session='codex-gfx950-11', schema='gfx950-11/priced-edits/1', regime='gfx950 id75a0 PCI 0x75a3 USO1',
                edit_ops={'GA2': ['set(GlobalSplitU=2)'], 'GA4': ['set(available_workspace_bytes=0)']},
                nodes=['GlobalSplitU', 'WorkspaceBudget', 'ResolvedGrid', 'Parts', 'Reduction', 'TIME'],
                edges=['GlobalSplitU -> grid', 'WorkspaceBudget -> grid', 'grid + parts -> reduction -> TIME'],
                structural_changes=[], prediction_path=PATHS, predicted_delta=cases, measured_delta=None,
                deployment=False, evidence=['graph/gfx950-11/prices.json:rows', 'notes/codex-gfx950-11.md:P2'],
                prices_sha256=sha(compact(prices)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    parser.add_argument('--ledger', action='store_true')
    args = parser.parse_args()
    result = prices()
    save(OUTPUT, compact(result), args.write)
    save(EDIT, encode(edit(result)), args.write)
    for case, row in sorted(result['rows'].items()):
        actual, alternate = (row['F0'][name] for name in ('id75a0', 'id75a8'))
        print(case, 'Δcycles, F0 %, alternate %, shift pp:', *(round(value, 6) for value in (
            actual['delta_cycles'], actual['delta_pct'], alternate['delta_pct'], row['pci_shift_pp'])))
    print(sha(OUTPUT.read_bytes()))
    if args.ledger:
        census.ledger('prices', OUTPUT, 'F0 vs zero; two PCI rows, no imported pressure/service/refill cost')


if __name__ == '__main__':
    main()
