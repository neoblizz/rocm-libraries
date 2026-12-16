#!/usr/bin/env python3
"""Usage: codex_review_tier3.py MAG_REV SERVICE_REV — replay the split freeze without timing or fitting."""

import argparse
from collections import Counter
from datetime import datetime
import json
import math
import subprocess

from codex_review_corefolds import cell_of, load, prices
from codex_review_disjoint import HISTORY
from codex_review_graphrows import ROOT, Snapshot, exact
from codex_review_mag import DESIGN, PEER, PROBES, TRIPLE, digest, dimensions, pair, project, weights
from codex_review_mag_guard import MANIFEST, reader
from codex_review_mag_id import FIT, binding, close
from codex_review_mag_raw import INPUTS
from codex_review_pub3 import before, introduced
from codex_review_queue import require


PLAN = 'data/graph_mag_split_set_gfx1201.csv'
PROBE = 'data/graph_mag_split_probe_gfx1201.csv'
FREEZE = 'graph/edits/graph-mag-split-frozen.json'
CODE = 'tools/graph_mag_split.py'
DRIVER = 'bench/gfx1201/graph_mag_split.sh'
PRIOR = 'graph/constants-v2.json'
CORE = 'tools/graph_core.py'
LOCK = '597b71776385ec200b7317c69b1ece49571324523664e198c895c62f92552910'
FREEZE_TIME = '2026-12-16T13:14:56-08:00'
REMOTE = {'measure': '2077b5ef50ddb1a0846e6e2b30714b041e1b25d209a7204ef99a10b2bf437230',
          'gate': 'a4012e7ca131a52153ca1ef9df2e42c18f34c2a3c3ae5aa3455da261c3840216',
          'service': 'ba26d8eb35199299494c3836008c15a09d006c25f825e4251c892529951e7f28'}
ARMS = {'uso1': 1, 's2': 2, 's4': 4, 's8': 8}
LIMIT = 8 * 2**20


def committed(snapshot):
    authored, recorded = subprocess.check_output(
        ['git', 'show', '-s', '--format=%aI %cI', snapshot.rev], cwd=ROOT, text=True).split()
    require(authored == FREEZE_TIME and digest(snapshot, FREEZE) == LOCK, 'split freeze identity')
    if snapshot.rev == '960f6e755f451e0f833a8d82a48a20ce9134c58c':
        require(recorded == FREEZE_TIME, 'original split publication time')
    else:
        before(Snapshot('faae7cef967'), snapshot)
        require(datetime.fromisoformat(recorded) >= datetime.fromisoformat(authored), 'invalid replay date')
    return datetime.fromisoformat(FREEZE_TIME)


def archive(snapshot):
    freeze = introduced(snapshot, FREEZE)
    before(introduced(snapshot, FIT), freeze)
    require(digest(freeze, FREEZE) == LOCK, 'split freeze drift')
    stored = json.loads(freeze.text(FREEZE))
    require(all(introduced(snapshot, path).rev == freeze.rev for path in (PLAN, PROBE)), 'set/probe publication')
    require(digest(freeze, DRIVER) == '3f75c6f81b2db08c0b78e20d6cc16db477b7bedf989c69c7cda3064255d988c3', 'driver')
    paths = dict(split_set=PLAN, probe=PROBE, constants_v2=PRIOR, id_constants=FIT, graph_core=CORE, graph_mag_split=CODE)
    require(stored['inputs'] == {name: binding(freeze, path) for name, path in paths.items()}, 'freeze inputs')
    require(all(digest(freeze, path) == INPUTS[path] for path in (DESIGN, PROBES)), 'ID inputs')
    require(digest(freeze, CORE) == digest(introduced(snapshot, FIT), CORE) and
            digest(freeze, PRIOR) == digest(Snapshot(HISTORY), PRIOR), 'reference model')
    plan = {row['cell_id']: row for row in freeze.csv(PLAN).values()}
    probes = {row['cell_id']: row for row in freeze.csv(PROBE).values()}
    require(len(freeze.csv(PLAN)) == len(freeze.csv(PROBE)) == len(plan) == len(probes) == len(stored['cells']) == 7
            and plan.keys() == probes.keys(), 'coverage')
    print('freeze', freeze.rev[:11], committed(freeze).isoformat(), '6 SHA inputs and driver verified')
    return freeze, stored, plan, probes


