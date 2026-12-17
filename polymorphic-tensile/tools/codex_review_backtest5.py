#!/usr/bin/env python3
"""Usage: codex_review_backtest5.py [MAIN_REV] — independently verify historical prices and paired scores."""

import argparse
from collections import Counter, defaultdict
from functools import lru_cache
from math import isclose
from statistics import median

import numpy as np

from codex_review_freeze5 import BASE, FREEZE, PANEL, STOCK, parse, sha
from codex_review_graphrows import Snapshot
from codex_review_library import encoded
from codex_review_pub4 import ancestor, published
from codex_review_queue import require
from codex_review_score4 import Contrast, bootstrap, spearman


SCORE = 'e9856fc6182'
REPORT = 'graph/origami/stock-scores.json'
LEDGER = 'graph/measurements.csv'
P3 = 'graph/eval/graph-mag2-p3-e-predictions.csv'
FROZEN = 'graph/edits/codex-struct-frozen.json'
HELD = 'graph/edits/codex-struct-heldout.json'
M4 = 'graph/edits/graph-mag2-m4-frozen.json'
M4_CELLS = 'data/graph_mag2_m4_cells_gfx1201.csv'
MODELS = {'zero', 'stock', 'p3_structure'}


def check(actual, expected, name):
    if isinstance(expected, dict):
        require(type(actual) is dict and expected.keys() == actual.keys(), (name, set(expected) ^ set(actual)))
        for key in expected:
            check(actual[key], expected[key], f'{name}/{key}')
    elif isinstance(expected, (list, tuple, np.ndarray)):
        require(len(expected) == len(actual), name)
        for value, target in zip(actual, expected):
            check(value, target, name)
    elif isinstance(expected, (float, np.floating)):
        require(type(actual) in (int, float) and isclose(actual, expected, abs_tol=2e-12, rel_tol=2e-12),
                (name, actual, expected))
    else:
        require(type(actual) is type(expected) and actual == expected, (name, actual, expected))


def index(base, path, field):
    items = base.csv(path)
    result = {row[field]: (number, row) for number, row in items.items()}
    require(len(result) == len(items) and '' not in result, 'ambiguous ' + field)
    return result


def noise(row):
    source = row['noise_kind']
    if row['noise_pct'] and source.startswith(('measured', 'cost-window null', 'median |null', 'source SD of N/A')):
        category = ('qualification_sd' if source.startswith('source SD') else
                    'repeat_composite' if 'null and paired SD' in source else 'repeat')
        return category, float(row['noise_pct'])
    return 'unknown', None


def assemble(snapshot):
    base, freeze = Snapshot(BASE), Snapshot(FREEZE)
    require(ancestor(BASE, 'origin/polymorphic-tensile') and ancestor(FREEZE, SCORE) and ancestor(SCORE, snapshot.rev),
            'score timing')
    report = parse(snapshot.text(REPORT))
    meta = report['receipt']
    require(meta['source'] == base.rev and meta['freeze'] == freeze.rev and meta['seed'] == 20261216
            and meta['resamples'] == 10_000 and meta['methods'] == ['stock'], 'score receipt')
    sources = {path: sha(BASE, path) for path in (P3, LEDGER, FROZEN, HELD, M4, M4_CELLS)}
    sources.update({path: sha(FREEZE, path) for path in (STOCK, PANEL)})
    require(meta['sha256'] == sources, 'unexpected source hashes')
    panel = parse(freeze.text(PANEL))
    forecasts = parse(freeze.text(STOCK))['rows']
    labels, prior, caps = index(base, LEDGER, 'mid'), index(base, P3, 'mid'), index(base, M4_CELLS, 'cell')
    cap_prices = parse(base.text(M4))['predictions']
    predictions = parse(base.text(FROZEN))['predictions']
    held = parse(base.text(HELD))
    require(sources[FROZEN] == held['forecast_sha256'] and len(prior) == 305 and len(caps) == 3, 'control pins')
    for case, result, actual in zip(panel['rows'], forecasts, report['rows'], strict=True):
        key, cell, cohort = case['id'], case['cell'], case['cohort']
        problem = '|'.join(str(cell[name]) for name in ('arch', 'M', 'N', 'K', 'batch'))
        require(key == result['id'] and case['uid'] == result['uid'], 'forecast join')
        expected = {field: case[field] for field in ('id', 'cohort', 'uid', 'family', 'edit_id')}
        prices = dict(stock=result['delta_pct'], zero=0.)
        expected.update(arch=cell['arch'], problem=problem, grid_match=result.get('grid_compatible', False),
                        strict_match=result['compatible'], refusal=result['refusal'], pinned=case['evidence'] == 'pinned',
                        prices=prices)
        if cohort == 'E':
            line, label = labels[key]
            control = prior[key][1]
            require(label['valid'] == 'yes' and not label['exclude'] and label['solution'] == control['solution']
                    and control['problem'] == problem and label['edit'] == case['edit']
                    and label['base_edit'] == case['base'], 'E binding')
            category, floor = noise(label)
            expected.update(observed=float(label['meas_pct']), floor=floor, noise=category,
                            evidence=f'{LEDGER}:{line}', gated_abstained=control['p3_gated_abstain'] == '1')
            for name in ('p3_structure', 'p3_anchored', 'p3_gated_structure', 'p3_gated_anchored'):
                prices[name] = float(control[name + '_pct'])
        elif cohort == 'STRUCT':
            label = held['edits'][key]
            require(label['retained'] and label['index'] == case['source_index'] and len(label['ratios']) == 7
                    and len(label['null_pct']) == 2 and predictions[key]['role'] == 'test'
                    and label['symbol_sha256'] == panel['kernels'][case['uid']]['symbol_sha256']
                    and encoded(int(label['uid'])) == case['uid'], 'STRUCT identity')
            price = predictions[key]['prediction']
            prices.update(struct=price['delta_pct'], p3_structure=price['controls_pct']['p3'])
            expected.update(observed=100 * (median(label['ratios']) - 1), noise='repeat', floor=max(label['null_pct']),
                            evidence=label['evidence'])
        else:
            line, label = caps[key]
            require(cohort == 'M4' and label['scored'] == '1' and label['reps_complete'] == '4'
                    and not label['reps_dropped'] and label['problem'] == problem and label['uid'] == case['uid']
                    and int(label['solution']) == case['source_index'], 'M4 identity')
            controls = cap_prices[key]
            for name in ('p3_structure', 'p3_gated'):
                left, right = (100 + controls[arm][name + '_pct'] for arm in ('C/A', 'F/A'))
                prices[name] = 100 * (right / left - 1)
            prices['p3_anchored'] = controls['F/C']['p3_anchored_pct']
            expected.update(observed=float(label['FC_pct']), floor=float(label['floor_pct']), noise='repeat',
                            evidence=f'{M4_CELLS}:{line}')
        check(actual, expected, key)
    return report


