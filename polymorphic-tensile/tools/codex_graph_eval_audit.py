#!/usr/bin/env python3
"""Usage: python3 tools/codex_graph_eval_audit.py [--check] (Git + CPU, no optimizer).

Rebuild the first published evaluation from the pinned price primitives and
fold constants. Do not import its evaluator, refit, or use runtime defaults.
"""

import argparse
import json
import math
from collections import defaultdict
from statistics import mean, median
from tempfile import TemporaryDirectory

from codex_graph_audit import audit, physical_lines, records, text
from codex_graph_compare import EVALUATION, load_peer
from codex_graph_evidence import OUT, check, publish, table
from codex_graph_model import spearman


def identities(row):
    path, ranges = row['source'].rsplit(':', 1)
    problem = tuple(row[key] for key in ('arch', 'M', 'N', 'K', 'batch'))
    typed = problem + tuple(row[key] for key in ('dtype', 'transA', 'transB'))
    return dict(source={(path, line) for line in physical_lines(ranges)},
                typed={typed}, problem={problem}, pin={row['cell_key']})


def partitions(rows, label):
    family, _, value = label.partition(':')
    if family == 'LOCO':
        key = 'case'
        column = 'loco_pct'
    elif family == 'LOSO':
        key, value = value.split('=')
        column = f'loso_{key}_pct'
    else:
        key = None
        column = 'in_sample_pct'
    test = [row for row in rows if key is None or row[key] == value]
    train = [row for row in rows if key is None or row[key] != value]
    retained = [row for row in train if row['valid'] != 'FAIL'
                and row['case'] not in ('kernel_substitution', 'codegen_kring')]
    return column, len(train), retained, test


def price(core, ingest, row, constants, anchored):
    cell = ingest.row_cell(row)
    if not anchored:
        cell.pop('base_us', None)
    base, _, _ = core.apply_edit(cell, core.parse_edit(row['base_edit']))
    edit, _, _ = core.apply_edit(base, core.parse_edit(row['edit']))
    if edit.get('TPS') == 'SK' and base.get('TPS') != 'SK':
        structure = core.streamk_structure(edit)
        change = core.streamk_from_structure(structure, constants, bool(edit.get('WQS')), cell.get('base_us'))
        return math.log1p(max(-0.99, change))
    if row['edit_id'] == 'ws_SQ':
        return math.log1p(constants['ws_atomic'])
    before, _ = core.log_cost(base, constants)
    after, _ = core.log_cost(edit, constants)
    return sum(after.values()) - sum(before.values())


def score(rows, logs):
    observed = [math.log1p(float(row['meas_pct']) / 100) for row in rows]
    prices = [100 * math.expm1(value) for value in logs]
    actual = [100 * math.expm1(value) for value in observed]
    errors = [abs(pred - obs) for pred, obs in zip(prices, actual, strict=True)]
    noise = [float(row['noise_pct'] or 1) for row in rows]
    bands = [max(1, 3 * floor) for floor in noise]
    resolved = [index for index, value in enumerate(actual) if abs(value) > bands[index]]
    direct = [error <= floor for row, error, floor in zip(rows, errors, noise) if row['noise_pct']]
    return dict(spearman=spearman(prices, actual) if len(rows) >= 5 else None,
                med_abs_log=median(abs(pred - obs) for pred, obs in zip(logs, observed)),
                within_noise=mean(error <= band for error, band in zip(errors, bands)),
                n_resolved=len(resolved),
                sign_acc=mean(prices[index] * actual[index] > 0 for index in resolved) if resolved else None,
                within_recorded=mean(direct) if direct else None, n_recorded=len(direct),
                within_1pp=mean(error <= 1 for error in errors))


def verify_metrics(actual, published):
    for key in ('spearman', 'med_abs_log', 'within_noise', 'n_resolved', 'sign_acc'):
        value = published[key]
        check((actual[key] is None and math.isnan(value)) or
              (actual[key] is not None and abs(actual[key] - value) < 1e-9),
              f'fold {key}: expected {value}, reconstructed {actual[key]}')


