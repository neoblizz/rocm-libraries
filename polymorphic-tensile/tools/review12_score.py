#!/usr/bin/env python3
"""Usage: python3 -B tools/review12_score.py REVEAL_REV SG ST [K2 LK FB] or SWEEP_REV P01 ... or SWEEP_REV S01 ... ."""

import json
from math import expm1, isclose, log1p
from statistics import median
import subprocess
import sys

import numpy as np

from review9_clock import blob, require, sha
from review12_release import audit as check_release, select


def committed(revision, panel):
    sweep = panel == 'SG2' or (panel.startswith('P') and panel[1:].isdigit())
    directory = 'graph/codex-sweep12p/' if sweep else 'graph/eval12/'
    stem = directory + panel.lower() + '-'

    def read(name):
        return json.loads(blob(revision, stem + name + '.json'))

    frame, release, seal, reveal = map(read, ('plan', 'release', 'commitment', 'reveal'))
    if panel == 'LK':
        frame, _ = select(revision, frame)
    raw = blob(revision, stem + 'labels.jsonl')
    require(sha(raw) == seal['labels_sha256'] and seal['file'] == stem + 'labels.jsonl', 'label digest')
    commitment = reveal['commitment']['revision']
    for earlier, later in ((seal['timing_revision'], commitment), (commitment, revision)):
        subprocess.run(['git', 'merge-base', '--is-ancestor', earlier, later], check=True)
    require(blob(commitment, stem + 'commitment.json') == blob(revision, stem + 'commitment.json'), 'changed seal')
    for suffix, field in (('prices', 'forecast_sha256'), ('release', 'receipt_sha256')):
        path = stem + suffix + '.json'
        require(sha(blob(seal['timing_revision'], path)) == seal[field] == sha(blob(revision, path)), 'release drift')
    def addition(suffix):
        path = ':(top)polymorphic-tensile/' + stem + suffix
        commits = subprocess.check_output(['git', 'log', '--format=%H', '--diff-filter=A', revision, '--', path],
                                          text=True).splitlines()
        require(len(commits) == 1, 'missing or reintroduced ' + suffix)
        return commits[0]

    first = addition('reveal.json')
    require(first == addition('labels.jsonl') and raw == blob(first, stem + 'labels.jsonl'), 'label publication')
    subprocess.run(['git', 'merge-base', '--is-ancestor', commitment, first + '^'], check=True)
    if sweep:
        require(reveal['rule'] == 'D17' and set(reveal['all_registered']) == {panel}, 'not mechanical D17')
        check_release(seal['timing_revision'], panel)
    else:
        paths = subprocess.check_output(['git', 'ls-tree', '--full-tree', '--name-only',
                                         first + ':polymorphic-tensile/graph/eval12'], text=True).splitlines()
        require({name[:-10].upper() for name in paths if name.endswith('-plan.json')} == reveal['all_registered'].keys(),
                'missing registration')
    for peer, proof in reveal['all_registered'].items():
        path = directory + peer.lower() + '-release.json'
        subprocess.run(['git', 'merge-base', '--is-ancestor', proof['release']['revision'], first + '^'], check=True)
        require(sha(blob(proof['release']['revision'], path)) == proof['sha256'] == sha(blob(revision, path)),
                'different peer forecast')
    rows = measurements(frame, raw)
    for row in rows:
        case = row['case']
        row['price'] = release['rows'][case]
        row['long'] = release.get('D19_s_f0_cycles', {}).get(case, 0) >= 262144
    print(panel, sha(raw)[:16], len(rows), 'repeats', len(frame['replicate']), 'peers', sorted(reveal['all_registered']))
    return frame['primary']['seed'], rows, read('score')


def measurements(frame, raw):
    rows = list(map(json.loads, raw.splitlines()))
    repeats = {row['case']: abs(log1p(row['observed'] / 100) - log1p(row['repeat']['observed'] / 100))
               for row in rows if row['repeat'] is not None}
    require(sorted(repeats) == frame['replicate'], 'repeats')
    for row, planned in zip(rows, frame['rows'], strict=True):
        case = row['case']
        require(case == planned['id'] and all(row[key] == planned[key] for key in
                ('body', 'symbol', 'uid', 'problem', 'logic_file')), 'case order or identity')
        if frame['cohort'] == 'P16':
            require(len(rows) == len(repeats) == 1 and frame['contract']['singleton'] is True and
                    row['observed'] == row['first']['observed'] and row['gpu'] in (0, '0') and
                    all(row[key] is None for key in ('between_pp', 'floor_pp', 'repeat_floor_pp', 'resolved', 'confirmed'))
                    and all(row[key]['floor'] >= 0 for key in ('first', 'repeat')), 'singleton floors or inference')
            row['stratum'] = planned['stratum']
            continue
        relative = expm1(median(value for key, value in repeats.items() if key != case))

        def clear(item):
            return abs(item['observed']) > max(item['floor'], (100 + item['observed']) * relative)

        observed, repeat = row['observed'], row['repeat']
        confirmed = repeat is not None and repeat['observed'] * observed > 0 and clear(repeat)
        require(isclose(relative * 100, row['between_pp'], abs_tol=1e-10) and observed == row['first']['observed']
                and row['resolved'] == (clear(row['first']) and (abs(observed) >= 3 or confirmed)), 'resolution')
        row['stratum'] = planned.get('stratum')
    return rows


