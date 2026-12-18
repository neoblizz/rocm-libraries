#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools python3 -B -m ga3_10.score E|F LABEL_COMMIT [--write]. No pricing or GPU access."""

import argparse
from statistics import median

import numpy as np

from ga3_10 import forecast, released, support
from ga3_10.frame import OUT
from graph_origami.evidence import ROOT, encode, parse, publish, require, sha, verified
from perfwave9.panel import compact
from perfwave9.score import log_ratio


def gains(rows):
    wins = sum(row['resolved'] and row['observed'] < 0 for row in rows)
    losses = sum(row['resolved'] and row['observed'] > 0 for row in rows)
    return dict(calls=len(rows), wins=wins, losses=losses, unresolved=len(rows) - wins - losses,
                precision=wins / len(rows) if rows else None)


def performance(rows, name, *, exact=False):
    signed = [log_ratio(row['delta_pct'][name]) - log_ratio(row['observed']) for row in rows]
    resolved = [row for row in rows if row['resolved']]
    calls = [row for row in rows if row['delta_pct'][name] < 0]
    strong = [row for row in calls if -row['delta_pct'][name] > 2 * row['between_pp']]
    hits = sum(row['observed'] * row['delta_pct'][name] > 0 for row in resolved)
    gain = gains(calls)
    qualifies = exact and gain['calls'] >= 20 and gain['precision'] >= .8
    return dict(median_abs_log_error=median(map(abs, signed)),
                split_bias=median(value if row['natural'] == 1 else -value for value, row in zip(signed, rows)),
                median_predicted_pct=median(row['delta_pct'][name] for row in rows),
                resolved=len(resolved), hits=hits, sign_accuracy=hits / len(resolved) if resolved else None,
                gains=gain, above_two_floors=gains(strong), qualified=[row['case'] for row in strong] if qualifies else [])


def paired(rows, seed, comparisons):
    if not rows:
        return {}
    names = sorted(set(name for pair in comparisons for name in pair))
    indices = np.random.default_rng(seed).integers(len(rows), size=(10000, len(rows)))
    draws, errors = {}, {}
    for name in names:
        values = [abs(log_ratio(row['delta_pct'][name]) - log_ratio(row['observed'])) for row in rows]
        errors[name] = np.array(values)
        draws[name] = np.median(errors[name][indices], axis=1, overwrite_input=True)
    results = {}
    for candidate, comparator in comparisons:
        left, right = errors[candidate], errors[comparator]
        interval = np.quantile(draws[candidate] - draws[comparator], [.025, .975]).tolist()
        exercised = any(row['delta_pct'][candidate] != row['delta_pct'][comparator] for row in rows)
        results[candidate + ' minus ' + comparator] = dict(
            difference=float(np.median(left) - np.median(right)), interval95=interval,
            improved=int((left < right).sum()), unchanged=int((left == right).sum()), worse=int((left > right).sum()),
            exercised=exercised, upper_below_zero=interval[1] < 0 if exercised else None)
    return results


def summary(rows, methods, seed, contrasts, *, exact=False):
    if not rows:
        return dict(n=0, status='no bodies; no test or gate')
    strict = [row for row in rows if row['stock']]
    return dict(n=len(rows), resolved=sum(row['resolved'] for row in rows),
                always_slower_hits=sum(row['resolved'] and row['observed'] > 0 for row in rows),
                observed_pct=median(row['observed'] for row in rows), affected=sum(row['extra'] > 0 for row in rows),
                strict_stock=dict(n=len(strict), result=performance(strict, 'stock', exact=exact) if strict else None),
                methods={name: performance(rows, name, exact=exact) for name in methods},
                paired=paired(rows, seed, contrasts))


def agree(computed, peer):
    for name, item in computed['methods'].items():
        audit = peer['methods'][name]
        require(all(item[key] == audit[key] for key in ('median_abs_log_error', 'hits', 'resolved', 'gains',
                'above_two_floors')) and item['qualified'] == audit['s94']['qualified'], 'metric disagreement: ' + name)
    if 'stock_only' in peer:
        strict = computed['strict_stock']
        require(strict['n'] == peer['stock_only']['n'] and strict['result']['median_abs_log_error'] ==
                peer['stock_only']['median_abs_log_error'], 'stock support disagreement')


def same_interval(computed, peer):
    require(all(computed[key] == peer[key] for key in ('difference', 'interval95')), 'paired interval disagreement')


