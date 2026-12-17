#!/usr/bin/env python3
"""Usage: codex_review_struct_report4.py STRUCT_REV [--native] — check all published panels, intervals and rows."""

import argparse
from collections import Counter
from datetime import datetime
import re
from statistics import median
import subprocess
import sys

import numpy as np
from scipy.stats import rankdata

from codex_review_cross4 import read
from codex_review_fill_guard4 import snapshot
from codex_review_id4 import near, timeline
from codex_review_mag import digest
from codex_review_pub4 import published
from codex_review_queue import require
from codex_review_struct_guard4 import FILES, MODULES
from codex_review_struct_id4 import FREEZE_SHA, LOCKED
from codex_review_struct_score4 import PANELS, RESULTS, TEST, deletions, readout
from codex_review_struct_trials4 import BATCHES, FROZEN, RAW, clocks


SCORED = 'e0cc1a380f9'
HELD = 'graph/edits/codex-struct-heldout.json'
SCORES = 'graph/codex-struct/scores.json'
SCOPES = ('cap', 'under', 'full')


def columns(sample, pooled):
    result = sample.prices.copy()
    result['prior'] = result['model'] = result.pop('struct')
    if pooled:
        for family in SCOPES:
            for base in ('zero', 'p3'):
                result[family + '_on_' + base] = result['model'] if sample.family == family else result[base]
    return result


def holdings(source, samples, batches):
    frozen = read(source, FROZEN)
    document = read(source, HELD)
    forecast, observed = [published('codex-struct', revision).rev for revision in (LOCKED, RESULTS)]
    near(document, dict(forecast=forecast, measurement=observed, forecast_sha256=FREEZE_SHA,
                        schema='codex-struct/heldout/1', regime=frozen['regime'], overlay=FROZEN + ':overlay'))
    require(list(document['edits']) == [sample.label for sample in samples] and tuple(document['batches']) == TEST,
            'case sequence')
    latest = max(clocks(forecast))
    for batch, fields in batches.items():
        stamp = source.text(RAW + batch + '-gate.txt').splitlines()[0].split()[-1]
        start = datetime.fromisoformat(fields['start'])
        require(latest < datetime.fromisoformat(stamp) < start < min(clocks(observed)), 'chronology')
        latest = start
        near(document['batches'][batch], fields | {'gate_start': stamp})
    sizes = Counter()
    for sample in samples:
        label = sample.label
        before = frozen['predictions'][label]
        batch, = [name for name in TEST if label in BATCHES[name]]
        path = RAW + batch + '-measure.txt'
        lines = source.text(path).splitlines()
        first, = [index for index, line in enumerate(lines, 1) if line.startswith(f'BIND {label} 0 ')]
        last, = [index for index, line in enumerate(lines, 1) if line.startswith(f'END {label} ')]
        require(last - first == (38 if batch == 'cap' else 42), 'trial line span')
        retained = sample.observed.copy()
        measured = retained.pop('delta_pct')
        fields = ('family', 'index', 'uid', 'symbol_sha256', 'problem', 'trigger', 'edit', 'edge_ids', 'trial_batch')
        expected = {key: before[key] for key in fields}
        expected.update(retained, prices=columns(sample, False), measured_delta=measured, groups=sample.groups,
                        contributions_pp=before['prediction']['contributions_pp'], evidence=f'{path}:{first}-{last}')
        row = document['edits'][label]
        require(expected.keys() == row.keys(), 'unexpected heldout fields')
        near(row, expected, label)
        groups = [int(line.split()[12]) for line in lines[first - 1:first + 1]]
        require(groups[1] == groups[0] * before['arms'][1]['word'] if batch != 'cap' else groups[0] == groups[1],
                'wrong expansion')
        if groups[0] != row['groups']:
            sizes[batch, row['groups'], groups[0]] += 1
    print('heldout line/identity/price checks', len(samples), 'cohort vs reference grid differences', dict(sizes))


def interval(values):
    return np.quantile(values, [.025, .975], method='linear').tolist()


def ranks(forecasts, actual, draws):
    predictions = np.stack((forecasts, actual))
    def correlations(pairs):
        first, second = rankdata(pairs, axis=-1, method='average')
        first -= np.mean(first, axis=-1, keepdims=True)
        second -= np.mean(second, axis=-1, keepdims=True)
        norms = np.linalg.norm(first, axis=-1) * np.linalg.norm(second, axis=-1)
        return np.sum(first * second, axis=-1)[norms > 0] / norms[norms > 0]
    point = correlations(predictions[:, None, :])
    valid = correlations(predictions[:, draws])
    return dict(spearman=point.item() if point.size else None, interval=interval(valid) if valid.size else None,
                defined_resamples=len(valid))


