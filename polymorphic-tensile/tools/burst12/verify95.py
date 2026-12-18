"""Usage: masked python3 -B -m burst12.transfer verify; second route from published packets to F0."""

from collections import Counter
from math import isclose, log
from pathlib import Path
import struct

from burst12 import profile, transfer
from graph_origami import backend, extensions, gsu
from graph_origami.evidence import encode, parse, require, sha
from perfwave9.panel import compact


def replay(row, arm, price):
    wire = row['arms'][arm]
    calls = wire['launches']
    raw = calls[0]['raw']
    rows, cols, batch, depth = raw[4:8]
    height, width, step = row['macro']
    tiles = -(-rows // height) * -(-cols // width)
    grid = raw[3]
    parts, remainder = divmod(grid, tiles)
    parallel = len(calls) == 2
    budget = (256 << 20) if arm == 'S' else 0
    require(remainder == 0 and parts == (row['parts'] if budget else 1) and raw[1] == 0 and raw[20] & (1 << 29)
            and grid == calls[0]['groups'] == raw[22] and raw[23] == (parts if parallel else tiles)
            and (not parallel or calls[1]['raw'][25] == parts), 'independent split decode')
    require(price['packets'] == [sha(struct.pack(f"<{len(call['raw'])}I", *call['raw'])) for call in calls]
            and price['budget'] == budget and price['grid'] == grid and price['region'] == tiles and price['parts'] == parts
            and price['workspace'] == (height * width * grid * 4 if parts > 1 else 0), 'unbound forecast')
    recipe = row['recipe']
    mapping = recipe['size']
    require(mapping['CUOccupancy'] > 0 and recipe['types']['a'] in ('Half', 'BFloat16'), 'occupancy or type')
    cell = dict(arch='gfx950', M=rows, N=cols, K=depth, batch=batch, transA=row['layout'][0], transB=row['layout'][1],
                MT0=height, MT1=width, DU=step, WA='static', TPS='SK', GSU=0, GA=4, GSUC=0, GSUWGMRR=0, uso=1,
                ws_bpe=4, PGR=mapping['PrefetchGlobalRead'], occupancy=mapping['CUOccupancy'], WGM=raw[2] & 65535)
    spec = backend.arguments(recipe, cell)
    spec['hardware'] = dict(spec['hardware'], pci_chip_id=0x75a3)
    spec['config']['workspace_size'] = budget
    spec['tensile']['stream_k_per_tile_extra_iters'] = True
    api = backend.binding(gsu.PRODUCT)
    inputs = backend.native(spec, revision=gsu.PRODUCT)
    reduction = 'parallel' if parallel else 'tree'
    require(price['reduction'] == reduction, 'different reduction')
    cell.update(sk_grid=grid, planned_reduction=reduction, SU=0, shift=0, mapping=0)
    launch, flags = extensions.resolved_launch(cell, recipe)
    require(flags == ['static_region_model'] and not launch['dynamic'] and grid == launch['grid']
            and launch['parts'] == 1, 'not static')
    launch['sk_tiles'] = tiles
    require(price['inputs'] == sha(encode(dict(spec=spec, launch=launch))), 'different input bytes')
    options = extensions.options(api, launch, 'fixup')
    estimate = api.estimate_with_mechanisms(*inputs, options)
    writes = grid if parallel else grid - tiles
    traffic = 8 * (rows * cols * parts if parallel else height * width * writes)
    require(estimate.grid == grid and estimate.partial_writes == estimate.partial_reads == writes
            and estimate.stock_cycles == api.compute_total_latency(*inputs) == price['stock_cycles']
            and price['partial_writes'] == price['partial_reads'] == writes and price['rounds'] == estimate.rounds
            and price['partial_bytes'] == estimate.partial_bytes and isclose(estimate.partial_bytes, traffic, rel_tol=1.e-12)
            and price['fixup_cycles'] == estimate.fixup_cycles and not estimate.queue_cycles
            and backend.valid_cost(estimate.cycles) and price['cycles'] == estimate.cycles, 'different F0 result')
    return estimate.cycles


def verify():
    require(Path('/dev/dxg').samefile('/dev/null'), 'masked replay only')
    plan, draw_hash = transfer.frozen('equality-draw.json')
    prices, price_hash = transfer.frozen('equality-prices.json')
    screen = (transfer.PUBLIC / 'equality-screen.json').read_bytes()
    available = (transfer.PUBLIC / 'equality-availability.json').read_bytes()
    report = parse(available)
    proofs = parse(screen)['rows']
    builds = parse((transfer.PUBLIC / 'equality-build.json').read_bytes())
    require(prices['draw'] == draw_hash and prices['jobs'] == plan['jobs_sha256'] == sha(compact(plan['jobs']))
            and prices['hardware'] == report['hardware'] and report['screen'] == sha(screen)
            and prices['hardware']['revision'] == gsu.PRODUCT and plan['availability'] == sha(available)
            and plan['seeds'] == transfer.SEEDS and plan['binding'] == profile.binding(), 'manifest drift')
    rows = plan['rows']
    require(rows.keys() == plan['jobs'].keys() == prices['rows'].keys() == set(plan['first'])
            and set(plan['repeat']) <= rows.keys() and len(set(plan['repeat'])) == len(plan['repeat']), 'different support')
    for kind in transfer.STRATA:
        counts = Counter(row['file'] for row in rows.values() if row['reduction'] == kind)
        require(counts == plan['summary'][kind]['files'] and max(counts.values()) <= 12
                and sum(counts.values()) == min(48, report['summary'][kind]['capped'])
                and sum(rows[key]['reduction'] == kind for key in plan['repeat']) == (sum(counts.values()) + 3) // 4,
                'wrong support or repeat quota')
    for key, row in rows.items():
        job, bill = plan['jobs'][key], prices['rows'][key]
        require(not proofs[key]['refusal'] and not report['rows'][key]['refusal'] and proofs[key]['proof'] == sha(compact(row))
                and job['command'] == transfer.command(row) and job['release'] == row['file']
                and transfer.check_pair(row, row['arms'], builds[row['file']]['objects']) == row
                and all(bill[name] == row[name] for name in ('uid', 'body', 'reduction', 'hints')), 'incumbent drift')
        before, after = [replay(row, arm, bill['endpoints'][arm]) for arm in ('S', 'T')]
        require(bill['F0'] == dict(delta_cycles=after - before, log_ratio=log(after / before),
                                   delta_pct=100 * (after / before - 1))
                and bill['zero'] == dict(delta_cycles=0, log_ratio=0, delta_pct=0), 'incorrect deltas')
    return dict(draw=draw_hash, prices=price_hash, jobs=prices['jobs'], hardware=prices['hardware'],
                cases=len(rows), pairs=len(rows) + len(plan['repeat']), methods=['F0', 'zero'],
                verifier=profile.sha(Path(__file__)), source=profile.sha(Path(transfer.__file__)))