def analyze(group, rows, peer):
    methods, seed = forecast.methods(group), forecast.SEEDS[group]
    primary = (forecast.primary(group)['method'], 'F0')
    secondary = (forecast.NEW[group], 'F2')
    comparisons = [(name, 'F0') for name in methods if name != 'F0'] + [('F2', 'Fp'), ('F2', 'F1'), secondary]
    test, increment = (' minus '.join(pair) for pair in (primary, secondary))
    overall = summary(rows, methods, seed, comparisons)
    agree(overall, peer['summaries']['all'])
    for key, value in overall['paired'].items():
        same_interval(value, peer['contrasts'][key])
    cells = {}
    for cell in support.CELLS[group]:
        selected = [row for row in rows if row['cell'] == cell]
        stats = summary(selected, methods, seed, comparisons, exact=True)
        other = peer['cells'][cell]
        require(stats['n'] == other['n'], 'missing cell')
        if selected:
            agree(stats, other)
            same_interval(stats['paired'][test], other['primary_contrast'])
            same_interval(stats['paired'][increment], other['key_secondary'])
        cells[cell] = stats
    active = [row for row in rows if row['extra']]
    require(len(active) == {'E': 103, 'F': 84}[group] and all(row['natural'] == 1 for row in active),
            'S12 support drift')
    restricted = summary(active, methods, seed, [secondary])
    restricted['status'] = 'S12 restricted, defined from predictions before labels; not a primary'
    diagnostics = {}
    if group == 'F':
        for name, subset in [('add', [row for row in rows if row['natural'] == 1]),
                             ('remove', [row for row in rows if row['natural'] > 1]),
                             ('R17', [row for row in rows if not row['fallback']]),
                             ('native_post', [row for row in rows if row['fallback']])]:
            diagnostics[name] = summary(subset, methods, seed, comparisons)
    return dict(primary=test, key_secondary=increment, draws=10000, seed=seed, overall=overall,
                cells=cells, restricted=restricted, diagnostic=diagnostics)


def record(group, rows, source, results, observed, digest):
    contract = parse(verified(forecast.RECORD, support.FREEZE))
    formulas = contract['panels'][group]
    pressure = [row['drift_log'] for row in rows if row['drift_log'] is not None]
    small = [row for row in rows if abs(row['observed']) < 3]
    noise = dict(repeats=len(pressure), median_drift_pp=100 * float(np.expm1(median(pressure))),
                 median_sd_pp=median(row['sd_pp'] for row in rows), median_floor_pp=median(row['floor_pp'] for row in rows),
                 below_three=len(small), below_three_resolved=sum(row['resolved'] for row in small))
    decisions = {cell: {name: measure['qualified'] for name, measure in stats.get('methods', {}).items()
                        if measure['qualified']} for cell, stats in results['cells'].items()}
    full = results['overall']['paired']
    return dict(schema='ga3-10/held-measured/1', panel=group, regime=contract['regime'],
                nodes=contract['nodes'], edges=contract['edges'], ops=contract['ops'], structural_changes=[],
                predicted_delta=formulas, measured_delta=dict(file=observed.relative_to(ROOT).as_posix(), sha256=digest,
                key='observed', metric='100*(T/S-1), median block ratio, positive slower; first passes in plan order'),
                noise=noise, tests=results, sensitivity=contract['sensitivity'],
                evidence=source, gate=contract['gate'], qualified=decisions,
                verdict=dict(primary=full[results['primary']]['upper_below_zero'],
                             key_secondary=full[results['key_secondary']]['upper_below_zero'],
                             enable=any(decisions.values())),
                interpretation='M not exercised on natural splits. split_bias > 0 means split overpriced. '
                               'Conditional F stock slot is not strict stock. No deployment or selection.')


def score(group, revision, write):
    rows, peer, source = released.observations(group, revision)
    results = analyze(group, rows, peer)
    observed = OUT / (group.lower() + '-observed.jsonl')
    raw = b''.join(map(compact, rows))
    result = record(group, rows, source, results, observed, sha(raw))
    publish(observed, raw, write)
    publish(ROOT / f'graph/edits/codex-ga3-10-{group.lower()}.json', encode(result), write)
    print(group, result['verdict'], result['noise'])
    for key in ('primary', 'key_secondary'):
        print(results[key], results['overall']['paired'][results[key]])
    print('S12', results['restricted']['paired'])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('group', choices=support.CELLS)
    parser.add_argument('revision')
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    score(args.group, args.revision, args.write)