def verify_panel(name, samples, report, counts):
    rows = [sample for sample in samples if sample.member(name)]
    pins = sorted({row.pin for row in rows})
    names = sorted(columns(rows[0], name == 'pooled'))
    actual = np.array([row.observed['delta_pct'] for row in rows])
    forecast = np.array([[columns(row, name == 'pooled')[key] for row in rows] for key in names])
    zero, model, previous = [names.index(key) for key in ('zero', 'model', 'p3')]
    near(report, dict(cases=[row.label for row in rows], pins=pins, gap_omitting_each_pin=deletions(rows),
                      zero_forecasts=int(np.sum(forecast[model] == 0.))), name)
    losses = np.abs(np.log1p(forecast / 100) - np.log1p(actual / 100))
    collapsed = np.stack([np.median(losses[:, [row.pin == pin for row in rows]], axis=1) for pin in pins], axis=1)
    for key, matrix in [('problems', losses), ('equal_pin', collapsed)]:
        require(set(names) == report[key].keys(), 'missing comparator')
        size = matrix.shape[1]
        draws = np.random.default_rng(20261216).integers(0, size, (10000, size))
        distribution = np.median(matrix[:, draws], axis=-1)
        center = np.median(matrix, axis=1)
        for column, method in enumerate(names):
            summary = dict(median=float(center[column]), interval=interval(distribution[column]),
                           gap_vs_zero=float(center[column] - center[zero]),
                           gap_ci=interval(distribution[column] - distribution[zero]),
                           model_minus_control=float(center[model] - center[column]),
                           model_minus_control_ci=interval(distribution[model] - distribution[column]))
            counts['summaries'] += 1
            counts['loss_intervals'] += 3
            if method.endswith('_on_p3'):
                summary.update(gap_vs_p3=float(center[column] - center[previous]),
                               gap_vs_p3_ci=interval(distribution[column] - distribution[previous]))
                counts['loss_intervals'] += 1
            if key == 'problems' and method in ('model', 'zero', 'p3'):
                summary['rank'] = ranks(forecast[column], actual, draws)
                counts['nonconstant_rank' if summary['rank']['spearman'] is not None else 'undefined_rank'] += 1
            published_values = report[key][method]
            require(published_values.keys() == summary.keys(), ('unknown fields', key, method))
            near(published_values, summary, name + '.' + key + '.' + method)


def decisions(rows, primary):
    selected = {row.label: row for row in rows if row.member('grid8')}
    effects, correct = {}, 0
    for pair in ('K1', 'K2', 'K3'):
        short, long = [selected[pair + suffix] for suffix in 'sl']
        lower, upper = [columns(row, False) for row in (short, long)]
        difference = short.observed['delta_pct'] - long.observed['delta_pct']
        predicted = {name: value - upper[name] for name, value in lower.items()}
        match = difference * predicted['model'] > 0
        effects[pair] = dict(index=short.pin, measured_pp=difference, predicted_pp=predicted, correct=match)
        correct += int(match)
    score = {model: median(sample.contrast(method).losses()[0] for sample in selected.values())
             for model, method in [('model', 'struct'), ('no_cold', 'no_cold')]}
    passes = correct >= 2 and score['model'] < score['no_cold']
    near(primary['k_order'], dict(pairs=effects, complete=3, hits=correct, median_error=score, passes=passes))
    panels = primary['panels']
    expected = {}
    for scope in SCOPES:
        report = panels[scope]
        checks = dict(resolved=report['problems']['model']['gap_ci'][1] < 0,
                      multiple_pins=len(report['pins']) >= 2, equal_pin=report['equal_pin']['model']['gap_vs_zero'] < 0,
                      pooled_no_worse=panels['pooled']['problems'][scope + '_on_zero']['gap_vs_zero'] <= 0)
        if scope == 'under':
            checks.update(cold_order=passes, **{key: panels[key]['problems']['model']['gap_vs_zero'] < 0
                                               for key in ('grid8', 'grid40')})
        expected[scope] = dict(checks=checks, passes=all(checks.values()))
    pooled = panels['pooled']['problems']
    combined = dict(resolved=pooled['model']['gap_ci'][1] < 0,
                    no_worse_in_any_family=max(panels[key]['problems']['model']['gap_vs_zero'] for key in SCOPES) <= 0)
    expected['combined'] = dict(checks=combined, passes=all(combined.values()))
    require(primary['decision'] == expected and not any(info['passes'] for info in expected.values()), 'decision drift')
    print('all four rejected; P3 vs zero pooled', pooled['p3']['gap_vs_zero'], pooled['p3']['gap_ci'],
          'rank', pooled['p3']['rank']['spearman'])


def native(source, extra=None):
    receipts = {'score': (HELD, SCORES), **(extra or {}), 'test_struct': ()}
    paths = [RAW + batch + '-' + stage + '.txt' for batch in BATCHES for stage in ('gate', 'measure')]
    paths.extend(path for files in receipts.values() for path in files)
    modules = [*MODULES, 'codex_struct/stats', *('codex_struct/' + name for name in receipts)]
    with snapshot(source, (*FILES, *paths), modules) as (root, env):
        env.pop('PYTHONPATH', None)
        for name, files in receipts.items():
            proc = subprocess.run([sys.executable, '-B', 'tools/codex_struct/' + name + '.py'], cwd=root,
                                  capture_output=True, timeout=120, env=env)
            require(proc.returncode == 0, (name, 'control failure', proc.stderr.splitlines()[-1:]))
            if files:
                require(all(digest(source, path).encode() in proc.stdout for path in files), 'not regenerated')
                print('native', name, 'byte-identical')
            else:
                total, = re.findall(rb'Ran (\d+) tests', proc.stderr)
                print('native tests', int(total))


def audit(source):
    timeline(source, ((SCORED, (HELD, SCORES)),), start=RESULTS)
    samples, batches = readout(source)
    holdings(source, samples, batches)
    report = read(source, SCORES)
    near(report, dict(schema='codex-struct/score/1', heldout_sha256=digest(source, HELD), seed=20261216,
                      paired_resamples=10000, all_valid=dict(identical_to='primary', excluded=[])))
    require(all(sample.observed['retained'] for sample in samples), 'mask mismatch')
    primary = report['primary']
    require(set(PANELS) == primary['panels'].keys(), 'panel coverage')
    counts = Counter()
    for name in PANELS:
        verify_panel(name, samples, primary['panels'][name], counts)
    print('reconciled', dict(counts))
    decisions(samples, primary)
    return samples


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('revision')
    parser.add_argument('--native', action='store_true', help='replay the peer CPU scorer and tests in an isolated snapshot')
    args = parser.parse_args()
    target = published('codex-struct', args.revision)
    audit(target)
    if args.native:
        native(target)
