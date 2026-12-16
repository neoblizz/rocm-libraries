#!/usr/bin/env python3
"""Usage: codex_review_mag.py [ID_FREEZE_REV] — offline price and identifiability audit, no fitting."""

import argparse
from collections import Counter, defaultdict
from hashlib import sha256
import json
import math
import re
from statistics import median
import subprocess

import numpy as np

from codex_review_corebounds import features
from codex_review_corefolds import cell_of, load
from codex_review_corev3 import identifiers, unique
from codex_review_disjoint import HISTORY, historical
from codex_review_graphrows import ROOT, Snapshot, exact
from codex_review_queue import require


DESIGN = 'data/graph_mag_idset_gfx1201.csv'
PROBES = 'data/graph_mag_probe_gfx1201.csv'
FREEZE = 'graph/edits/graph-mag-id-frozen.json'
TRIPLE = ('kappa_camp', 'rho0', 'I0')
PEER = {(4352, 128, 16384), (3968, 128, 15872)}


def digest(snapshot, path):
    blob = subprocess.check_output(['git', 'show', f'{snapshot.rev}:polymorphic-tensile/{path}'], cwd=ROOT)
    return sha256(blob).hexdigest()


def by_id(rows):
    indexed = {row['cell_id']: row for row in rows}
    require(len(indexed) == len(rows) == 108 and all(indexed), 'incomplete/duplicate ID set')
    return indexed


def dimensions(row, fields):
    require(all(re.fullmatch('[1-9][0-9]*', row[key]) for key in fields), ('invalid dimensions', fields))
    return tuple(int(row[key]) for key in fields)


def project(base):
    paths = subprocess.check_output(['git', 'ls-tree', '-r', '--name-only', base.rev, '--', 'data', 'bench', 'graph'],
                                    text=True, cwd=ROOT / 'polymorphic-tensile').splitlines()
    triples, files, aggregates = set(), 0, 0
    for path in paths:
        if not path.endswith('.csv'):
            continue
        rows = base.csv(path)
        header = next(iter(rows.values()))
        candidates = ('M N K', 'm n k', 'N_out tokens K')
        fields = next((name.split() for name in candidates if set(name.split()) <= header.keys()), None)
        if not fields:
            continue
        files += 1
        for line, row in rows.items():
            if path == 'data/graph_edit_uso_gfx1201.csv' and row['row_kind'] == 'POPULATION' and 2 <= line <= 6:
                require(all(row[key] == '' for key in fields), (path, line))
                aggregates += 1
            elif path == 'data/su0_decisions_gfx1201.csv' and 2 <= line <= 5:
                require(all(row[key] == '*' for key in fields), (path, line))
                aggregates += 1
            else:
                triples.add(dimensions(row, fields))
    require((files, aggregates, len(triples), len(weights(triples))) == (61, 9, 1029, 398), 'historical CSV frame')
    groups, pins = historical()
    extended = {problem.mnk for problem in set.union(*groups.values())}
    require(extended <= triples, 'full historical menus not contained in CSV frame')
    print('CSV files/aggregate rows/problems/weights; extended triples', files, aggregates, len(triples),
          len(weights(triples)), len(extended))
    return triples, pins


def weights(shapes):
    return {(height, depth) for height, _, depth in shapes}


def disjoint(left, right):
    swapped = {(width, height, depth) for height, width, depth in left}
    require(left and right and not (left | swapped) & right and not weights(left) & weights(right), 'overlap')


def design(snapshot):
    require(digest(snapshot, DESIGN) == 'db90561d74c93cafe3d6b7624a8f9c3eb639eca77ecf8d686605567ab37ef3ec',
            'design drift')
    rows = by_id(snapshot.csv(DESIGN).values())
    history, pins = project(Snapshot(HISTORY))
    shapes = {dimensions(row, 'MNK') for row in rows.values()}
    require(len(shapes) == 76 and len(weights(shapes)) == 16, 'ID problem frame')
    disjoint(shapes, history)
    disjoint(PEER, history)
    disjoint(shapes, PEER)
    print('ID problems/weights', len(shapes), len(weights(shapes)), 'peer', len(PEER), 'cross-operand only',
          sorted(weights(shapes) & {(width, depth) for _, width, depth in history}))
    return rows, pins


def pair(model, cell, reference='', change='add_node(USO,mode=1)'):
    base, _, refused = model.apply_edit(cell, model.parse_edit(reference))
    edit, _, more = model.apply_edit(base, model.parse_edit(change))
    require(not refused and not more, (refused, more))
    return [(arm, model.mechanism_state(arm)) for arm in (base, edit)]


def level(state, constants):
    amplitude, knee, decay = (constants[name] for name in TRIPLE)
    ratio = state['rho'] / knee
    fraction = decay / (decay + state['iters_per_wg'])
    exposure = amplitude * fraction * features(state)[0]
    before = ratio ** 4
    after = (ratio * (1 + exposure)) ** 4
    active = after / (1 + after)
    gain = active * exposure / (1 + exposure)
    gradient = np.array([gain, before / (1 + before) - active, gain * (1 - fraction)])
    return (math.log1p(after) - math.log1p(before)) / 4, gradient


