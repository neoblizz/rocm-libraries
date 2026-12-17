#!/usr/bin/env python3
"""Usage: codex_review_mall4.py MAG_REV — check the frozen M1 paths and a fixed-coefficient edge cut."""

import argparse
from collections import Counter, defaultdict
import json
import math
from pathlib import Path
from statistics import median

from codex_review_corebounds import features
from codex_review_corefolds import load
from codex_review_graphrows import exact
from codex_review_holdout4 import SPLIT, WIDTH, holdout
from codex_review_id4 import near, timeline
from codex_review_identity4 import LABELS, LIBRARY, geometry
from codex_review_library import unique
from codex_review_mag import contrast, digest, launch, pair
from codex_review_mag_id import support
from codex_review_phase3 import keyed
from codex_review_pub4 import ancestor, published
from codex_review_queue import require
from codex_review_r2pins import metadata
from codex_review_support4 import archive, collisions, keys


DESIGN = '0977b4d0bea'
FREEZE = 'c7fa8405e8d'
PLAN = 'data/graph_mag2_m1_set_gfx1201.csv'
PROBE = 'data/graph_mag2_m1_probe_gfx1201.csv'
CELLS = 'data/graph_mag2_m1_cells_gfx1201.csv'
FROZEN = 'graph/edits/graph-mag2-m1-frozen.json'
LOCK = '439a55c26ed2c13020baddbffbbe5001d92966235dc389615efbc2d2edbb6e50'


def stage(target):
    source = published('graph-mag-2', FREEZE)
    require(ancestor(source.rev, target.rev) and digest(target, FROZEN) == LOCK, 'wrong freeze')
    timeline(target, ((DESIGN, (PLAN,)), (FREEZE, (PROBE, FROZEN))))
    forecast = json.loads(source.text(FROZEN), object_pairs_hook=unique)
    for record in forecast['inputs'].values():
        require(digest(source, record['path']) == record['sha256'], 'stale source')
    require(forecast['inputs']['split_E']['path'] == SPLIT, 'wrong E')
    plan, probes = (keyed(source.csv(path).values(), 'cell_id') for path in (PLAN, PROBE))
    require(len(plan) == 22 and list(plan) == list(probes) == [(row['cell_id'],) for row in forecast['cells']],
            'incomplete or reordered frame')
    return source, forecast, plan, probes


def binding(target, plan, probes, library):
    _, held, _ = holdout(target)
    pool = {mid: keys(row) for mid, row in held.items()}
    actual = {cid: row | dict(arch='gfx1201', solution=row['pin'], dtype=plan[cid]['dtype'])
              for cid, row in probes.items()}
    require(not collisions(actual, pool), 'E exposure')
    old = {int(row['solution']) for row in held.values() if row['arch'] == 'gfx1201' and row['solution']}
    pins = {int(row['pin']) for row in probes.values()}
    records = metadata(library, old | pins | {10424})
    for field in ('kernelName', 'solutionUid'):
        require(not {records[pin][field] for pin in pins} & {records[pin][field] for pin in old | {10424}},
                'identity overlap')
    groups = defaultdict(list)
    for label, row in actual.items():
        exact(row, complete=1, admitted=1, e_kernel=0)
        record = records[int(row['pin'])]
        mapping = record['sizeMapping']
        exact(row, kernel=record['kernelName'], dtype=LABELS[record['problemType']['aType']], **geometry(record),
              wgm=mapping['workGroupMapping'], occupancy=mapping['CUOccupancy'], PGR=mapping['PrefetchGlobalRead'])
        require(tuple(map(int, (row['MT0'], row['MT1'], row['DU']))) != (96, 128, 64), 'peer R macro')
        descriptor = plan[label]
        if descriptor['shape'].startswith('tier-'):
            groups[descriptor['dtype'], descriptor['N'], descriptor['K']].append(row['pin'])
    require(len(groups) == 9 and all(len(group) == 2 for group in groups.values()), 'not nine pairs')
    print('ID', len(pins), 'reference indices; same-pin pairs', sum(len(set(group)) == 1 for group in groups.values()),
          'different pins', [group for group in groups.values() if len(set(group)) > 1])


def size(cell):
    rows, cols, depth = (cell[key] for key in 'MNK')
    return cell['batch'] * ((rows * WIDTH[cell['dtype']] + cols * WIDTH[cell.get('dtypeB') or cell['dtype']])
                            * depth + rows * cols * cell['bpe_d'])


