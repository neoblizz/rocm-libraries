#!/usr/bin/env python3
"""Usage: codex_review_mag_score.py REV [--uncertainty] — check frozen LOCO and gated forecasts, no refitting."""

import argparse
from collections import Counter, defaultdict
import json
import math
from statistics import median

import numpy as np

from codex_review_archive2 import keyed, metrics, rho
from codex_review_corefolds import load
from codex_review_corev3 import ARMS, identifiers, partitions, prepare, split, strict_json
from codex_review_disjoint import HISTORY
from codex_review_graphrows import Snapshot, exact
from codex_review_library import unique
from codex_review_mag import TRIPLE, digest
from codex_review_mag_id import FIT, binding, close, partition, support
from codex_review_pub3 import introduced
from codex_review_queue import require


PRICES = 'graph/eval/graph-mag-predictions.csv'
LEDGER = 'graph/measurements.csv'
PRICE_HASH = 'd0b00ace74e0b87285b46524435d26d7db0667597fb40dea796d1768eeed1d68'
DEPENDENCIES = {
    'kappa_reuse': {'su_removal', 'column_mode', 'col_stagger_cap'}, 'kappa_local': {'layout_remap'},
    'launch_us': {'option_b'}, 'split_wg_cost': {'option_b'}, 'pow2_alias': {'su_removal', 'stride_shift'},
    **{name: {'streamk+ws'} for name in ('sk_fixed_us', 't_fixed_us', 'sk_tile_us', 'ws_probe_us')},
}


def freeze(snapshot):
    path = 'graph/edits/graph-mag-heldout-frozen.json'
    require(digest(snapshot, path) == '4b021ad792033f6754d3cced625416c3a7534adc6b72020b43514dce4d0d3c70', 'freeze drift')
    manifest = json.loads(snapshot.text(path), object_pairs_hook=unique)
    metadata = strict_json(snapshot, 'graph-mag-predictions')
    require(digest(snapshot, PRICES) == PRICE_HASH and snapshot.text(PRICES + '.sha256') ==
            PRICE_HASH + '  graph-mag-predictions.csv\n', 'price drift')
    require(digest(snapshot, 'graph/eval/graph-mag-predictions.json') ==
            'd6050caf81912a9b15d9c675c9fa69efe5e7a516549b287a2db9542fa2a87a7c', 'fold drift')
    require(metadata['predictions'] == binding(snapshot, PRICES) and
            manifest['predictions'] == metadata['predictions'] | {'rows': 893}, 'forecast binding')
    original = Snapshot(HISTORY)
    for path in (LEDGER, 'graph/eval/predictions.csv', 'graph/eval/ledger.csv'):
        require(digest(snapshot, path) == digest(original, path), path)
    evaluator = introduced(snapshot, FIT)
    require(manifest['model_commit'] == '1cd187f13c291dd981095dcc61354464750b5b4d', 'model revision')
    for name, path, header in [('measurements', LEDGER, 'measurements'), ('constants', FIT, 'consts')]:
        require(manifest['inputs'][name] == metadata[header] == binding(snapshot, path) == binding(evaluator, path), path)
    require(manifest['inputs']['tools'] == {f'tools/{name}.py': digest(evaluator, f'tools/{name}.py')
                                           for name in ('graph_core', 'graph_core_eval', 'graph_mag_eval')}, 'tools')
    report = json.loads(snapshot.text(FIT), object_pairs_hook=unique)['windows']['primary']
    require(metadata['window'] == 'primary' and manifest['triple'] == metadata['triple'] == report['constants'], 'window')
    active = sorted(name for name, entry in report['gate'].items() if entry['identified'])
    require(manifest['identified_rho_bands'] == metadata['identified_rho_bands'] == active == ['memory'], 'gate')
    return evaluator, metadata, original