def contrast(model, arms, constants, term=None):
    def price(cell, state):
        terms, _ = model.log_cost(cell, constants, st=state)
        return terms[term] if term else sum(terms.values())

    return price(*arms[1]) - price(*arms[0])


def derivative(model, arms, constants):
    def compiled(**changes):
        return contrast(model, arms, constants | changes, 'CHANNEL_CAMPING')

    before, left = level(arms[0][1], constants)
    after, right = level(arms[1][1], constants)
    require(abs(compiled() - (after - before)) < 1e-12, 'camping level mismatch')
    step = 1e-5
    slopes = []
    for name in TRIPLE:
        samples = [compiled(**{name: constants[name] * math.exp(direction * step)}) for direction in (-1, 1)]
        slopes.append((samples[1] - samples[0]) / (2 * step))
    error = max(abs(right - left - slopes))
    require(error < 1e-8, 'log-parameter gradient mismatch')
    return right - left, error


def report(label, rows):
    matrix = np.array(rows)
    singular = np.linalg.svd(matrix, compute_uv=False)
    rank = np.linalg.matrix_rank(matrix, tol=1e-10)
    print(label, 'rows/moving/rank', len(rows), sum(np.linalg.norm(matrix, axis=1) > 1e-10), rank,
          'singular values', np.round(singular, 7), 'condition', round(singular[0] / singular[-1], 2) if rank == 3 else '-')
    return rank


def roof():
    base = Snapshot(HISTORY)
    edges = {row['id']: row for row in json.loads(base.text('graph/graph-v2.json'))['edges']}
    for term in ('CHANNEL_CAMPING', 'WG_SPAN_PENALTY'):
        require('phi' in edges[f'perf:{term}->TIME']['magnitude']['form'], term)
    prices = identifiers(base, 'eval/predictions')
    with load(base) as model:
        constants = model.load_constants(None)
        legacy = 100 * model.phi(1, 1) * .5
        compiled = 100 * math.expm1(model.roof_log(1, .5))
        require(legacy == 25 and abs(compiled - 100 * ((97 / 32) ** .25 - 1)) < 1e-12, 'isolated roof')
        print('isolated legacy/compiled/gap pp', legacy, compiled, compiled - legacy)
        diffs, by_iters = {}, defaultdict(list)
        for mid, row in identifiers(base, 'measurements').items():
            if prices[mid]['usable'] != '1' or prices[mid]['family'] != 'su_removal':
                continue
            arms = pair(model, cell_of(row, False), row['base_edit'], row['edit'])
            compiled = 100 * math.expm1(contrast(model, arms, constants, 'CHANNEL_CAMPING'))
            levels = []
            for _, state in arms:
                weight = model.phi(state['rho'], constants['rho0']) * model.sigma(state['iters_per_wg'], constants['I0'])
                levels.append(1 + constants['kappa_camp'] * weight * features(state)[0])
            diffs[mid] = compiled - 100 * (levels[1] / levels[0] - 1)
            by_iters[arms[0][1]['iters_per_wg']].append(derivative(model, arms, constants)[0])
        require(len(diffs) == 602, len(diffs))
        biggest = max(diffs, key=lambda key: abs(diffs[key]))
        print('fixed historical camping contrasts, changed >1e-6 pp / median absolute pp / max signed at ID',
              sum(abs(value) > 1e-6 for value in diffs.values()), median(map(abs, diffs.values())), diffs[biggest], biggest)
        report('historical', sum(by_iters.values(), []))
        require(all(np.linalg.matrix_rank(bucket, tol=1e-10) <= 2 for bucket in by_iters.values()), 'confounding')
        print('single-iteration-count strata with rank <=2', len(by_iters))


def launch(descriptor, probe, window):
    exact(descriptor, layout='TN', batch=1)
    exact(probe, complete=1, why='', heur_off=probe['pin'], su_ON=0, shift_ON=0, map_ON=0, args_only_stagger_differs=1)
    require(re.fullmatch('0|[1-9][0-9]*', probe['pin']), 'missing index')
    height, width, depth = dimensions(descriptor, 'MNK')
    tile0, tile1, step, prefetch = dimensions(probe, ('MT0', 'MT1', 'DU', 'PGR'))
    groups, occupancy = dimensions(probe, ('gsu', 'occupancy'))
    word = int(probe['iarg_low16_OFF'])
    require(0 < word < 65536 and groups == word & 255, 'GSU')
    require(f'_MT{tile0}x{tile1}x{step}_' in probe['kernel'] and f'_PGR{prefetch}_' in probe['kernel'], 'tile')
    exact(probe, grid=math.ceil(height / tile0) * math.ceil(width / tile1) * groups)
    cell = dict(arch='gfx1201', M=height, N=width, K=depth, batch=1, transA='T', transB='N', layoutA='natural',
                dtype=descriptor['dtype'], bpe_d=int(descriptor['bpe_d']), MT0=tile0, MT1=tile1, DU=step,
                PGR=prefetch, SU=int(probe['su_OFF']), shift=int(probe['shift_OFF']), mapping=int(probe['map_OFF']))
    if window == 'probe':
        cell.update(WGM=int(probe['wgm']), resident_wg=32 * occupancy, GSU=groups, GSUC=word >> 15)
    return cell


