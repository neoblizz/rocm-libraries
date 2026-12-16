#!/usr/bin/env python3
"""Usage: codex_review_corefolds.py TRUSTED_REV. Independently score published v2 folds (no fitting or device)."""

import argparse
from collections import Counter
from contextlib import contextmanager
from importlib import import_module
import json
import math
from pathlib import Path
from statistics import correlation, mean, median
import sys
from tempfile import TemporaryDirectory

from codex_review_graphrows import Snapshot, exact
from codex_review_library import unique
from codex_review_overlay import PROBLEM, cited, key
from codex_review_phase3 import keyed
from codex_review_queue import require


EXCLUDED = {'kernel_substitution', 'codegen_kring'}
FIELDS = 'M N K batch MT0 MT1 DU PGR WGM SU shift mapping GSU_inc SU_eff_override'.split()


@contextmanager
def load(snapshot):
    names = ('graph_core', 'feature_enable', 'streamk_corpus', 'logic_param_stats')
    with TemporaryDirectory() as directory:
        folder = Path(directory) / 'tools'
        folder.mkdir()
        for name in names:
            (folder / (name + '.py')).write_text(snapshot.text('tools/' + name + '.py'))
        originals = {name: sys.modules.pop(name) for name in names if name in sys.modules}
        saved = sys.path.copy()
        sys.path.insert(0, str(folder))
        try:
            yield import_module('graph_core')
        finally:
            sys.path[:] = saved
            for name in names:
                sys.modules.pop(name, None)
            sys.modules.update(originals)


def cell_of(row, anchor):
    cell = {field: row[field] for field in ('arch', 'dtype', 'transA', 'transB', 'layoutA')}
    cell.update({field: int(row[field]) for field in FIELDS if row[field]})
    if row['dtype'] in ('fp8', 'bf8'):
        cell['bpe_d'] = 4
    if row.get('dtypeB'):
        cell['dtypeB'] = row['dtypeB']
    for field in ('bpe_d', 'ws_bpe', 'occupancy'):
        if row.get(field):
            cell[field] = int(row[field])
    if 'GSU_inc' in cell:
        cell['GSU'] = cell['GSU_inc']
    if anchor and row['base_us']:
        cell['base_us'] = float(row['base_us'])
    return cell


def prices(model, row, anchor):
    base, _, refused = model.apply_edit(cell_of(row, anchor), model.parse_edit(row['base_edit']))
    edited, _, more = model.apply_edit(base, model.parse_edit(row['edit']))
    require(not refused and not more, ('inadmissible', row['mid'], refused, more))
    clock = base.get('base_us')
    if edited.get('TPS') == 'SK' and base.get('TPS', 'DP') != 'SK':
        structure = model.streamk_structure(edited)
        require(structure is not None, row['mid'])
        def price(constants):
            fraction = model.streamk_from_structure(structure, constants, bool(edited.get('WQS')), clock)
            return math.log1p(max(-.99, fraction))
    elif edited.get('WQS') and base.get('TPS') == 'SK' and not base.get('WQS'):
        def price(constants):
            if 'ws_probe_us' in constants:
                duration = clock or model.regime(edited)['t_est_us'] + constants['t_fixed_us']
                return math.log1p(constants['ws_probe_us'] / duration)
            return math.log1p(constants['ws_atomic'])
    else:
        states = [model.mechanism_state(cell, model.load_constants(None)) for cell in (base, edited)]
        def price(constants):
            before, after = [sum(model.log_cost(cell, constants, clock, state)[0].values())
                             for cell, state in zip((base, edited), states, strict=True)]
            return after - before
    return price


def ranks(values):
    groups = Counter(values)
    start, result = 0, {}
    for value, count in sorted(groups.items()):
        result[value] = start + (1 + count) / 2
        start += count
    return [result[value] for value in values]


def stats(ordered, logs):
    require(len(ordered) == len(logs) > 0 and all(map(math.isfinite, logs)), 'price roster')
    observed = [math.log1p(float(row['meas_pct']) / 100) for row in ordered]
    actual = [100 * math.expm1(value) for value in observed]
    forecast = [100 * math.expm1(value) for value in logs]
    rho = None
    if len(ordered) >= 5 and min(len(set(actual)), len(set(forecast))) > 1:
        rho = correlation(ranks(actual), ranks(forecast))
    log_errors, broad, direct, signs = [], [], [], []
    for row, left, right, prediction, observation in zip(ordered, actual, forecast, logs, observed, strict=True):
        log_errors.append(abs(prediction - observation))
        floor = float(row['noise_pct'] or 1) / 100 * 100
        width = max(1., 3 * floor)
        broad.append(abs(left - right) <= width)
        if row['noise_pct']:
            direct.append(abs(left - right) <= floor)
        if abs(left) > width:
            signs.append(left * right > 0)
    return dict(n=len(ordered), spearman=rho, med_abs_log=median(log_errors), within_noise=mean(broad),
                sign_acc=mean(signs) if signs else None, n_resolved=len(signs), within_one=(sum(direct), len(direct)))


