#!/usr/bin/env python3
"""Usage: codex_review_corev3.py 8ac4c8e47ea (trusted core snapshot; no evaluator, fit, GPU or search)."""

import argparse
from collections import Counter, defaultdict
import json
from math import expm1, floor, isfinite, log1p
import re
from statistics import mean, median

from codex_review_corefolds import EXCLUDED, cell_of, load, stats
from codex_review_graphrows import Snapshot, exact, positive
from codex_review_library import unique
from codex_review_overlay import cited
from codex_review_phase3 import keyed
from codex_review_queue import require


ARMS = ('anchored', 'structure')
FULL = 'in-sample (all usable rows)'
FLOOR = ('measured', 'median |null', 'cost-window null', 'source SD of N/A')
SUBSETS = ('token_band', 'rho_band', 'k_band', 'fill_band')


def strict_json(snapshot, name):
    def reject(token):
        raise ValueError(token)

    return json.loads(snapshot.text('graph/eval/' + name + '.json'), object_pairs_hook=unique, parse_constant=reject)


def identifiers(snapshot, name):
    raw = snapshot.csv('graph/' + name + '.csv')
    return {mid: row for (mid,), row in keyed(raw.values(), 'mid').items()}


def sources(row):
    source = row['source']
    if '#measurements[' in source:
        return {(path.split('polymorphic-tensile/')[-1], line) for path, line in cited(source)}
    refs = set()
    for part in source.split('; '):
        if '#' in part:
            refs.add(tuple(part.split('#')))
        else:
            refs.update(cited(part.removesuffix(' (Q)').removesuffix(' (S)')))
    require(refs, row['mid'])
    return refs


def old(row, states):
    tags = re.findall(r'(?:^|;)frozen_pred=([^;]+)', row['tags'])
    if tags:
        value, = tags
        return log1p(float(value) / 100)
    if 'frozen prediction' in row['note']:
        value = row['note'].split('frozen prediction')[1].split('%')[0]
        return log1p(max(-.99, float(value) / 100))
    if states:
        before, after = [int(state['S_stagger'] >= 2) for state in states]
        value = next(cost for limit, cost in [(64, 14.8), (256, 14.2), (1024, 8.5), (4096, 0.), (10**12, .6)]
                     if int(row['N']) < limit)
        return (before - after) * log1p(value / 100)
    return 0.


def replay(graph, row):
    cell = cell_of(row, False)
    first, _, errors = graph.apply_edit(cell, graph.parse_edit(row['base_edit']))
    second, _, refused = graph.apply_edit(first, graph.parse_edit(row['edit']))
    require(not errors and not refused and 'base_us' not in first and 'base_us' not in second,
            (row['mid'], errors, refused))
    anchor = positive(row['base_us']) if row['base_us'] else None
    states = []
    if second.get('TPS') == 'SK':
        increment = first.get('TPS') == 'SK'
        kind = 'ws' if increment else 'sk'
        if increment:
            require(second.get('WQS') and not first.get('WQS'), row['mid'])
            tags = re.findall(r'(?:^|;)anchor_A_us=([^;]+)', row['tags'])
            require(len(tags) == 1, ('SQ anchor', row['mid'], tags))
            anchor = positive(tags[0])
        structure = graph.streamk_structure(first if increment else second)
        require(structure is not None, row['mid'])

        def price(constants, arm):
            def relative(steal):
                fraction = graph.streamk_from_structure(structure, constants, steal, anchor if arm == 'anchored' else None)
                require(isfinite(fraction), row['mid'])
                return log1p(max(-.99, fraction))

            return relative(bool(second.get('WQS'))) - (relative(False) if increment else 0.)

        def contributions(constants, arm):
            return {'STREAMK': price(constants, arm)}
    else:
        kind = 'kring' if second.get('kring') and not first.get('kring') else 'camp'
        states = [graph.mechanism_state(config) for config in (first, second)]

        def costs(constants, arm):
            duration = anchor if arm == 'anchored' else None
            return [graph.log_cost(config, constants, duration, state)[0]
                    for config, state in zip((first, second), states, strict=True)]

        def price(constants, arm):
            before, after = costs(constants, arm)
            return sum(after.values()) - sum(before.values())

        def contributions(constants, arm):
            before, after = costs(constants, arm)
            return {term: after.get(term, 0.) - before.get(term, 0.) for term in sorted(before.keys() | after.keys())}
    price.contributions = contributions
    workgroups = graph.regime(first)['wg']
    units = graph.arch_of(first)['cu']
    fill = ('fill<1', 'fill1-4', 'fill4-16', 'fill>=16')[sum(workgroups >= units * bound for bound in (1, 4, 16))]
    return kind, price, old(row, states), fill