def reservations(freeze, service, plan, probes):
    explicit, _ = project(Snapshot(HISTORY))
    with reader(freeze, ('graph_core', 'graph_mag_design'), ()) as (design, _):
        design.PT = str(ROOT / 'polymorphic-tensile')
        design.BASE_REF = HISTORY
        history, reserved, _, _, manifest, count = design.used_problems()
        require(manifest == MANIFEST and count == 185 and explicit <= history, 'history frame')
    for name, checksum in REMOTE.items():
        path = f'graph/codex-2/{name}.txt'
        require(digest(service, path) == checksum, path)
        bound = Counter(tuple(map(int, line.split()[3:6])) for line in service.text(path).splitlines()
                        if line.startswith('BIND '))
        require(bound == ({} if name == 'service' else {shape: 2 for shape in PEER}), ('bindings', name))
    previous = PEER | {dimensions(row, 'MNK') for row in freeze.csv(DESIGN).values()}
    history |= previous | {(width, height, depth) for height, width, depth in previous}
    reserved |= weights(history) | {(width, depth) for _, width, depth in history}
    shapes = {dimensions(row, 'MNK') for row in plan.values()}
    require(len(shapes) == 7 and len(weights(shapes)) == 6 and not history & shapes and not weights(shapes) & reserved,
            'problem or TN weight collision')
    other = {(width, depth) for _, width, depth in shapes} & reserved
    prior_pins = {row['pin'] for row in freeze.csv(PROBES).values()}
    common = Counter(row['pin'] for row in probes.values() if row['pin'] in prior_pins)
    print('7 distinct problems, 6 weights; reserved N,K pairs', sorted(other), 'ID pin hits', dict(common))


def workspace(row, split):
    return 4 * split * int(row['M']) * int(row['N'])


def action(split):
    split_edit = f';add_node(SummationSplit,g={split},GSUC=0,GA=2)' if split > 1 else ''
    return 'add_node(USO,mode=1)' + split_edit


def problem(row, probe):
    cell = dict(arch='gfx1201', layoutA='natural', transA='T', transB='N', dtype='f16', batch=1, bpe_d=2)
    cell.update({field: int(row[field]) for field in 'MNK'})
    cell.update({field: int(probe[field]) for field in ('MT0', 'MT1', 'DU', 'PGR', 'shift')})
    return dict(cell, WGM=int(probe['wgm']), SU=int(probe['su']), mapping=int(probe['map']))


def constants(freeze, model):
    arch = model.ARCH['gfx1201']
    require(arch['dram_gbs'] == 640 and arch['l2_mb'] * 2**20 == LIMIT, 'hardware constants')
    base = model.load_constants(None)
    base.update({name: record['value'] for name, record in json.loads(freeze.text(PRIOR))['constants'].items()})
    triple = json.loads(freeze.text(FIT))['windows']['primary']['constants']
    require(tuple(triple) == TRIPLE and base['reduce_eff'] == 1, 'coefficient set')
    return {'phase1_calibrated': base, 'id_triple': base | triple}


def price(model, cell, split, coefficients, anchor=None):
    (base, _), (edited, _) = pair(model, cell, change=action(split))
    original, state = model.log_cost(base, coefficients, anchor)
    changed, target = model.log_cost(edited, coefficients, anchor)
    require(state['g'] == 1 and target['g'] == split and original.keys() == changed.keys(), 'split closure')
    estimate = state['regime']['t_est_us']
    require(estimate == target['regime']['t_est_us'] and estimate > 0, 'structure anchor')
    duration = estimate if anchor is None else anchor
    require(math.isfinite(duration) and duration > 0, 'time anchor')
    space = workspace(cell, split)
    reduction = math.log1p(2 * space * coefficients['reduce_eff'] / (640000 * duration)) if split > 1 else 0.
    close(changed['REDUCTION_TRAFFIC'], reduction, 'latency in us')
    terms = {name: value - original[name] for name, value in changed.items()}
    effect = -reduction if space <= LIMIT else 0.
    gated = terms | {'REDUCTION_TRAFFIC': reduction + effect}
    return {'E0': terms, 'E1': gated}, estimate, effect