def bandwidth(cell):
    return cell.get('cache') != 'cold' and cell['arch'] == 'gfx1201' and size(cell) <= 64 * 2**20


def estimate(model, arms, params):
    cell, state = arms[0]
    resident = bandwidth(cell)
    near(state['regime'], dict(bytes=size(cell), mall_resident=resident))
    ratio = state['rho'] / params['rho0'] / (params['mall_bw_ratio'] if resident else 1)
    levels = []
    for _, info in arms:
        penalty = params['kappa_camp'] * features(info)[0] / (1 + info['iters_per_wg'] / params['I0'])
        levels.append(math.log1p((ratio * (1 + penalty)) ** 4) / 4)
    log_ratio = levels[1] - levels[0]
    near(contrast(model, arms, params), log_ratio, 'camping-only USO contrast')
    return log_ratio


def objective(model, settings):
    rows = support(archive())
    costs = Counter()
    for row in rows.values():
        arms = pair(model, launch(row['design'], row['probe'], 'primary'))
        for name, config in settings.items():
            price = estimate(model, arms, model.load_constants(None) | config['constants'])
            residual = (price - math.log1p(row['observed'] / 100)) / math.hypot(row['floor'] / 100, .01)
            costs[name] += math.hypot(1, residual) - 1
    for name, config in settings.items():
        near(costs[name], config['cost'], name)
        require(config['at_bound']['I0'] == 'upper', 'claimed knee bound')
    print('old ID costs on', len(rows), {name: round(cost, 6) for name, cost in costs.items()})


def threshold(model, template):
    for batch, depth in [(1, 7168), (2, 3072)]:
        for offset in (-1, 0, 1):
            for cache in ('warm', 'cold'):
                cell = template | dict(M=2048, N=2048, K=depth + offset, batch=batch, cache=cache)
                expected = 64 * 2**20 + 8192 * batch * offset
                require(size(cell) == expected, 'bad byte control')
                near(model.regime(cell), dict(bytes=expected, mall_resident=cache == 'warm' and offset <= 0))
    for invalid in ('colD', 'uncertain', True):
        try:
            model.regime(template | dict(cache=invalid))
        except ValueError:
            continue
        raise ValueError('bad cache tag accepted')


def audit(target, library):
    source, forecast, plan, probes = stage(target)
    binding(target, plan, probes, library)
    with load(source) as model, load(archive()) as old:
        objective(model, forecast['constants'])
        params = {key: model.load_constants(None) | record['constants']
                  for key, record in forecast['constants'].items()}
        deltas = defaultdict(list)
        for expected in forecast['cells']:
            key = expected['cell_id'],
            descriptor, probe = plan[key], probes[key]
            cell = launch(descriptor, probe, 'primary')
            arms = pair(model, cell)
            original, clamped = [state for _, state in arms]
            predictions = {name: estimate(model, arms, values) for name, values in params.items()}
            near(expected, dict(pin=int(probe['pin']), mall_resident=bandwidth(cell), ws_mib=round(size(cell) / 2**20, 2),
                 D_g_off=original['D_g'], D_g_on=clamped['D_g'], S_off=original['S'], R=original['R'],
                 rho=round(original['rho'], 4), pred_pct={name: round(100 * math.expm1(value), 4)
                                                        for name, value in predictions.items()}))
            cut = params['tier'] | dict(mall_bw_ratio=1.)
            removed = estimate(model, arms, cut)
            near(removed, contrast(old, pair(old, cell), cut), 'legacy price')
            near(removed, estimate(model, pair(model, cell | {'cache': 'cold'}), params['tier']), 'cold')
            shift = 100 * (math.expm1(predictions['tier']) - math.expm1(removed))
            if not bandwidth(cell):
                near(shift, 0.)
            elif removed > 0:
                require(shift < 0, 'wrong sign')
            deltas[bandwidth(cell)].append(shift)
        threshold(model, launch(next(iter(plan.values())), next(iter(probes.values())), 'primary'))
        for resident, group in deltas.items():
            print('resident', resident, 'rows', len(group), 'min median max change pp',
                  *(round(value, 7) for value in (min(group), median(group), max(group))))
    return forecast


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('revision')
    parser.add_argument('--library', type=Path, default=LIBRARY)
    args = parser.parse_args()
    audit(published('graph-mag-2', args.revision), args.library)