def split(label, records):
    if label.startswith('in-sample'):
        return 'in_sample_pct', records, records
    if label.startswith('LOCO:'):
        field, value = 'case', label.split(':', 1)[1]
        column = 'loco_pct'
    else:
        field, value = label.removeprefix('LOSO:').split('=')
        column = 'loso_' + field + '_pct'
    return (column, [row for row in records if row[field] != value], [row for row in records if row[field] == value])


def leakage(train, test):
    references = {line for row in train for line in cited(row['source'])}
    shapes = {key(row, PROBLEM) for row in train}
    return (sum(bool(references.intersection(cited(row['source']))) for row in test),
            sum(key(row, PROBLEM) in shapes for row in test))


def check_metrics(measured, saved, name):
    for field in ('n', 'spearman', 'med_abs_log', 'within_noise', 'sign_acc', 'n_resolved'):
        reference = saved[field]
        value = measured[field]
        require(reference == value or (reference is not None and value is not None and abs(reference - value) < 1e-10),
                (name, field, reference, value))


def audit(snapshot, model):
    raw = list(snapshot.csv('graph/measurements.csv').values())
    reported = keyed(snapshot.csv('graph/eval/predictions.csv').values(), 'mid')
    require(len(raw) == len(reported) == len({row['mid'] for row in raw}), 'measurement duplicate')
    bad_tokens = []
    folds = json.loads(snapshot.text('graph/eval/folds.json'), object_pairs_hook=unique,
                       parse_constant=bad_tokens.append)
    require(len(folds) == len({fold['fold'] for fold in folds}) == 24, 'fold roster')
    priced, reduced = {}, {}
    for row in raw:
        name = row['mid']
        exact(reported[name,], **{field: row[field] for field in 'case edit_id shape N dtype meas_pct noise_pct source'.split()})
        priced[name] = prices(model, row, True)
        reduced[name] = prices(model, row, False)
    forecasts, bare = {}, {}
    exposures, anchor_changes, totals = Counter(), Counter(), Counter()
    seen = set()
    for fold in folds:
        label = fold['fold']
        column, entered, held = split(label, raw)
        require(fold['n_train'] == len(entered), (label, 'nominal train'))
        active = [row for row in entered if row['valid'] != 'FAIL' and row['case'] not in EXCLUDED]
        scored = [row for row in held if row['valid'] != 'FAIL']
        constants = fold['constants']
        for row in held:
            name = row['mid']
            value = priced[name](constants)
            display = 100 * math.expm1(value)
            require(abs(display - float(reported[name,][column])) <= .000501, (label, name, display))
            require((name, column) not in seen, 'two folds price one row')
            seen.add((name, column))
            forecasts[name] = value
            bare[name] = reduced[name](constants)
        estimates = [forecasts[row['mid']] for row in scored]
        result = stats(scored, estimates)
        null = stats(scored, [0.] * len(scored))
        check_metrics(result, fold['model'], label)
        check_metrics(null, fold['zero'], label)
        if column == 'in_sample_pct':
            print('in-sample, nominal/actual train', len(entered), len(active), 'test', len(scored),
                  'model/zero one-floor counts', result['within_one'], null['within_one'])
            continue
        shared, problems = leakage(active, scored)
        family = label.split(':')[0]
        exposures[family, 'references'] += shared
        exposures[family, 'problems'] += problems
        if family == 'LOCO':
            changed = [row for row in scored if abs(forecasts[row['mid']] - bare[row['mid']]) > 1e-10]
            anchor_changes.update(row['edit_id'] for row in changed)
            totals.update(scored=len(scored), broad=round(len(scored) * result['within_noise']),
                          one=result['within_one'][0], floors=result['within_one'][1],
                          zero_broad=round(len(scored) * null['within_noise']), zero_one=null['within_one'][0])
            alternate = stats(scored, [bare[row['mid']] for row in scored])
            print(f'{label:25s} {len(scored):3d}/{len(active):3d} overlap {shared:3d}/{problems:3d}',
                  f"anchored {len(changed):3d} med|log| {result['med_abs_log']:.5f} -> {alternate['med_abs_log']:.5f}",
                  '1x', result['within_one'])
    require(len(seen) == 5 * len(raw), 'incomplete evaluation')
    print('reproduced', len(seen), 'estimates and', len(folds), 'model and zero scores; nonfinite JSON', dict(Counter(bad_tokens)))
    print('overlap', dict(exposures), 'unvalidated', sum(row['valid'] == 'unvalidated' for row in raw))
    print('LOCO measured-clock sensitivity:', dict(anchor_changes))
    print('LOCO totals', dict(totals))
    wrong = [row['mid'] for row in raw if row['case'] == 'codegen_kring' and 'frozen_pred=' in row['tags']
             and abs(float(row['tags'].split('frozen_pred=')[1].split(';')[0]) - float(reported[row['mid'],]['legacy_pct']))
             > .00051]
    print('legacy differs from ring freeze', len(wrong), wrong[:3])
    return int(bool(bad_tokens or sum(exposures.values()) or wrong))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('revision')
    snapshot = Snapshot(parser.parse_args().revision)
    with load(snapshot) as model:
        return audit(snapshot, model)


if __name__ == '__main__':
    raise SystemExit(main())