def prepare(snapshot, graph):
    evaluator = snapshot.text('tools/graph_core_eval.py')
    quarantine = 'def trainable(' in evaluator
    decimals = 6 if 'pred_table[i][c]):.6f' in evaluator else 3
    activity = 'ACTIVE_DLOG' in evaluator
    axes = ['in_sample', 'loco'] + ['loso_' + key for key in SUBSETS]
    flags = {f'{axis}_gated_{arm}_active' for axis in axes for arm in ARMS} if activity else set()
    rows = identifiers(snapshot, 'measurements')
    predictions = identifiers(snapshot, 'eval/predictions')
    ledger = identifiers(snapshot, 'eval/ledger')
    require(rows.keys() == predictions.keys(), 'prediction coverage')
    for mid, row in rows.items():
        forecast = predictions[mid]
        require({key for key in forecast if key.endswith('_active')} == flags, (mid, 'activity fields'))
        exact(forecast, **{key: row[key] for key in ('case', 'edit_id', 'shape', 'N', 'dtype', 'meas_pct',
                                                    'noise_pct', 'source')})
        require(isfinite(float(row['meas_pct'])) and float(row['meas_pct']) > -100, mid)
        require(not row['noise_pct'] or 0 <= float(row['noise_pct']) < float('inf'), mid)
        family = 'streamk+ws' if row['case'] in ('streamk', 'work_stealing') else row['case']
        kind, price, legacy, fill = replay(graph, row)
        usable = row['valid'] == 'yes' and not row['exclude']
        has_floor = bool(row['noise_pct']) and row['noise_kind'].startswith(FLOOR)
        exact(forecast, family=family, kind=kind, usable=int(usable), noise_is_floor=int(has_floor))
        require(abs(float(forecast['legacy_pct']) - 100 * expm1(legacy)) <= .000500001, ('legacy', mid))
        if not usable:
            reason = 'valid=' + row['valid'] if row['valid'] != 'yes' else row['exclude']
            exact(ledger.pop(mid), reason=reason, case=row['case'], edit_id=row['edit_id'], source=row['source'])
        problem = tuple(row[field] for field in ('arch', 'M', 'N', 'K', 'batch'))
        trainable = usable and row['case'] not in EXCLUDED and not (quarantine and 'null_failed' in row['tags'])
        row.update(family=family, price=price, legacy=legacy, fill_band=fill, usable=usable, trainable=trainable,
                   floor=has_floor, decimals=decimals, activity=activity,
                   problem=problem, refs=sources(row), y=log1p(float(row['meas_pct']) / 100), forecast=forecast)
    require(not ledger, 'extra excluded IDs')
    return rows


def partitions(rows):
    yield FULL, 'in_sample', rows
    for key in ('family',) + SUBSETS:
        by_value = defaultdict(dict)
        for mid, row in rows.items():
            by_value[row[key]][mid] = row
        for value, subset in sorted(by_value.items()):
            if key == 'family':
                yield 'LOCO:' + value, 'loco', subset
            elif value and sum(row['usable'] for row in subset.values()) >= 3:
                yield 'LOSO:' + key + '=' + value, 'loso_' + key, subset


def split(rows, label, test):
    if label == FULL:
        return list(rows.values()), 0, 0
    problems = {row['problem'] for row in test.values()}
    refs = set().union(*(row['refs'] for row in test.values()))
    other = [row for mid, row in rows.items() if mid not in test]
    different = [row for row in other if row['problem'] not in problems]
    remaining = [row for row in different if not row['refs'] & refs]
    return remaining, len(other) - len(different), len(different) - len(remaining)


