#!/usr/bin/env python3
"""Usage: codex_review_tierback.py TRUSTED_MAG_REV [--diagnose] [--report PATH] — fixed-vector replay, no fit."""

import argparse
from collections import defaultdict
import json
import math

from codex_review_archive2 import keyed
from codex_review_corefolds import load
from codex_review_graphrows import Snapshot
from codex_review_mag_id import binding, close
from codex_review_mag_score import PRICES, replay, summary
from codex_review_pub3 import before, introduced
from codex_review_queue import require
from codex_review_tier3 import ARMS, price, problem
from codex_review_tierfit import EDIT, FIT, MODES, PRED, REPORT, SPLIT, UPPER, forecast, freeze_at
from codex_review_tierscore import by_problem, errors, fold_vectors


FOLDS = 'graph/eval/graph-mag-split-lowo-folds.json'
CHOICE = 'graph/eval/graph-mag-split-choice-check.json'
COMPOSITE = 'graph/eval/graph-mag-split-composite.json'


def independent_folds(snapshot, source, model, vectors, fit, rows, plan, probes):
    published = introduced(snapshot, FOLDS)
    before(introduced(snapshot, COMPOSITE), published)
    require(introduced(snapshot, CHOICE).rev == published.rev, 'choice publication')
    saved = json.loads(published.text(FOLDS))
    require(saved['reproduces'] == binding(source, FIT) and saved['model'] == 'E0' and
            set(saved['folds']) == set(MODES), 'fit binding')
    choice = json.loads(published.text(CHOICE))
    require(choice['cells'] == fit['cells'] and not choice['E1_strictly_better'] and
            choice['split_constants'] == {key: vectors['anchored'][key] for key in SPLIT}, 'choice binding')
    weights = {(row['M'], row['K']) for row in rows.values()}
    for mode in MODES:
        records = keyed(fit['arms'][mode]['rows'], 'cell_id', 'arm')
        cases, controls = {}, defaultdict(list)
        for (key, arm), row in rows.items():
            cell = problem(plan[key], probes[key])
            anchor = float(row['t_base_us']) if mode == 'anchored' else None
            observed = float(row['delta_pct'])
            cases[key, arm] = (cell, anchor, observed, math.hypot(float(row['floor_pct']) / 100, .01))
            if mode == 'anchored':
                terms, _, _ = price(model, cell, ARMS[arm], vectors[mode], anchor)
                for name, costs in terms.items():
                    controls[name].append((100 * math.expm1(math.fsum(costs.values())), observed))
        if controls:
            measured = {name: errors(items) for name, items in controls.items()}
            close(choice['models'], measured, 'purged scores')
            require(measured['E1']['med_abs_log'] == measured['E0']['med_abs_log'], 'choice not tied')
        held, scores, costs = set(), [], []
        for fold in saved['folds'][mode]:
            weight = tuple(fold['held_out_weight'][field] for field in ('M', 'K'))
            require(weight in weights - held, 'missing or duplicate weight')
            held.add(weight)
            parameters = fold['constants']
            require(tuple(parameters) == SPLIT and all(0 <= parameters[key] <= limit for key, limit in
                    zip(SPLIT, UPPER, strict=True)), 'fold bounds')
            vector = vectors[mode] | parameters
            ids, loss = [], []
            for (key, arm), (cell, anchor, observed, scale) in cases.items():
                terms, _, _ = price(model, cell, ARMS[arm], vector, anchor)
                estimate = math.fsum(terms['E0'].values())
                if (str(cell['M']), str(cell['K'])) == weight:
                    ids.append(f'{key}/{arm}')
                    predicted = 100 * math.expm1(estimate)
                    close(predicted, records[key, arm]['lowo_pct'], 'fold forecast')
                    scores.append((predicted, observed))
                else:
                    residual = (estimate - math.log1p(observed / 100)) / scale
                    loss.append(math.hypot(1, residual) - 1)
            require(ids == fold['held_out_cells'] and len(loss) == 12, 'fold mask')
            close(fold['cost'], math.fsum(loss), 'fold objective')
            costs.append(fold['cost'])
        require(held == weights and len(scores) == len(rows), 'incomplete test')
        close(fit['arms'][mode]['lowo'], errors(scores), 'LOWO results')
        print('LOWO', mode, 'costs', [round(value, 5) for value in costs], 'scores', errors(scores))


