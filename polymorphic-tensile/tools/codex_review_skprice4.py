#!/usr/bin/env python3
"""Usage: codex_review_skprice4.py MAG_REV — M3 controls, fold arithmetic, and 52 frozen E predictions, no fit."""

import argparse
from collections import Counter, defaultdict
import json
import math
import re
from statistics import median

from codex_review_corefolds import cell_of, load
from codex_review_graphrows import exact
from codex_review_holdout4 import holdout
from codex_review_id4 import near
from codex_review_library import unique
from codex_review_mag import dimensions, pair
from codex_review_mag_id import close
from codex_review_phase3 import keyed
from codex_review_pub4 import published
from codex_review_queue import ceildiv, require
from codex_review_skdesign3 import ARM, P3, config
from codex_review_skplan4 import FREEZE, FROZEN, accounting_pair
from codex_review_sktrials4 import EFREEZE, EPRICES, audit as records
from codex_review_support4 import keys
from codex_review_tier3 import PRIOR


NEUTRAL = dict(fix_gamma=1., sat_rho=1., split_us=0., eta_dram=0., ws_probe_us=0.)
WIDTH = dict(f16=2, bf16=2, fp8=1, bf8=1, f32=4, f64=8, i8=1, c64=8, c128=16, i32=4, i8x4=4, xf32=4, i64=8)


def depth(cell, path):
    if cell.get('WA') == 'queue' and cell.get('sk_grid'):
        parts = int(cell.get('sk_parts') or 1)
    else:
        parts = 1 if path['whole'] else ceildiv(path['grid_used'], path['tiles'])
    return (parts - 1).bit_length()


def classify(cell, path):
    if cell.get('WA') == 'queue' and cell.get('sk_grid') and not path['degraded']:
        return 'W' if path['whole'] else 'P'
    return {'S0a': 'C', 'S0b': 'C', 'S0c': 'W', 'S2w': 'W', 'S2': 'P', 'S1': 'S',
            'S4': 'G', 'S4w': 'G'}[path['stratum'].split()[0]]


def estimate(cell, path, params, baseline=None, steal=False):
    if path['degraded']:
        return 0.
    clock = params['t_fixed_us'] + path['t_est_us'] if baseline is None else baseline
    require(clock > 0, 'no anchor')
    work = max(clock / 20, clock - params['t_fixed_us'])
    extra = params['sk_fixed_us'] + params['sk_tile_us'] * path['segs'] + params['ws_probe_us'] * steal
    if path['whole'] and path['dp_path'] == path['sk_path']:
        return max(-99., 100 * extra / clock)
    units = {'gfx942': 304, 'gfx950': 256}[cell['arch']] * max(1, int(cell.get('occupancy') or 1))
    groups = max(1, path['gsu_eff'])
    tiles, grid = path['tiles'], path['grid_used']

    def saturation(count):
        return min(1., max(params['sat_rho'], count / units))

    full, last = divmod(tiles * groups, units)
    regular = ceildiv(path['iters'], groups) * (full + (saturation(last) if last else 0))
    stream = saturation(min(tiles, grid) if path['whole'] else grid) * path['sk_path']
    if not path['whole']:
        stream += params['fix_gamma'] * path['fix']
    floor = path['traffic_sk'] / path['bw_tier_Bpus']
    if params['eta_dram']:
        left = WIDTH[cell['dtype']]
        right = WIDTH[cell.get('dtypeB') or cell['dtype']]
        compulsory = (cell['M'] * left + cell['N'] * right) * cell['K'] * cell['batch']
        rate = {'gfx942': 5.3e6, 'gfx950': 8e6}[cell['arch']]
        floor = max(floor, compulsory / (rate * params['eta_dram']))
    extra += depth(cell, path) * params['split_us']
    return max(-99., 100 * (extra + max(work * stream / regular, floor) - work) / clock)


def controls(design, forecast, structures):
    arms = forecast['design_constants'] | {'phase2': NEUTRAL | forecast['phase2_constants']}
    corrections, volume = defaultdict(list), defaultdict(list)
    for entry in forecast['cells']:
        key = str(entry['cell'])
        row = design[key]
        cell, path = structures[key]
        near(path, entry['structure'])
        _, _, schedule = accounting_pair(row)
        delta = 8 * cell['MT0'] * cell['MT1'] * (schedule['transfers'] - path['n_inside'])
        counted = path | dict(traffic_sk=path['traffic_sk'] + delta)
        realized = counted | dict(segs=schedule['peak_segments'])
        for name, params in arms.items():
            field = ('phase2' if name == 'phase2' else 'edits' + name) + '_structure_pct'
            center = path['t_est_us'] + params['t_fixed_us']
            primary = estimate(cell, path, params)
            close(entry[field], primary, field, 5.01e-7)
            grid = entry['anchored_pct_at'][name]
            for scale in (.5, .75, 1, 1.5, 2, 3):
                close(grid[f'{scale}x_t_est_plus_t_fixed'], estimate(cell, path, params, center * scale), key, 5.01e-7)
            floor = estimate(cell, counted, params) - primary
            effect = estimate(cell, realized, params) - primary
            require(floor * delta >= 0, 'nonmonotone traffic floor')
            near(effect, floor + 100 * params['sk_tile_us'] * (realized['segs'] - path['segs']) / center)
            corrections[name].append(round(effect, 6))
            volume[name].append(round(floor, 6))
    for name in arms:
        print(name, 'frozen structural sensitivity pp (201-210)', corrections[name], 'traffic-only', volume[name])


def log_error(prediction, target):
    return math.log1p(prediction / 100.) - math.log1p(target / 100.)