def replay(snapshot):
    evaluator, metadata, original = freeze(snapshot)
    retained = support(snapshot)
    macros = {(row['dtype'], *(row['probe'][key] for key in ('MT0', 'MT1', 'DU'))) for row in retained.values()}
    pins = {(row['dtype'], row['pin']) for row in retained.values()}
    saved = identifiers(snapshot, 'eval/graph-mag-predictions')
    folds = keyed(metadata['folds'], 'fold')
    with load(evaluator) as graph:
        priors = graph.load_constants(None)
        records = prepare(original, graph)
        result = {mid: row for mid, row in records.items() if row['usable']}
        require(len(folds) == 9 and len(result) == 893 and saved.keys() == result.keys(), 'frozen support')
        for name, axis, held in partitions(records):
            if axis != 'loco':
                continue
            fold = folds.pop((name,))
            train, problems, sources = split(records, name, held)
            require((fold['purged_same_problem'], fold['purged_shared_source']) == (problems, sources), name)
            fit = [row for row in train if row['trainable']]
            families = {row['family'] for row in fit}
            terms = {term for term, eligible in DEPENDENCIES.items() if eligible & families}
            require(set(fold['arms']) == set(ARMS), name)
            for arm, config in fold['arms'].items():
                constants = config['constants']
                require(set(config['fitted']) == terms and len(config['fitted']) == len(terms) and
                        constants.keys() == terms | set(TRIPLE) and config['n_fit'] == len(fit), (name, arm))
                require({key: constants[key] for key in TRIPLE} == metadata['triple'], (name, arm, 'unpinned'))
                params = priors | constants
                for mid, row in held.items():
                    if not row['usable']:
                        continue
                    stored = saved[mid]
                    exact(stored, problem='|'.join(row['problem']), kind=row['forecast']['kind'], noise_is_floor=int(row['floor']),
                          **{field: row[field] for field in ('case', 'family', 'rho_band', 'token_band', 'meas_pct', 'noise_pct')})
                    raw = row['price'](params, arm)
                    parts = row['price'].contributions(params, arm)
                    require(abs(raw - math.fsum(parts.values())) <= 1e-12, mid)
                    cut = row['rho_band'] != 'memory' and 'CHANNEL_CAMPING' in parts
                    gated = raw - parts['CHANNEL_CAMPING'] if cut else raw
                    abstain = cut and abs(gated) <= 1e-6
                    for key, value in [('id_', raw), ('id_gated_', gated)]:
                        label = key + arm
                        price = float(stored[label + '_pct'])
                        require(abs(100 * math.expm1(value) - price) <= .00000050001, (name, mid, label))
                        row[label] = 0. if abstain and key == 'id_gated_' else price
                    exact(stored, **{f'id_gated_{arm}_abstain': int(abstain)})
                    row['abstain_' + arm] = abstain
                    row['p1_loco_' + arm] = float(row['forecast'][f'loco_{arm}_pct'])
    require(not folds, 'unused folds')
    for row in result.values():
        row['p1_in_sample_anchored'] = float(row['forecast']['in_sample_anchored_pct'])
        row['observed'] = float(row['meas_pct'])
        row['macro'] = row['arch'] == 'gfx1201' and tuple(row[key] for key in ('dtype', 'MT0', 'MT1', 'DU')) in macros
        row['pin_match'] = row['arch'] == 'gfx1201' and (row['dtype'], row['solution']) in pins
        row['overlap'] = row['macro'] or row['pin_match']
    info = dict(id_cells=len(retained), id_macro_keys=sorted('|'.join(key) for key in macros),
                id_solutions=sorted('|'.join(key) for key in pins), overlap_rows=sum(row['overlap'] for row in result.values()),
                overlap_by_family=dict(Counter(row['family'] for row in result.values() if row['overlap'])))
    return result, info


def error(row, field):
    return abs(row['y'] - (math.log1p(row[field] / 100) if field != 'zero' else 0.))


def summary(rows, grouped=False):
    by_problem = partition(rows, 'problem')
    stats = dict(problems=len(by_problem))
    series = ['zero', *(prefix + arm for prefix in ('id_', 'id_gated_', 'p1_loco_') for arm in ARMS)]
    if grouped:
        for field in series:
            stats[field] = median(median(error(row, field) for row in group.values()) for group in by_problem.values())
        return stats
    stats['n'] = len(rows)
    observed = [row['observed'] for row in rows.values()]
    for field in [*series, 'p1_in_sample_anchored']:
        stats[field] = median(error(row, field) for row in rows.values())
        if field in ('zero', 'p1_in_sample_anchored'):
            continue
        if field.startswith('id_gated_'):
            keep = [row for row in rows.values() if not row[field.replace('id_gated_', 'abstain_')]]
            stats[field + '_priced_n'] = len(keep)
            for suffix, label in [('_priced', field), ('_priced_zero', 'zero')]:
                stats[field + suffix] = median(error(row, label) for row in keep) if keep else None
        else:
            stats['rho_' + field] = rho(observed, [row[field] for row in rows.values()]) if len(rows) >= 3 else None
    return stats