def select(rows, name, methods):
    cohort, category, *tail = name.split('.')
    group = [row for row in rows if row['cohort'] == cohort]
    if category != 'ledger':
        group = [row for row in group if all(row['prices'][method] is not None for method in methods)]
    if category in ('strict_match', 'grid_match'):
        return [row for row in group if row[category]]
    if not tail:
        return group
    label, = tail

    def include(row):
        special = {'pinned': row['pinned'], 'pinned_grid': row['pinned'] and row['grid_match'],
                   'queue': row['edit_id'].startswith('ws_'), 'static': row['edit_id'].startswith('sk_'),
                   'split': row['family'] in ('under', 'full'), 'StreamK': row['arch'] != 'gfx1201',
                   'USO': row['arch'] == 'gfx1201'}
        return special.get(label, label in (row['family'], row['arch']))

    return [row for row in group if include(row)]


@lru_cache(maxsize=32)
def draws(size):
    return np.random.default_rng(20261216).integers(size, size=(10_000, size))


def bounds(values):
    return np.percentile(values, [2.5, 97.5], method='linear')


def center(values):
    return median(values) if values else None


def statistics(rows, name, method):
    eligible = {'repeat'}
    if name != 'E.pure_repeat':
        eligible.add('repeat_composite')
    if name == 'E.with_qualification':
        eligible.add('qualification_sd')
    data, sign_errors, magnitude_errors = [], [], []
    clusters, signs, kernels = defaultdict(list), defaultdict(list), defaultdict(list)
    hits = ties = missing = floors = 0
    for row in rows:
        predicted = row['prices'][method]
        if predicted is None:
            require(name.startswith('E.ledger'), 'unpaired')
            missing += 1
            predicted = 0.
        elif predicted == 0:
            ties += 1
        problem, measured = row['problem'], row['observed']
        obs = Contrast(row['id'], problem, predicted, measured)
        data.append(obs)
        loss = obs.losses()
        clusters[problem].append(loss)
        kernels[row['uid']].append(loss[0])
        if row['noise'] in eligible:
            floors += 1
            floor = row['floor']
            require(floor >= 0, 'negative floor')
            if abs(measured) > floor:
                signs[problem].append(int(measured * predicted > 0))
                sign_errors.append(loss[0])
            if abs(measured) > 2 * floor:
                hits += int(abs(predicted - measured) <= floor)
                magnitude_errors.append(loss[0])
    medians = np.array([np.median(group, axis=0) for group in clusters.values()])
    model, zero = np.median(medians, axis=0)
    resamples = draws(len(medians))
    gap_ci = bounds(np.median(medians[:, 0][resamples], axis=1) - np.median(medians[:, 1][resamples], axis=1))
    correct, accuracy, sign_ci = 0, None, None
    if signs:
        tallies = np.array([(sum(group), len(group)) for group in signs.values()])
        correct = int(tallies[:, 0].sum())
        accuracy = correct / len(sign_errors)
        right, total = tallies[draws(len(signs))].sum(axis=1).T
        sign_ci = bounds(right / total)
    metric = dict(spearman=spearman(data), row_error=median(item.losses()[0] for item in data), problem_error=model,
                  uid_error=median(map(median, kernels.values())) if None not in kernels else None,
                  gap_vs_zero=model - zero, gap_ci=gap_ci, ties=ties, fallback=missing,
                  correct_sign=correct, sign_accuracy=accuracy, sign_error=center(sign_errors), sign_ci=sign_ci,
                  within_floor=hits, magnitude_accuracy=hits / len(magnitude_errors) if magnitude_errors else None,
                  magnitude_error=center(magnitude_errors))

    def resolution(values):
        return dict(count=len(values), fraction=len(values) / len(rows),
                    fraction_with_floor=len(values) / floors if floors else None)

    support = dict(rows=len(rows), problems=len(clusters), known_uids=len(kernels.keys() - {None}),
                   floors=floors, noise=dict(Counter(row['noise'] for row in rows)),
                   sign=resolution(sign_errors), magnitude=resolution(magnitude_errors))
    return metric, support