def scores(rows, logs):
    result = stats(rows, logs)
    result['within_lenient'] = result.pop('within_noise')
    result.pop('within_one')
    direct, proxy = [], []
    for row, estimate in zip(rows, logs, strict=True):
        difference = abs(100 * expm1(estimate) - 100 * expm1(row['y']))
        noise = float(row['noise_pct'] or 1) / 100 * 100
        if row['floor']:
            direct.append(difference <= noise)
        else:
            proxy.append(difference <= max(1., 3 * noise))
    result.update(n_floor=len(direct), within_one_floor=mean(direct) if direct else None,
                  n_proxy=len(proxy), within_lenient_proxy=mean(proxy) if proxy else None)
    return result


def verify(expected, actual, label):
    require(expected.keys() == actual.keys(), label)
    for key, value in actual.items():
        saved = expected[key]
        require(saved == value or saved is not None and value is not None and abs(saved - value) < 1e-10,
                (label, key, saved, value))


def percentile(errors):
    ordered = sorted(errors)
    pos = .8 * (len(ordered) - 1)
    left = floor(pos)
    return ordered[left] + (ordered[min(left + 1, len(ordered) - 1)] - ordered[left]) * (pos - left)


def audit(snapshot, graph, gated=None):
    rows = prepare(snapshot, graph)
    folds = keyed(strict_json(snapshot, 'folds'), 'fold')
    table = keyed(snapshot.csv('graph/eval/folds.csv').values(), 'fold', 'arm')
    prior = graph.load_constants(None)
    held = {arm: {} for arm in ARMS}
    counts = Counter()
    for label, column, test in partitions(rows):
        fold = folds.pop((label,))
        remaining, problems, spans = split(rows, label, test)
        eligible = [row for row in test.values() if row['usable']]
        training = [row for row in remaining if row['trainable']]
        if label == FULL:
            print('scored', len(eligible), 'fit', len(training), 'null-failed in fit',
                  sum('null_failed' in row['tags'] for row in training))
        exact_keys = dict(n_test=len(eligible), n_train_usable=len(training), purged_same_problem=problems,
                          purged_shared_source=spans)
        require(all(fold[key] == value for key, value in exact_keys.items()), (label, exact_keys))
        verify(fold['zero'], scores(eligible, [0.] * len(eligible)), label + ':zero')
        verify(fold['legacy'], scores(eligible, [row['legacy'] for row in eligible]), label + ':legacy')
        for arm in ARMS:
            detail = fold['arms'][arm]
            constants = detail['constants']
            require(set(constants) == set(detail['fitted']) <= prior.keys() and all(map(isfinite, constants.values())), label)
            require(len(training) == detail['n_fit'], (label, arm, 'fit'))
            current = prior | constants
            fitted = [abs(100 * expm1(row['price'](current, arm)) - 100 * expm1(row['y'])) for row in training]
            require(abs(percentile(fitted) - detail['band_pp']) < 1e-9, (label, arm, 'band'))
            estimates = {mid: row['price'](current, arm) for mid, row in test.items()}
            for mid, prediction in estimates.items():
                field = column + '_' + arm + '_pct'
                saved = test[mid]['forecast'][field]
                expected = f"{100 * expm1(prediction):.{test[mid]['decimals']}f}"
                require(saved == expected, (mid, field, saved, expected))
                counts['prices'] += 1
            outcomes = scores(eligible, [estimates[row['mid']] for row in eligible])
            verify(detail['model'], outcomes, (label, arm, 'model'))
            verify(detail['untrained'], scores(eligible, [row['price'](prior, arm) for row in eligible]),
                   (label, arm, 'prior'))
            saved = table.pop((label, arm))
            if 'gates' in detail:
                from codex_review_gatefit import validate
                validate(label, column, current, arm, training, test, detail, saved, gated)
                counts['gated'] += len(test)
            exact(saved, n_fit=len(training), n_test=len(eligible), purged_same_problem=problems,
                  purged_shared_source=spans, fitted=' '.join(detail['fitted']))
            for field, source in saved.items():
                if field in ('fold', 'arm', 'fitted', 'n_test', 'n_fit', 'purged_same_problem', 'purged_shared_source'):
                    continue
                keys = {'legacy': fold['legacy'], 'zero': fold['zero'], 'untrained': detail['untrained']}
                prefix, _, tail = field.partition('_')
                expected = keys[prefix][tail] if prefix in keys else (detail if field == 'band_pp' else outcomes)[field]
                require((not source and expected is None) or (source and expected is not None and
                        abs(float(source) - expected) <= (.000050001 if 'med_abs_log' in field else .000500001)),
                        (label, arm, field, source, expected))
            if column == 'loco':
                held[arm].update(estimates)
            counts['arms'] += 1
        if column == 'loco':
            print(label, len(eligible), 'train', len(training), 'purged', problems, spans,
                  'structure', brief(outcomes), 'zero', brief(fold['zero']))
    require(not folds and not table and all(group.keys() == rows.keys() for group in held.values()), 'fold roster')
    eligible = [row for row in rows.values() if row['usable']]
    for arm in ARMS:
        print('pooled LOCO', arm, brief(scores(eligible, [held[arm][row['mid']] for row in eligible])))
    print('pooled zero', brief(scores(eligible, [0.] * len(eligible))), 'verified', dict(counts))
    return rows, held