def frozen(snapshot):
    rows, pins = design(snapshot)
    require(digest(snapshot, FREEZE) == 'd6ae55fd911618444ca7abc812b4f2077fbebf5a857c8dc6f2f61d9f3abc6c2b',
            'forecast drift')
    probes = by_id(snapshot.csv(PROBES).values())
    manifest = json.loads(snapshot.text(FREEZE), object_pairs_hook=unique)
    cells = by_id(manifest['cells'])
    require(rows.keys() == probes.keys() == cells.keys() and manifest['edit'] == 'add_node(USO,mode=1)', 'ID drift')
    paths = dict(id_set=DESIGN, probe=PROBES, constants_v2='graph/constants-v2.json', graph_core='tools/graph_core.py')
    require(manifest['inputs'] == {key: dict(path=path, sha256=digest(snapshot, path)) for key, path in paths.items()},
            'ID manifest')
    require(manifest['inputs']['graph_core']['sha256'] == '2c6d02f0d8fd76644f37537a59fcc797b95b7f92f82b81f10d37028ae0ad6c32',
            'unreviewed evaluator')
    core = Snapshot(HISTORY)
    prior_hash = digest(core, paths['graph_core'])
    require(prior_hash == '85bd6a92b362d0a7dd9464706941f6ce08a1fbd11934399c6d8044feb44c6762', 'prior evaluator')
    print('recorded parent', manifest['model_commit'][:11], 'pre-edit/evaluator SHA256', prior_hash[:16],
          digest(snapshot, paths['graph_core'])[:16])
    print('distinct indices / reused indices / cells using old index', len({pr['pin'] for pr in probes.values()}),
          len({pr['pin'] for pr in probes.values() if ('gfx1201', pr['pin']) in pins}),
          sum(('gfx1201', pr['pin']) in pins for pr in probes.values()))
    print('GSU/occupancy/WGM', Counter((pr['gsu'], pr['occupancy'], pr['wgm']) for pr in probes.values()))
    slopes, errors, changes = defaultdict(list), [], Counter()
    with load(snapshot) as model:
        settings = manifest['constants']
        calibrated = json.loads(snapshot.text(paths['constants_v2']))['constants']
        require(settings['priors'] == model.load_constants(None) and settings['phase1_calibrated'] ==
                settings['priors'] | {key: rec['value'] for key, rec in calibrated.items()}, 'constants drift')
        for cid, row in rows.items():
            record = cells[cid]
            require(record['priced'] is True and all(record[key] == row[key] for key in ('rho_band', 'token_band', 'k_band')), cid)
            prices = {}
            for window in ('primary', 'probe'):
                arms = pair(model, launch(row, probes[cid], window))
                for label, (_, state) in zip(('base', 'edited'), arms, strict=True):
                    brief = record['state'][window][label]
                    require(len(brief) == 9 and brief == {name: state[name] for name in brief} | {'rho': round(state['rho'], 4)}, cid)
                for name, constants in settings.items():
                    prices[f'{name}/{window}'] = round(100 * math.expm1(contrast(model, arms, constants)), 6)
                    gradient, error = derivative(model, arms, constants)
                    slopes[name, window, 'all'].append(gradient)
                    slopes[name, window, row['rho_band']].append(gradient)
                    errors.append(error)
            require(record['pred_pct'] == prices, cid)
            for name in settings:
                changes[name] += prices[f'{name}/primary'] != prices[f'{name}/probe']
    print('verified forecasts / max centered difference error / window price changes', len(errors), max(errors), changes)
    gap = Counter()
    with load(core) as previous:
        for cid, row in rows.items():
            for window in ('primary', 'probe'):
                arms = pair(previous, launch(row, probes[cid], window))
                for name, constants in settings.items():
                    old = round(100 * math.expm1(contrast(previous, arms, constants)), 6)
                    gap[name, window] += old != cells[cid]['pred_pct'][f'{name}/{window}']
    print('using pre-edit evaluator instead of manifest SHA changes', gap)
    for key, values in sorted(slopes.items()):
        if key[1] == 'primary' or key[2] == 'all':
            report('/'.join(key), values)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('freeze', nargs='?', default='d2d1e99a1d7')
    args = parser.parse_args()
    roof()
    frozen(Snapshot(args.freeze))
