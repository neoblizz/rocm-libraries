#!/usr/bin/env python3
"""Usage: python3 -B tools/review10_pressure.py [builder_revision] (exposed C/D only)."""

from collections import defaultdict
import json
from math import expm1, isclose, log1p
from statistics import median
import sys

import numpy as np

from review9_clock import blob, require, sha


def bootstrap(errors, seed):
    size = len(next(iter(errors.values())))
    rng = np.random.default_rng(seed)
    draws = {name: [] for name in errors}
    for _ in range(40):
        indices = rng.integers(0, size, size=(250, size))
        for name, vector in errors.items():
            draws[name].extend(np.median(vector[indices], axis=1))
    return {name: np.asarray(values) for name, values in draws.items()}


def check_group(label, sample, result):
    observed = np.array([row['observed'] for row in sample])
    resolved = np.array([row['resolved'] for row in sample])
    require(result['n'] == len(sample) and result['resolved'] == sum(resolved), label)
    errors = {}
    for method in ('F0', 'Fp', 'F1', 'F2'):
        estimate = np.array([row['delta_pct'][method] for row in sample])
        errors[method] = abs(np.log((100 + estimate) / (100 + observed)))
        calls = int(sum(estimate < 0))
        hits = int(sum((estimate < 0) & (observed < 0) & resolved))
        signs = int(sum((np.sign(estimate) == np.sign(observed)) & resolved))
        report = result['methods'][method]
        require((calls, hits, hits/calls if calls else None, signs, False) == tuple(report[key] for key in
                ('gain_calls', 'gain_hits', 'precision', 'sign_hits', 'enable')) and
                isclose(median(errors[method]), report['median_abs_log'], abs_tol=1e-12), (label, method))
    draws = bootstrap(errors, 10021)
    require(set(result['paired']) == {'Fp-F0', 'F2-F1', 'F1-F0', 'F2-Fp', 'F2-F0'}, label)
    for pair, stats in result['paired'].items():
        left, right = pair.split('-')
        interval = np.percentile(draws[left] - draws[right], [2.5, 97.5])
        require(np.allclose(interval, stats['ci95'], atol=1e-12, rtol=0) and
                isclose(median(errors[left]) - median(errors[right]), stats['point'], abs_tol=1e-12), pair)
    print(label, len(sample), 'resolved', sum(resolved), 'Fp-F0', result['paired']['Fp-F0'])


def resolve(first, second, drift):
    def clear(item):
        value = item['observed']
        return abs(value) > max(item['floor'], (100 + value) * drift)

    if not clear(first):
        return False
    if abs(first['observed']) >= 3:
        return True
    return second is not None and clear(second) and first['observed'] * second['observed'] > 0


def main(commit='eb724354855'):
    report = json.loads(blob(commit, 'graph/edits/codex-ga3-10-pressure.json'))
    raw = blob(commit, 'graph/ga3-10/pressure.jsonl')
    require(sha(raw) == report['evidence']['pairs'] and report['seed'] == 10021, 'binding')
    results = list(map(json.loads, raw.splitlines()))
    require(len(results) == len({item['body'] for item in results}) == 442, 'population')
    for group in ('C', 'D'):
        lane = group.lower()
        files = {}
        for name, expected in report['evidence']['sources'][group].items():
            files[name] = blob('117f0c31d76', 'graph/busyrate9/' + name)
            require(sha(files[name]) == expected, name)
        plan = json.loads(blob('117f0c31d76', f'graph/perfwave9/{lane}-plan.json'))
        inputs = [row for row in plan['rows'] if row['ga'] == 2]
        bills = {row['case']: row['arms'] for row in map(json.loads, files[f'{lane}-components.jsonl'].splitlines())}
        frames = [{(row['case'], row['pair']): row for row in map(json.loads, files[f'{lane}-{tag}.jsonl'].splitlines())}
                  for tag in ('pairs', 'replicas')]
        first, second = frames
        drift = defaultdict(list)
        for key, repeat in second.items():
            if key[1] in ('AG', 'ST'):
                require(first[key]['gpu'] == repeat['gpu'], key)
                drift[key[0]].append(abs(log1p(repeat['observed']/100) - log1p(first[key]['observed']/100)))
        require(len(drift) == (52 if group == 'C' else 20), group)
        strict = {item['case']: item for item in first.values() if 'gsu_strict.edit' in item['labels']}
        sample = [row for row in results if row['group'] == group]
        for source, row in zip(inputs, sample, strict=True):
            case = source['id']
            item = strict[case]
            require(case == row['case'] and row['pair'] == item['pair'] and row['observed'] == item['observed']
                    and all(source[key] == row[key] == item[key] for key in ('uid', 'body', 'natural', 'parts')), case)
            delta = expm1(median(median(values) for other, values in drift.items() if other != case))
            require(isclose(row['between_pp'], delta * (100 + item['observed'])) and
                    row['resolved'] == resolve(item, second.get((case, item['pair'])), delta), case)
            for arm in 'ST':
                bill = bills[case][arm]
                for key, native, replaced in [('f1', 'F0', 'F1'), ('f2', 'Fp', 'F2')]:
                    term = bill[key]
                    value = term['original'] + term.get('new', 0) - term.get('old', 0) + term.get('store_floor', 0)
                    require(row['cycles'][arm][native] == term['original'] and
                            isclose(value, row['cycles'][arm][replaced], rel_tol=1e-12), case)
            for method in ('F0', 'Fp', 'F1', 'F2'):
                change = 100 * (row['cycles']['T'][method] / row['cycles']['S'][method] - 1)
                require(isclose(change, row['delta_pct'][method], abs_tol=1e-10) and
                        (method == 'Fp' or isclose(change, item['prices'][method], abs_tol=1e-10)), case)
        check_group(group, sample, report['results'][group])
        for tag, add in [('_add', True), ('_remove', False)]:
            check_group(group + tag, [row for row in sample if (row['natural'] == 1) == add],
                        report['results'][group + tag])


if __name__ == '__main__':
    main(*sys.argv[1:])