def brief(score):
    return (score['n'], round(score['spearman'], 5) if score['spearman'] is not None else None,
            round(score['med_abs_log'], 5), round((score['within_one_floor'] or 0) * score['n_floor']), score['n_floor'])


def quality(rows, held):
    def flags(row):
        if not row['solution']:
            yield 'no solution'
        if not row['base_us']:
            yield 'no baseline'
        if row['case'] in EXCLUDED:
            yield 'unpriced control'
        for field in ('geometry_proxy', 'null_failed'):
            if field in row['tags']:
                yield field
        coverage = row['coverage']
        strict = re.match(r'([0-9]+) strict of ([0-9]+)', coverage)
        if strict and int(strict[1]) < int(strict[2]):
            yield 'partial strict'
        if coverage.startswith('1 reps') or 'incomplete' in coverage:
            yield 'one rep or labeled incomplete'

    direct = [row for row in rows.values() if row['usable'] and row['floor']]
    retained = [row for row in direct if not set(flags(row))]
    print('recorded-floor flags, overlapping', dict(Counter(flag for row in direct for flag in flags(row))))
    successful = [row for row in rows.values() if row['usable'] and 'null_failed' not in row['tags']]
    for label, subset in [('published floor', direct), ('null-clean', successful), ('metadata screen', retained)]:
        for family in ['all'] + sorted({row['family'] for row in subset}):
            frame = [row for row in subset if family == 'all' or row['family'] == family]
            results = [brief(scores(frame, [held[arm][row['mid']] for row in frame])) for arm in ARMS]
            print(label, family, len({row['problem'] for row in frame}), *results, brief(scores(frame, [0.] * len(frame))))
    for label, column, test in partitions(rows):
        if column != 'loco':
            continue
        training, _, _ = split(rows, label, test)
        examples = [row for row in training if row['trainable']]
        print(label, 'null-failed train/test', sum('null_failed' in row['tags'] for row in examples),
              sum(row['usable'] and 'null_failed' in row['tags'] for row in test.values()))


