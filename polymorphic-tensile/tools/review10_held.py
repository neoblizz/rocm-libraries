#!/usr/bin/env python3
"""Usage: python3 -B tools/review10_held.py [E F G L L2] (independent timed replay)."""

import json
from math import log1p
from statistics import median
import sys

import numpy as np

from review10_live import RESULT, blob, check, require
from review10_score import check_group, comparisons, measurement, primary_interval, resolutions


def close(left, right):
    return np.allclose(left, right, rtol=0, atol=1e-11)


def observations(trace, report):
    first, repeats = [{case: measurement(record['pairs']['ST'][0]) for case, record in trace[name].items()}
                      for name in ('rows', 'replicates')]
    results = resolutions(first, repeats)
    noise = report['noise']
    gaps = [abs(log1p(record['observed']/100) - log1p(first[case]['observed']/100)) for case, record in repeats.items()]
    small = [item for item in results.values() if abs(item['observed']) < 3]
    require(noise['replicated'] == len(repeats) and close([noise['median_drift_pct'], noise['p90_drift_pct']],
            100*np.expm1(np.percentile(gaps, [50, 90]))) and noise['below_three'] == len(small) and
            noise['below_three_resolved'] == sum(item['resolved'] for item in small) and
            close(noise['median_within_sd_pp'], median(item['sd_pp'] for item in first.values())), 'drift')
    for name, column in [('mirror_resolved', 'floor'), ('drift_resolved', 'combined')]:
        require(noise[name] == sum(abs(item['observed']) > item[column] for item in results.values()), name)
    return results, repeats


def interval(errors, left, right, seed, published=None, exercised=True):
    size = len(errors[left]) if errors else 0
    if published is not None:
        require(published['contrast'] == left + ' minus ' + right and published['seed'] == seed and
                published['n'] == size and published['draws'] == (10000 if size else 0), 'bootstrap protocol')
    if not size:
        require(published is None or all(published[key] is None for key in
                ('difference', 'interval95', 'upper_below_zero')), 'empty interval')
        return None
    point, low, high, passed = primary_interval(errors, left, right, seed)
    if published is not None:
        require(close([published['difference'], *published['interval95']], [point, low, high]) and
                (passed if exercised else None) == published['upper_below_zero'], (left, right, size))
    return tuple(round(value, 7) for value in (point, low, high))


def category(row):
    if 'logic_file' in row:
        return f"GA{row['ga']}/" + ('g1' if row['natural'] == 1 else 'g>1')
    if row['ga'] == 2:
        return row['stratum'] + ('/g1' if row['natural'] == 1 else '/g>1')
    return 'GA3/' + ('g' + str(row['natural']) if row.get('stratum', 'primary') == 'primary' else row['stratum'])


def marginals(rows, results, costs, report, seed):
    axes = ('dtype', 'input_output', 'layout', 'macro_class', 'size_class')
    require(report['strata'].keys() == set(axes), 'marginal axes')
    for axis in axes:
        groups = {}
        if axis == 'size_class':
            groups = {f'{size}/{depth}K': [] for size in ('small', 'medium', 'large')
                      for depth in ('short', 'mid', 'long')}
        for case, row in rows.items():
            fields = dict(row, dtype=row['cell']['dtype'], input_output=row['cell']['dtype'] + '/' + row['out'])
            groups.setdefault(fields[axis], []).append(case)
        require(groups.keys() == report['strata'][axis].keys(), axis)
        for name, keys in groups.items():
            stats = report['strata'][axis][name]
            errors = check_group(keys, results, costs, report['methods'], stats, False)
            interval(errors, 'Fp', 'F0', seed, stats['primary_contrast'])
        print(axis, len(groups), 'marginal groups verified')