def slurm(revision, panel):
    stem = 'graph/codex-sweep12s/' + panel.lower() + '-'

    def read(name):
        return json.loads(blob(revision, stem + name + '.json'))

    seal, trace, frame, prices, score = map(read, ('commitment', 'trace', 'plan', 'prices', 'score'))
    pin = seal['timing_revision']
    check_release(pin, panel)
    raw = blob(revision, stem + 'labels.jsonl')
    require(sha(raw) == seal['labels_sha256'] and trace['revision'] == pin and
            trace['receipt_sha256'] == seal['receipt_sha256'] and trace['binding'] == score['binding'] and
            trace['utilization'] == score['utilization'] and score['seed'] == frame['primary']['seed'], 'trace')
    for name in ('plan', 'prices', 'timed-freeze'):
        path = stem + name + '.json'
        require(blob(pin, path) == blob(revision, path), 'Slurm input drift: ' + path)
    rows = measurements(frame, raw)
    for row, planned in zip(rows, frame['rows'], strict=True):
        price = prices['rows'][row['case']]
        row['price'] = dict(price['delta_pct'], P1=price['predicted_delta'])
        row['long'] = ((planned['wire'], planned['ga'], planned['natural'], planned['parts']) == ('x1', 3, 1, 2)
                       and price['cycles']['S']['F0'] >= 262144)
    primary, secondary = (dict(score['magnitude'][key + ' minus zero'], n=len(rows)) for key in ('P1', 'F0'))
    primary['passed'] = score['passed']
    require(score['D19']['not_computed'] == 0 and score['D19']['seed'] == score['seed'], 'D19 arms or seed')
    return score['seed'], rows, dict(primary=primary, secondary=secondary, overall=score['all'], D19={'batch': score['D19']})


def verify(rows, seed, result, candidate, base=None, *, descriptive=False, sign_against=None):
    generator = np.random.default_rng(seed)
    values = np.array([row['observed'] for row in rows])
    prices = np.array([row['price'][candidate] for row in rows])
    if base is None:
        gains = (values < 0) & np.array([row['resolved'] for row in rows])
        losses = (values > 0) & np.array([row['resolved'] for row in rows])
        calls = prices < 0
        wins = (gains & calls).sum()
        require(result['calls']['wins'] == wins and result['calls']['calls'] == calls.sum()
                and result['calls']['resolved_gains'] == gains.sum(), 'gain counts')
        passed = wins > .51 * calls.sum() and wins > .16 * gains.sum()
        contributions = np.where(calls, gains.astype(int) - losses.astype(int), 0)
        if sign_against:
            comparator = np.array([row['price'][sign_against] for row in rows])
            contributions -= np.where(comparator < 0, gains.astype(int) - losses.astype(int), 0)
            require(result['net_hits'] == contributions.sum(), 'paired sign net')
            passed = True

        def statistic(indices):
            return contributions[indices].mean(axis=-1)
    else:
        passed = True
        comparator = np.array([row['price'][base] for row in rows])
        observed = np.log1p(values / 100)
        trial, control = (np.abs(np.log1p(price / 100) - observed) for price in (prices, comparator))

        def statistic(indices):
            return np.median(trial[indices], axis=-1) - np.median(control[indices], axis=-1)
    point = statistic(np.arange(len(rows)))
    draws = np.concatenate([statistic(generator.integers(len(rows), size=(100, len(rows)))) for _ in range(100)])
    interval = np.quantile(draws, [.025, .975])
    passed = passed and (interval[0] > 0 if base is None else interval[1] < 0)
    require(len(rows) == result['n'] and isclose(point, result['difference'], abs_tol=1e-12)
            and np.allclose(interval, result['interval95'], atol=1e-12, rtol=0)
            and (descriptive or passed == result['passed']), 'score')
    print(candidate, base or sign_against or 'always-slower', len(rows), point, interval,
          'descriptive' if descriptive else f'passed {bool(passed)}')