def regimes(snapshot, graph, rows):
    eligible = [row for row in rows.values() if row['usable']]
    folds = keyed(strict_json(snapshot, 'folds'), 'fold')
    prior = graph.load_constants(None)
    estimates = defaultdict(dict)
    for row in eligible:
        base, _, errors = graph.apply_edit(cell_of(row, False), graph.parse_edit(row['base_edit']))
        require(not errors, row['mid'])
        arch = graph.arch_of(base)
        sizes = graph.regime(base)
        height, width, depth, batch = (base[field] for field in ('M', 'N', 'K', 'batch'))
        traffic = (height * depth * sizes['bpe'] + width * depth * sizes['bpe_b'] + height * width * sizes['bpe_d'])
        rho = traffic * 1000 * graph.peak_tflops(arch, graph.dtype_of(base)) / (2 * height * width * depth * arch['dram_gbs'])
        tiles = ((height - 1) // base['MT0'] + 1) * ((width - 1) // base['MT1'] + 1) * batch
        fill = tiles * max(1, base.get('GSU', 1) or 1) / arch['cu']
        require(abs(float(row['rho']) - rho) <= .000050001, (row['mid'], rho, row['rho']))
        exact(row, token_band=('t1', 't16', 't64', 't128', 't512', 't2048', 't8192')[
                  sum(width >= bound for bound in (2, 32, 96, 256, 1024, 4096))],
              rho_band='memory' if rho >= 2 else 'compute' if rho < .6 else 'transition',
              k_band=('K<2k', 'K2-4k', 'K4-8k', 'K>8k')[sum(depth >= bound for bound in (2048, 4097, 8193))],
              fill_band=('fill<1', 'fill1-4', 'fill4-16', 'fill>=16')[sum(fill >= bound for bound in (1, 4, 16))])
        for axis in SUBSETS:
            params = folds['LOSO:' + axis + '=' + row[axis],]['arms']['anchored']['constants']
            estimates[axis][row['mid']] = row['price'](prior | params, 'anchored')

    def report(label, axis, records):
        if not records:
            print('regime', label, 'empty')
            return
        by_problem = defaultdict(list)
        prices = [estimates[axis][row['mid']] for row in records]
        for row, estimate in zip(records, prices, strict=True):
            by_problem[row['problem']].append((abs(estimate - row['y']), abs(row['y'])))
        balanced = [median(median(error[index] for error in group) for group in by_problem.values())
                    for index in (0, 1)]
        actual = brief(scores(records, prices))
        zero = brief(scores(records, [0.] * len(prices)))
        print('regime', label, axis, 'n/groups', len(records), len(by_problem), 'log', actual[2], zero[2],
              'balanced', *(round(value, 5) for value in balanced), 'floor', actual[3], zero[3], actual[4])

    for axis in SUBSETS:
        for bucket in sorted({row[axis] for row in eligible}):
            report(bucket, axis, [row for row in eligible if row[axis] == bucket])
    joint = [row for row in eligible if row['rho_band'] == 'memory' and int(row['K']) > 4096
             and row['fill_band'] != 'fill>=16']
    for label, subset in [('joint', joint), ('incumbent', [row for row in joint if row['family'] != 'kernel_substitution']),
                          ('underfill', [row for row in joint if row['fill_band'] == 'fill<1'])]:
        print(label, 'families', dict(Counter(row['family'] for row in subset)))
        for axis in ('rho_band', 'k_band', 'fill_band'):
            report(label, axis, subset)
    small = [row for row in eligible if row['token_band'] == 't16']
    family = [row for row in small if row['family'] == 'su_removal']
    exact_edits = [row for row in family if row['edit'] in ('remove_node(StaggerU)', 'add_node(USO,mode=1)')]
    print('t16 N', dict(Counter(row['N'] for row in small)), 'edits', dict(Counter(row['edit_id'] for row in small)))
    for label, subset in [('all', small), ('removal', family), ('exact', exact_edits)]:
        prediction = [100 * expm1(estimates['token_band'][row['mid']]) for row in subset]
        actual = [float(row['meas_pct']) for row in subset]
        print('t16', label, len(subset), 'pred/obs/over', median(prediction), median(actual),
              sum(price > value for price, value in zip(prediction, actual, strict=True)))
    for arm in ARMS:
        printed = [(float(row['forecast'][f'loso_token_band_{arm}_pct']), float(row['meas_pct'])) for row in small]
        print('t16', arm, 'signed/absolute/tie', sum(price > value for price, value in printed),
              sum(abs(price) > abs(value) for price, value in printed), sum(price == value for price, value in printed))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('core')
    parser.add_argument('--quality', action='store_true')
    parser.add_argument('--regimes', action='store_true', help='rebuild LOSO band labels and the joint regime')
    args = parser.parse_args()
    source = Snapshot(args.core)
    with load(source) as model:
        records, predictions = audit(source, model)
        if args.quality:
            quality(records, predictions)
        if args.regimes:
            regimes(source, model, records)