def run(panel):
    revision = {'L': 'ed5c4b14b41', 'L2': 'e34b4db03e0'}.get(panel, RESULT)
    rows, trace, costs = check(panel, revision)
    prefix = 'graph/eval10/' + panel.lower() + '-'
    report = json.loads(blob(revision, prefix + 'score.json'))
    labels = list(map(json.loads, blob(revision, prefix + 'labels.jsonl').splitlines()))
    results, repeats = observations(trace, report)
    method, seed = {'E': ('F2+GA3', 10030), 'F': ('F2', 10031), 'G': ('Fp', 10032),
                    'L': ('Fp', 10034), 'L2': ('Fp', 10036)}[panel]
    refill = 'F2+M' if panel == 'F' else 'F2+GA3'
    require(not report['exposed'] and report['panel'] == panel and list(next(iter(costs.values()))) == report['methods'], panel)
    for case, label in zip(rows, labels, strict=True):
        item = results[case]
        require(label['case'] == case and label['pair'] == 'ST' and label['cell'] == category(rows[case]) and
                label['predicted_pct'] == costs[case] and label['resolved'] == item['resolved'] and
                close([label['observed'], label['between_pp'], label['floor_pp']],
                      [item['observed'], item['between_pp'], item['combined']]), case)
        for field, source in [('first', item), ('repeat', repeats.get(case))]:
            require((source is None and label[field] is None) or (source is not None and
                    all(close(label[field][key], source[key]) for key in ('observed', 'floor', 'sd_pp'))), case)
    primary = [key for key, row in rows.items() if not row.get('stratum', '').startswith('forced')]
    full = 'primary' if panel == 'G' else 'all'
    summaries = {full: primary, 'new_macro': [key for key in primary if rows[key]['novel_macro']]}
    cells = {category(row): [] for row in rows.values()}
    if panel == 'F':
        cells = {level + direction: [] for level in ('batch', 'large') for direction in ('/g1', '/g>1')}
        summaries.update({'GA2/g1': [], 'GA2/g>1': [], 'R17_supported': [], 'native_fallback': []})
        from review10_frontier import supported
        valid = supported()
        for key in rows:
            summaries['R17_supported' if key in valid else 'native_fallback'].append(key)
            summaries['GA2/g1' if rows[key]['natural'] == 1 else 'GA2/g>1'].append(key)
    library = panel in ('L', 'L2')
    if library:
        from review10_frontier import supported
        valid = supported(panel)
        cells['GA2/g>1'] = []
        for family in ('GridBased', 'Equality'):
            summaries[family] = [key for key in rows if rows[key]['logic_file'].split('/')[1] == family]
        summaries['R17_supported'] = [key for key in rows if key in valid and rows[key]['ga'] == 2]
        summaries['native_fallback'] = [key for key in rows if key not in valid]
        marginals(rows, results, costs, report, seed)
    for key, row in rows.items():
        cells[category(row)].append(key)
    require(cells.keys() == report['cells'].keys() and summaries.keys() == report['summaries'].keys(), 'group coverage')
    for name, keys in {**summaries, **cells}.items():
        group = report['cells' if name in cells else 'summaries'][name]
        errors = check_group(keys, results, costs, report['methods'], group, name in cells)
        if name == full:
            comparisons(errors, report, method, seed)
        elif name in cells:
            interval(errors, method, 'F0', seed, group['primary_contrast'])
        else:
            continue
        record = report if name == full else group
        secondary = record['key_secondary']
        if panel not in ('G', 'L', 'L2'):
            interval(errors, refill, 'F2', seed, secondary)
        indices = [index for index, case in enumerate(keys) if costs[case][refill] != costs[case]['F2']]
        if library:
            interval(errors, refill, 'F2', seed, secondary, bool(indices))
            interval(errors, 'Fp+M', 'Fp', seed, record['composition_secondary'], bool(indices))
            secondary = record['restricted']
        selected = {model: values[indices] for model, values in errors.items()}
        restriction = interval(selected, refill, 'F2', seed, secondary.get('refill') if library or panel == 'G' else None)
        if library or panel == 'G':
            require(secondary['changed'] == len(indices) and secondary['population'] == len(keys), name)
            if indices:
                interval(selected, 'Fp+M', 'Fp', seed, secondary['composition'])
        stats = group['methods'][method]
        gains = stats['gains']
        print(name, len(keys), 'signs', stats['hits'], '/', stats['resolved'], 'wins/calls', gains['wins'], '/',
              gains['calls'], 'movers', len(indices), restriction)
    print(panel, 'qualified', sum(len(model['s94']['qualified']) for group in report['cells'].values()
                                  for model in group['methods'].values()))


if __name__ == '__main__':
    for panel in sys.argv[1:] or 'EFG':
        run(panel)