def profile(freeze, stored, plan, probes):
    require(stored['edits'] == {arm: action(split) for arm, split in ARMS.items()}, 'actions')
    changes, increments = [], []
    with load(freeze) as model:
        settings = constants(freeze, model)
        for key, record in zip(plan, stored['cells'], strict=True):
            row, probe = plan[key], probes[key]
            height, width, depth = dimensions(row, 'MNK')
            sizes = {split: workspace(row, split) for split in (2, 4, 8)}
            onset = next((split for split, size in sizes.items() if size > LIMIT), 0)
            exact(row, dtype='f16', layout='TN', l2_onset_g=onset, cell_id=f'sp-f16-{height}x{width}x{depth}',
                  **{f'ws_g{split}_mib': size / 2**20 for split, size in sizes.items()})
            exact(probe, complete=1, why='')
            require({field: value for field, value in record.items() if field != 'arms'} ==
                    dict(cell_id=key, M=height, N=width, K=depth, pin=int(probe['pin']), l2_onset_g=onset), key)
            require(list(record['arms']) == list(ARMS), 'missing or duplicate arm')
            previous = 0.
            for arm, split in ARMS.items():
                prices, terms, effects = {}, {}, set()
                for label, coefficients in settings.items():
                    result, estimate, effect = price(model, problem(row, probe), split, coefficients)
                    effects.add(effect)
                    for method, values in result.items():
                        name = f'{label}/{method}'
                        prices[name] = round(100 * math.expm1(math.fsum(values.values())), 6)
                        terms[name] = {field: round(value, 6) for field, value in values.items() if abs(value) > 1e-12}
                close(record['arms'][arm], dict(edit=action(split), structure_pct=prices, terms=terms,
                                                t_est_us=round(estimate, 3)), (key, arm))
                require(len(effects) == 1, 'model-specific gate effect')
                if split > 1:
                    changes.append(effect)
                    increments.append(effect - previous)
                previous = effect
    counts = Counter('larger' if gap > 0 else 'smaller' if gap < 0 else 'unchanged' for gap in increments)
    require(counts == dict(larger=5, smaller=10, unchanged=6) and changes.count(0.) == 11, 'gate effects')
    print('112 prices and term maps; split effects negative/equal', len(changes) - changes.count(0.), changes.count(0.),
          'gap changes', dict(counts), 'largest relative cut %', round(100 * math.expm1(min(changes)), 6))


def background(freeze):
    meta = 'graph/eval/graph-mag-predictions.json'
    require(digest(freeze, meta) == 'd6050caf81912a9b15d9c675c9fa69efe5e7a516549b287a2db9542fa2a87a7c', 'LOCO drift')
    metadata = json.loads(freeze.text(meta))
    require(metadata['measurements'] == binding(freeze, 'graph/measurements.csv'), 'menu drift')
    fold, = [item for item in metadata['folds'] if item['fold'] == 'LOCO:option_b']
    purged = fold['arms']['anchored']
    require(purged['n_fit'] == 785 and fold['purged_same_problem'] == 58, 'fold mask')
    rows = [row for row in freeze.csv('graph/measurements.csv').values() if row['case'] == 'option_b']
    require(len({row['mid'] for row in rows}) == len(rows) == 12, 'option_b menu')
    groups = Counter()
    with load(freeze) as model:
        old = constants(freeze, model)['id_triple']
        new = old | {'kappa_reuse': purged['constants']['kappa_reuse']}
        require(old['kappa_reuse'] == .013863377925316552 and new['kappa_reuse'] == 1.283897930252062e-23,
                'unexpected background')
        for row in rows:
            exact(row, valid='yes', exclude='')
            require('null_failed' not in row['tags'], 'not a training label')
            arms = pair(model, cell_of(row, True), row['base_edit'], row['edit'])
            excess = [state['reuse_excess'] for _, state in arms]
            ratios = [state['regime']['rho'] / old['rho0'] for _, state in arms]
            require(ratios[0] == ratios[1] > 0, 'regime changed')

            def contribution(coefficients):
                terms = [math.log1p((ratios[0] * (1 + coefficients['kappa_reuse'] * value)) ** 4) / 4
                         for value in excess]
                return terms[1] - terms[0]

            change = contribution(new) - contribution(old)
            forecast = prices(model, row, True)
            close(forecast(new) - forecast(old), change, row['mid'])
            require(change * (excess[0] - excess[1]) > 0 or change == 0 and excess[0] == excess[1], 'sign')
            groups[row['shape'], arms[1][1]['g'], round(100 * math.expm1(change), 6)] += 1
    print('option_b reuse-only relative price movements %, counts', dict(groups))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mag')
    parser.add_argument('service')
    args = parser.parse_args()
    source, frozen, menu, pinned = archive(Snapshot(args.mag))
    reservations(source, Snapshot(args.service), menu, pinned)
    profile(source, frozen, menu, pinned)
    background(source)
