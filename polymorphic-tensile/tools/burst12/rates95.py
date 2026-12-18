"""Usage: masked python3 -B -m burst12.transfer prices; static FP16/BF16 P6.3 adapter, no ranking."""

import math
from pathlib import Path
import sys

from burst12 import profile
from gfx950_11.price import PRIMARY
from graph_origami import backend, extensions, gsu
from graph_origami.evidence import encode, require, sha
from sk11.packets import ARMS


HINT_REFUSAL = 'stock_is_config_feasible_cache_hints'


def hardware():
    require(Path('/dev/null').samefile('/dev/dxg') and profile.binding()['devices']['0']['pci']['device'] == hex(PRIMARY),
            'unmasked or unbound')
    api = backend.binding(gsu.PRODUCT)
    rows = {}
    for chip in (0x75a0, PRIMARY):
        device = api.get_hardware_for_arch(api.architecture_t.gfx950, **backend.HARDWARE['gfx950'], pci_chip_id=chip)
        require(device.compute_clock_ghz == 2.4 and device.N_CU == 256 and device.NUM_XCD == 8, 'different model')
        rows[hex(chip)] = [device.mem1_perf_ratio, device.mem2_perf_ratio, device.mem3_perf_ratio]
    require(rows['0x75a0'] == rows['0x75a3'], 'wrong model row')
    return dict(ratios=rows, pci=hex(PRIMARY), revision=gsu.PRODUCT, constants=extensions.constants()[1],
                model_clock_ghz=2.4, method='fixup', service_cycles=0)


def rejects_hint(row):
    """Pinned gemm.cpp:is_config_feasible with 16-bit inputs and both availability defaults false."""
    rows, cols, _, depth = row['shape']
    height, width, step = row['macro']
    aligned = depth % 64 == step % 64 == 0
    wide_n = rows <= 2 * height and row['layout'][1] == 'N' and cols // rows > 5
    wide_m = cols <= 2 * width and row['layout'][0] == 'T' and rows // cols > 5
    return any(row['hints']) and not (aligned and (wide_m or wide_n))


def endpoint(row, arm):
    recipe, item = row['recipe'], row['arms'][arm]
    size = recipe['size']
    rows, cols, batch, depth = row['shape']
    dtype = row['dtype'].split('/')[0]
    require(dtype in ('f16', 'bf16') and not size['globalSplitUCoalesced'] and not size['globalSplitUWorkGroupMappingRoundRobin']
            and [backend.cache_hint(size, operand) for operand in 'AB'] == row['hints'], 'ABI or hints drift')
    cell = dict(arch='gfx950', M=rows, N=cols, batch=batch, K=depth, transA=recipe['transA'], transB=recipe['transB'],
                MT0=size['macroTile'][0], MT1=size['macroTile'][1], DU=size['depthU'], dtype=dtype, dtypeB=dtype,
                GA=4, GSU=0, GSUC=0, GSUWGMRR=0, PGR=size['PrefetchGlobalRead'], SU=0, mapping=0, shift=0,
                uso=1, ws_bpe=4, occupancy=size['CUOccupancy'], TPS='SK', WA='static', sk_grid=item['grid'],
                planned_reduction=item['reduction'], WGM=row['wgm'])
    launch, flags = extensions.resolved_launch(cell, recipe)
    tiles = row['tiles']
    parts = row['parts'] if arm == 'S' else 1
    parallel = item['reduction'] == 'parallel'
    main = item['launches'][0]['raw']
    require(flags == ['static_region_model'] and launch['parts'] == 1 and not launch['dynamic']
            and not any(launch['stagger'].values()) and main[20] & 1 << 29 and main[23] == (parts if parallel else tiles)
            and launch['grid'] == main[22] == parts * tiles, 'unbound region')
    launch['sk_tiles'] = tiles
    spec = backend.arguments(recipe, cell)
    spec['hardware'] = dict(spec['hardware'], pci_chip_id=PRIMARY)
    spec['config']['workspace_size'] = item['budget']
    spec['tensile']['stream_k_per_tile_extra_iters'] = row['internal']['perTileExtraIters']
    api = backend.binding(gsu.PRODUCT)
    inputs = backend.native(spec, revision=gsu.PRODUCT)
    stock = api.compute_total_latency(*inputs)
    estimate = api.estimate_with_mechanisms(*inputs, extensions.options(api, launch, 'fixup'))
    evidence = dict(grid=item['grid'], reduction=item['reduction'], parts=parts, region=tiles, workspace=item['workspace'],
                    budget=item['budget'], packets=[entry['sha'] for entry in item['launches']],
                    inputs=sha(encode(dict(spec=spec, launch=launch))))
    if rejects_hint(row):
        require(stock == estimate.stock_cycles == estimate.cycles == sys.float_info.max and estimate.grid == 0,
                'not a stock hint rejection')
        return dict(evidence, cycles=None, stock_cycles=None, sentinel='DBL_MAX', abstain=HINT_REFUSAL)
    context = api.context_t(*inputs)
    require(backend.valid_cost(estimate.cycles) and backend.valid_cost(stock) and estimate.stock_cycles == stock
            and estimate.grid == item['grid'] and context.num_output_tiles == tiles and not estimate.queue_cycles,
            'unpriced launch or different grid')
    writes = tiles * (parts if parallel else parts - 1)
    elements = rows * cols * parts if parallel else writes * cell['MT0'] * cell['MT1']
    require(estimate.partial_reads == estimate.partial_writes == writes and estimate.peak_peers == parts - 1
            and math.isclose(estimate.partial_bytes, elements * 8, rel_tol=1.e-12), 'wrong fixup traffic')
    return dict(evidence, cycles=estimate.cycles, stock_cycles=stock, partial_writes=writes, partial_reads=writes,
                partial_bytes=estimate.partial_bytes, fixup_cycles=estimate.fixup_cycles, rounds=estimate.rounds)


def pair(row):
    bills = {arm: endpoint(row, arm) for arm in ARMS}
    evidence = dict(uid=row['uid'], body=row['body'], reduction=row['reduction'], hints=row['hints'], endpoints=bills,
                    zero=dict(delta_cycles=0.0, delta_pct=0.0, log_ratio=0.0))
    if rejects_hint(row):
        require(all(entry.get('abstain') == HINT_REFUSAL for entry in bills.values()), 'unpaired rejection')
        return dict(evidence, F0=None, abstain=HINT_REFUSAL)
    before, after = [bills[arm]['cycles'] for arm in ARMS]
    return dict(evidence, F0=dict(delta_cycles=after - before, delta_pct=100 * (after / before - 1),
                                  log_ratio=math.log(after / before)))