def stream_decisions(core, ingest, rows, constants):
    for anchored, fixed in [(True, True), (False, True), (False, False)]:
        prices = constants if fixed else dict(constants, t_fixed_us=0.0)
        for row in rows:
            value = price(core, ingest, row, prices, anchored)
            threshold = max(1, 3 * float(row['noise_pct'] or 1))
            actual = float(row['meas_pct'])
            predicted = 100 * math.expm1(value)
            yield dict(mid=row['mid'], edit=row['edit_id'], shape=row['shape'],
                       base_time=anchored, fixed_prior=fixed, flags=row['flags'],
                       matched=not {'invalid', 'intent'}.intersection(row['flags'].split(';')),
                       pred_pct=predicted, meas_pct=actual, band=threshold,
                       enable_peer=predicted < -threshold, enable_1pp=predicted < -1,
                       gain=actual < -threshold, loss=actual > threshold)


def review(core, ingest):
    rows = list(records(EVALUATION, 'graph/measurements.csv').values())
    forecasts = {row['mid']: row for row in records(EVALUATION, 'graph/eval/predictions.csv').values()}
    folds = json.loads(text(EVALUATION, 'graph/eval/folds.json'))
    sources = {row['mid']: row for row in audit(EVALUATION)}
    check(len(rows) == len(forecasts) == len(sources) == 857, 'snapshot coverage drift')
    for row in rows:
        key = row['mid']
        check(forecasts[key]['source'] == sources[key]['source'] == row['source']
              and sources[key]['error_pp'] <= 0.00051, 'source drift: ' + key)
    annotated = [dict(row, flags=sources[row['mid']]['flags'], ids=identities(row)) for row in rows]
    decisions, results = [], []
    for fold in folds:
        label, constants = fold['fold'], fold['constants']
        column, count, train, held = partitions(annotated, label)
        test = [row for row in held if row['valid'] != 'FAIL']
        check(count == fold['n_train'] and len(test) == fold['model']['n'], label)
        seen = defaultdict(set)
        for row in train:
            for name, keys in row['ids'].items():
                seen[name].update(keys)
        overlap = {name + '_overlap': sum(bool(row['ids'][name] & keys) for row in test)
                   for name, keys in seen.items()}
        anchored = []
        for row in held:
            prediction = price(core, ingest, row, constants, True)
            recorded = forecasts[row['mid']][column]
            check(f'{100 * math.expm1(prediction):.3f}' == recorded, f"{label} {row['mid']}")
            if row['valid'] != 'FAIL':
                anchored.append(prediction)
        unanchored = [price(core, ingest, row, constants, False) for row in test]
        metrics = score(test, anchored)
        verify_metrics(metrics, fold['model'])
        zero = score(test, [0.0] * len(test))
        verify_metrics(zero, fold['zero'])
        no_base = score(test, unanchored)
        results.append(dict(fold=label, published_train=count, fit=len(train), scored=len(test),
                            **overlap, unvalidated=sum(row['valid'] != 'yes' for row in test),
                            **metrics, anchor_changes=sum(abs(left - right) > 1e-10
                                                         for left, right in zip(anchored, unanchored)),
                            no_base_rho=no_base['spearman'], no_base_log=no_base['med_abs_log'],
                            no_base_1pp=no_base['within_1pp'], zero_log=zero['med_abs_log'],
                            zero_1pp=zero['within_1pp']))
        if label == 'LOCO:streamk':
            decisions.extend(stream_decisions(core, ingest, test, constants))
    return results, decisions


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    with TemporaryDirectory() as directory:
        folds, decisions = review(*load_peer(directory, EVALUATION))
    publish(OUT / 'core-fold-audit.csv', table(folds), args.check)
    publish(OUT / 'core-stream-audit.csv', table(decisions), args.check)
    loco = [fold for fold in folds if fold['fold'].startswith('LOCO:')]
    print(len(folds), 'folds verified;', {key: sum(fold[key] for fold in loco)
                                       for key in ('scored', 'source_overlap', 'typed_overlap',
                                                   'problem_overlap', 'anchor_changes')})
    for name in ('enable_peer', 'enable_1pp'):
        for base, fixed in ((True, True), (False, True), (False, False)):
            matched = [row for row in decisions if row['matched'] and row['base_time'] == base
                       and row['fixed_prior'] == fixed]
            enabled = [row for row in matched if row[name]]
            print(name, 'base', base, 'fixed', fixed, 'matched', len(matched), 'enabled', len(enabled),
                  'gains', sum(row['gain'] for row in enabled), 'losses', sum(row['loss'] for row in enabled))


if __name__ == '__main__':
    main()