def verify(report, methods=('stock',)):
    checked = 0
    for name, panel in report['panels'].items():
        selected = select(report['rows'], name, methods)
        if not selected:
            check(panel, dict(rows=0, models={}), name)
            continue
        require(MODELS.union(methods) <= panel['models'].keys(), 'missing paired model')
        for method, actual in panel['models'].items():
            expected, support = statistics(selected, name, method)
            check(actual, expected, name + '/' + method)
            checked += 1
        check({key: value for key, value in panel.items() if key != 'models'}, support, name)
    print('verified', len(report['panels']), 'panels;', checked, 'model statistics')


def retrospective(rows):
    snapshot = published('codex-origami', 'ac29649d39c')
    require(ancestor(SCORE, snapshot.rev), 'support change chronology')
    report = parse(snapshot.text('graph/origami/stock-support.json'))
    require(set(report['cases']) == {row['id'] for row in rows}, 'support filter')
    for cohort in ('E', 'STRUCT', 'M4'):
        panel = report['cohorts'][cohort]
        cases = [row for row in rows if row['cohort'] == cohort]
        counts = Counter()
        movers = []
        for row in cases:
            price = row['prices']['stock']
            if price is None:
                label = 'unsupported.' + row['refusal']
            elif row['arch'] != 'gfx1201' and not row['grid_match']:
                label = 'unsupported.launch'
            elif price == 0:
                label = 'projected_tie'
            else:
                require(row['grid_match'], 'incompatible mover')
                label = 'priced_grid_proxy'
                movers.append(row)
            require(report['cases'][row['id']] == label, 'wrong support label')
            counts[label] += 1
        check(panel['counts'], dict(counts), cohort)
        if movers:
            model = panel['moving_only']['models']
            for method in MODELS:
                metrics, support = statistics(movers, 'post-score', method)
                check(model[method], metrics, method)
            check(panel['moving_only'], dict(support, models=model), 'S1')
            print('post-score', cohort, len(movers), 'movers on matching grids', support['problems'],
                  'problems, stock gap CI', model['stock']['gap_ci'])
        else:
            check(panel['moving_only'], dict(rows=0, models={}), cohort)


def control(rows, method='stock', methods=('stock',)):
    paired = select(rows, 'E.paired', methods)
    for name, group in [('paired', paired), ('grid', [row for row in paired if row['grid_match']]),
                        ('moving', [row for row in paired if row['prices'][method] != 0]),
                        ('local', [row for row in paired if row['arch'] == 'gfx1201']),
                        ('CDNA', [row for row in paired if row['arch'] != 'gfx1201'])]:
        if not group:
            continue
        data = [Contrast(row['id'], row['problem'], row['prices'][method], row['observed']) for row in group]
        stats = bootstrap(data, seed=5105)
        metric, support = statistics(group, name, method)
        print(name, len(group), len({row['uid'] for row in group}), stats['problems'], 'model,zero,lo,hi,gap',
              *(round(value, 7) for value in [*stats['points'][1], *stats['intervals'][1], stats['gaps'][1]]),
              'rho', None if stats['rho'] is None else round(stats['rho'], 5), 'direction',
              metric['correct_sign'], '/', support['sign']['count'], 'magnitude', metric['within_floor'], '/',
              support['magnitude']['count'])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('revision', nargs='?', default=SCORE)
    args = parser.parse_args()
    report = assemble(published('codex-origami', args.revision))
    require(len(report['panels']) == 38, 'stock coverage')
    verify(report)
    retrospective(report['rows'])
    control(report['rows'])