def folds(result, design, actual, structures):
    require(result['n_rows'] == result['n_problems'] == len({dimensions(row, 'MNK') for row in design.values()}) == len(design),
            'fold keys')
    for label, panel in result['variants'].items():
        require(list(design) == [str(item['cell']) for item in panel['rows']]
                == [str(item['left_out']) for item in panel['folds']], 'fold support')
        settings = NEUTRAL | panel['constants']
        groups = defaultdict(list)
        costs = []
        for fit, fold in zip(panel['rows'], panel['folds'], strict=True):
            key = str(fit['cell'])
            row = actual[key,]
            cell, path = structures[key]
            baseline = float(row['base_us'])
            measured = float(row['meas_pct'])
            price = estimate(cell, path, settings, baseline)
            outside = estimate(cell, path, NEUTRAL | fold['constants'], baseline)
            near(fit, dict(base_us=baseline, meas_pct=measured, fit_pct=round(price, 4), lopo_pct=round(outside, 4),
                           depth=depth(cell, path), stratum=row['stratum']))
            near(fold, dict(problem=dimensions(row, 'MNK'), pred_pct=outside, meas_pct=measured, stratum=row['stratum']))
            residual = log_error(price, measured) / math.hypot(.01, float(row['noise_pct']) / 100)
            costs.append(math.hypot(1, residual) - 1)
            errors = tuple(abs(log_error(value, measured)) for value in (price, outside, 0.))
            for group in ('all', row['stratum']):
                groups[group].append(errors)
        near(panel, dict(cost=math.fsum(costs)))
        for group, items in groups.items():
            inside, outside, zero = map(median, zip(*items))
            if group == 'all':
                near(panel, dict(pooled_lopo=outside, pooled_in_sample=inside, pooled_zero=zero))
            else:
                near(panel['gate'][group], dict(n=len(items), problems=len(items), zero=zero, lopo=outside,
                                                in_sample=inside, priced=outside < zero))
        print(label, 'cost and pooled LOPO', round(panel['cost'], 6), round(panel['pooled_lopo'], 6))
    choice = min(result['variants'], key=lambda name: (result['variants'][name]['pooled_lopo'], name))
    near(result, dict(selected=choice, gate=result['variants'][choice]['gate']))
    near(result['constants'], result['variants'][choice]['constants'])
    require(not result['gate']['G']['priced'] and result['ws_probe_us'] == 0, 'unsupported regime')


def transfer(target, result, forecast, revision=EFREEZE, path_name=EPRICES, prefix=''):
    source = published('graph-mag-2', revision)
    _, expected, _ = holdout(target)
    pool = {mid: row for mid, row in expected.items() if row['family'] == 'streamk+ws'}
    table = keyed(source.csv(path_name).values(), 'mid')
    require(len(pool) == 52 and [(key,) for key in pool] == list(table), 'E SK support')
    settings = result['constants'] | dict(ws_probe_us=result['ws_probe_us'])
    old = json.loads(source.text(PRIOR), object_pairs_hook=unique)['constants']['ws_probe_us']['value']
    previous = NEUTRAL | forecast['phase2_constants'] | dict(ws_probe_us=old)
    coverage = Counter()
    with load(source) as graph:
        for mid, row in pool.items():
            saved = table[mid,]
            (base, _), (after, _) = pair(graph, cell_of(row, False), row['base_edit'], row['edit'])
            incremental = base.get('TPS') == 'SK'
            cell = base if incremental else after
            path = graph.streamk_structure(cell)
            group = classify(cell, path)
            enabled = result['gate'][group]['priced']
            clock = float(row['base_us'])
            if incremental:
                anchor, = re.findall(r'(?:^|;)anchor_A_us=([^;]+)', row['tags'])
                clock = float(anchor)
            queue = not incremental and bool(after.get('WQS'))
            exact(saved, arch=row['arch'], family=row['family'], case=row['case'], solution=row['solution'],
                  problem='|'.join(row['problem']), macro_key='|'.join(keys(row).tile), kind='ws' if incremental else 'sk',
                  wqs=int(queue), stratum=group, depth=depth(cell, path), refused='', **{prefix + 'gate_priced': int(enabled)})
            near(float(saved['base_us']), clock)

            def price(params, anchor):
                main = estimate(cell, path, params, anchor, queue)
                if incremental:
                    plus = estimate(cell, path, params, anchor, True)
                    return 100 * (plus - main) / (100 + main)
                return main

            for mode, anchor in [('anchored', clock), ('structure', None)]:
                value = price(settings, anchor)
                close(float(saved[f'{prefix}p3_{mode}_pct']), value, mid, 5.01e-7)
                close(float(saved[f'{prefix}p3_gated_{mode}_pct']), value if enabled else 0., mid, 5.01e-7)
            close(float(saved['phase2model_anchored_pct']), price(previous, clock), mid, 5.01e-7)
            coverage[group, int(enabled), int(float(saved[prefix + 'p3_gated_anchored_pct']) != 0)] += 1
    print('E 52 rows: stratum, gate, nonzero', dict(coverage))


def audit(target):
    result, design, actual = records(target)
    source = published('graph-mag-2', FREEZE)
    forecast = json.loads(source.text(FROZEN), object_pairs_hook=unique)
    kernels = keyed(source.csv(P3).values(), 'cell')
    structures = {}
    with load(source) as graph:
        for key, row in design.items():
            cell = config(row, kernels[row['src_cell'],])
            _, (updated, _) = pair(graph, cell, change=ARM)
            path = graph.streamk_structure(updated)
            exact(row, grid=path['grid_used'], stratum=classify(updated, path), iters=path['iters'], tiles=path['tiles'])
            structures[key] = updated, path
    controls(design, forecast, structures)
    folds(result, design, actual, structures)
    transfer(target, result, forecast)
    return forecast, design, actual, structures


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('revision')
    audit(published('graph-mag-2', parser.parse_args().revision))