def compare(snapshot, rows, info):
    families = partition(rows, 'family')
    output = dict(pred=binding(snapshot, PRICES), pooled_rows=summary(rows), pooled_problems=summary(rows, True),
                  families={family: summary(group) for family, group in families.items()}, kernel_overlap=info)
    for field in ('rho_band', 'token_band'):
        output['su_removal_' + field] = {name: summary(group) for name, group in partition(families['su_removal'], field).items()}
    for matched, group in partition(rows, 'overlap').items():
        subset = dict(pooled_rows=summary(group), su_removal=summary(partition(group, 'family')['su_removal']))
        if not matched:
            subset['pooled_problems'] = summary(group, True)
        output['kernel_overlapping' if matched else 'kernel_disjoint'] = subset
    close(output, strict_json(snapshot, 'graph-mag-scoreboard'), 'all scoreboard fields')
    print('verified', len(families), 'folds,', len(rows), 'rows,', len(rows) * 4, 'price fields, entire scoreboard')


def checks(rows):
    subsets = defaultdict(list)
    print('macro/index overlap', Counter((row['macro'], row['pin_match']) for row in rows.values()))
    print('gated priced by band and exact zero', Counter((row['rho_band'], row['id_gated_anchored'] == 0)
          for row in rows.values() if not row['abstain_anchored']))
    print('non-memory still priced', Counter(row['family'] for row in rows.values()
          if not row['abstain_anchored'] and row['rho_band'] != 'memory'))
    print('gated support by problem', len({row['problem'] for row in rows.values() if not row['abstain_anchored']}))
    for row in rows.values():
        subsets['all'].append(row)
        subsets[row['family']].append(row)
        if not row['overlap']:
            subsets['no-macro-or-index'].append(row)
            if row['arch'] == 'gfx1201':
                subsets['no-macro-or-index-RDNA'].append(row)
        if row['trainable']:
            subsets['no-substitution-kring-nullflag'].append(row)
        if row['family'] == 'su_removal':
            subsets['su-' + row['rho_band']].append(row)
    print('slice model n rho log zero problem problem-zero drop-one gap range floor-hits model/zero/n')
    for label, group in subsets.items():
        for field in ('id_anchored', 'id_structure', 'id_gated_anchored', 'priced'):
            if field in ('id_structure', 'id_gated_anchored') and label != 'all':
                continue
            keep = [row for row in group if field != 'priced' or not row['abstain_anchored']]
            if not keep:
                continue
            price = 'id_gated_anchored' if field == 'priced' else field
            samples = [(row['problem'], row['observed'], row[price], float(row['noise_pct']) if row['floor'] else None)
                       for row in keep]
            result = metrics(samples)
            if field in ('priced', 'id_gated_anchored'):
                result['rho'] = None
            floors = [(obs, pred, tol) for _, obs, pred, tol in samples if tol is not None]
            print(label, field, *(round(result[key], 7) if result[key] is not None else '-' for key in
                  ('n', 'rho', 'med_abs_log', 'zero_med_abs_log', 'problem_log', 'problem_zero',
                   'drop_one_min_gap', 'drop_one_max_gap')), sum(abs(obs - pred) <= tol for obs, pred, tol in floors),
                  sum(abs(obs) <= tol for obs, _, tol in floors), len(floors))


def uncertainty(rows):
    groups = partition(rows, 'problem')
    errors = [np.array([[error(row, 'id_anchored'), error(row, 'zero')] for row in block.values()])
              for block in groups.values()]
    centers = np.array([np.median(block, axis=0) for block in errors])
    draws = np.random.default_rng(20261216).integers(len(groups), size=(2000, len(groups)))
    per_row = np.array([np.median(np.concatenate([errors[index] for index in draw]), axis=0) for draw in draws])
    per_problem = np.median(centers[draws], axis=1)
    for unit, values in [('row', per_row), ('problem', per_problem)]:
        print('clustered anchored minus zero', unit, '2.5% and 97.5%',
              np.quantile(values[:, 0] - values[:, 1], [.025, .975], method='linear'))
    mixed = metrics([(row['problem'], row['observed'], row['id_anchored' if row['family'] == 'su_removal'
                     else 'p1_loco_anchored'], None) for row in rows.values()])
    print('post-hoc removal-only splice, not frozen', {key: mixed[key] for key in ('med_abs_log', 'rho', 'problem_log')})


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('revision')
    parser.add_argument('--uncertainty', action='store_true')
    options = parser.parse_args()
    target = Snapshot(options.revision)
    records, overlap = replay(target)
    compare(target, records, overlap)
    if options.uncertainty:
        uncertainty(records)
    else:
        checks(records)