def backtest(snapshot, source, rows, report_path, diagnose):
    published = introduced(snapshot, COMPOSITE)
    before(source, published)
    require(introduced(published, REPORT).rev == published.rev, 'composite order')
    report = json.loads(snapshot.text(report_path))
    composite = json.loads(published.text(COMPOSITE))
    require(report['frozen'] == binding(source, EDIT) and composite['split_heldout'] == binding(source, PRED) and
            composite['section2'] == binding(source, PRICES) and composite['label'].startswith('post hoc'), 'inputs')
    observed = {mid: row for mid, row in rows.items() if row['case'] == 'option_b'}
    forecasts = {row['mid']: row for row in source.csv(PRED).values()}
    require(list(observed) == list(forecasts) and len(observed) == 12 and len(rows) == 893, 'historical support')
    updated, results = dict(rows), []
    for mid, row in observed.items():
        data = dict(mid=mid, edit_id=row['edit_id'], problem='|'.join(row['problem']), meas_pct=row['observed'], zero=0.)
        require(data['problem'] == forecasts[mid]['problem'], 'problem mismatch')
        updated[mid] = dict(row)
        for mode in MODES:
            data['section2_id_' + mode] = row['id_' + mode]
            data['phase1_loco_' + mode] = row['p1_loco_' + mode]
            predicted = float(forecasts[mid]['split_' + mode + '_pct'])
            data['split_' + mode] = updated[mid]['id_' + mode] = predicted
        results.append(data)
    require(len(results) == len(report['by_row']) and len(report['rows']) == len(report['per_problem']) == 7, 'arms')
    conflicts, initial = [], {}
    for record, expected in zip(report['by_row'], results, strict=True):
        require(record.keys() == expected.keys(), 'record schema')
        first = initial.setdefault((expected['problem'], expected['edit_id']), expected)
        for field, value in expected.items():
            if field in report['rows'] and record[field] != value:
                conflicts.append((record['mid'], field))
                print('by_row mismatch', record['mid'], field, 'emitted/expected', record[field], value)
                require(record[field] == first[field], 'not the first-matching price')
            else:
                close(record[field], value, expected['mid'])
    for name in report['rows']:
        pairs = [(item[name], item['meas_pct']) for item in results]
        grouped = defaultdict(list)
        for item, pair in zip(results, pairs, strict=True):
            grouped[item['problem']].append(pair)
        require(len(grouped) == 2 and all(len(values) == 6 for values in grouped.values()), 'problem balance')
        stats = errors(pairs)
        per = by_problem({key: errors(values) for key, values in grouped.items()}, 'gfx1201|')
        close(report['rows'][name], stats, name)
        close(report['per_problem'][name], per, name)
        emitted = errors([(item[name], item['meas_pct']) for item in report['by_row']])
        if emitted['spearman'] != stats['spearman']:
            print('rank from emitted rows', name, round(emitted['spearman'], 6))
        signs = sum(prediction * value > 0 for prediction, value in pairs)
        print(name, 'row/problem/rank/signs', round(stats['med_abs_log'], 6), round(per['med_abs_log'], 6),
              None if stats['spearman'] is None else round(stats['spearman'], 6), signs)
    for name, statistics in [('pooled_rows', summary(updated)), ('pooled_rows_section2_only', summary(rows)),
                             ('pooled_problems', summary(updated, True))]:
        close(composite[name], {field: statistics[field] for field in composite[name]}, name)
        print(name, 'anchored/structure/zero', *(round(statistics[key], 6) for key in ('id_anchored', 'id_structure', 'zero')))
    expected = {(mid, name + '_anchored') for mid in ('m2fd9e8d811', 'm8ad848399a')
                for name in ('split', 'section2_id', 'phase1_loco')}
    require((set(conflicts) == expected and len(conflicts) == 6) if diagnose else not conflicts,
            'by_row mismatches: ' + str(len(conflicts)))


def audit(snapshot, report_path, diagnose):
    original, source, plan, probes, fit, rows = freeze_at(snapshot)
    historical, _ = replay(source)
    with load(original) as model:
        vectors = fold_vectors(original, model)
        forecast(source, model, vectors, fit)
        independent_folds(snapshot, source, model, vectors, fit, rows, plan, probes)
        backtest(snapshot, source, historical, report_path, diagnose)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mag')
    parser.add_argument('--diagnose', action='store_true', help='require the exact six historical R47 mismatches')
    parser.add_argument('--report', default=REPORT)
    args = parser.parse_args()
    audit(Snapshot(args.mag), args.report, args.diagnose)