def audit(revision, *panels):
    for panel in panels:
        alternate = panel.startswith('S') and panel[1:].isdigit()
        seed, rows, score = slurm(revision, panel) if alternate else committed(revision, panel)
        if panel == 'SG':
            verify([row for row in rows if row['natural'] > 1], seed, score['primary'], 'P1')
            verify([row for row in rows if row['natural'] == 1], seed, score['secondary'], 'clip', 'P1')
        elif panel == 'SG2':
            verify(rows, seed, score['primary'], 'P1+S')
            verify(rows, seed, score['paired'], 'P1+S', sign_against='P1')
            verify(rows, seed, score['secondary'], 'P1+S', 'P1')
        elif panel == 'ST':
            verify([row for row in rows if row['stratum'] == 'packed'], seed, score['primary'], 'F2+GA3', 'F0')
        elif panel == 'K2':
            verify(rows, seed, score['primary'], 'both', 'helper-only')
            signed = score['secondary']['signed_log_observed_minus_predicted']
            for method in ('F0', 'main-only', 'helper-only', 'both', 'zero'):
                errors = np.array([log1p(row['observed'] / 100) - log1p(row['price'][method] / 100) for row in rows])
                samples = np.random.default_rng(seed).choice(errors, (10000, len(rows)))
                bounds = np.quantile(np.median(samples, axis=1), [.025, .975])
                require(isclose(np.median(errors), signed[method]['median'], abs_tol=1e-12)
                        and np.allclose(bounds, signed[method]['interval95'], atol=1e-12, rtol=0), 'signed residual')
                print(method, 'signed', np.median(errors), bounds, 'absolute', np.median(abs(errors)))
        elif panel == 'LK':
            for stratum, key in (('long', 'primary'), ('short', 'secondary')):
                verify([row for row in rows if row['stratum'] == stratum], seed, score[key], 'F2+GA3', 'Fp8')
        elif panel == 'FB':
            require(len(rows) == 1024, 'FB must include every registered row')
            verify(rows, seed, score['primary'], 'F2+GA3+fabric', 'F2+GA3')
        elif panel == 'P16':
            row, = rows
            require(score['draws'] == 0 and score['overall']['resolved'] is None and
                    score['D19'] == {'status': 'ineligible'}, 'singleton population claim')
            actual = log1p(row['observed'] / 100)
            for method, name in [('P1', 'primary'), ('F0', 'secondary')]:
                result = score[name]
                gap = abs(log1p(row['price'][method] / 100) - actual) - abs(actual)
                detail = score['overall']['methods'][method]
                require(result['n'] == 1 and isclose(gap, result['difference'], abs_tol=1e-12) and
                        result['interval95'] is result['passed'] is detail['signs'] is detail['spearman'] is None,
                        'invalid singleton result')
                print(method, 'descriptive only', gap, 'observed', row['observed'], 'repeat', row['repeat']['observed'])
        elif alternate or (panel.startswith('P') and panel[1:].isdigit()):
            verify(rows, seed, score['primary'], 'P1', 'zero')
            verify(rows, seed, score['secondary'], 'F0', 'zero', descriptive=alternate)
            signs = score['overall']['methods']['P1']['signs']
            resolved = [row for row in rows if row['resolved']]
            calls = [row for row in rows if row['price']['P1'] < 0]
            wins = sum(row['resolved'] and row['observed'] < 0 for row in calls)
            hits = sum(row['observed'] * row['price']['P1'] > 0 for row in resolved)
            slower = sum(row['observed'] > 0 for row in resolved)
            require((signs['wins'], signs['calls'], signs['strict_hits'], signs['always_slower_hits']) ==
                    (wins, len(calls), hits, slower), 'P1 direction counts')
            print('P1 gain precision', wins, '/', len(calls), 'strict hits', hits, 'vs', slower)
            if alternate or int(panel[1:]) >= 3:
                long_rows = [row for row in rows if row['long']]
                batch = score['D19']['batch']
                require(batch['n'] == len(long_rows) and batch['status'] ==
                        ('descriptive' if len(long_rows) >= 10 else 'insufficient'), 'D19 denominator')
                if len(long_rows) >= 10:
                    verify(long_rows, seed, dict(batch['F2+GA3 minus Fp8'], n=len(long_rows)),
                           'F2+GA3', 'Fp8', descriptive=True)
        else:
            raise ValueError('unrecognized panel')


if __name__ == '__main__':
    audit(*sys.argv[1:])
