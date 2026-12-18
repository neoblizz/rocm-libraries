#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools python3 -B -m eval10.score C [--write]  # exposed CPU replay"""

import argparse
import math
from statistics import median

import numpy as np

from eval10 import panel
from graph_origami.evidence import encode, parse, require, sha, verified
from graph_origami.score import spearman
from perfwave9 import cohort_c, nested, protocol
from perfwave9.noise import uid_drifts
from perfwave9.panel import save
from perfwave9.score import fraction, log_ratio, measure, med
from splitx.score import finite


METHODS = {'C': nested.METHODS, 'E': ('stock', 'ext', 'F0', 'Fp', 'F1', 'F2', 'F2+GA3', 'zero'),
           'F': ('stock', 'ext', 'F0', 'Fp', 'F1', 'F2', 'F2+M', 'zero'),
           'G': ('stock', 'ext', 'F0', 'Fp', 'F1', 'F2', 'F2+GA3', 'Fp+M', 'zero')}
METHODS['L'] = METHODS['L2'] = METHODS['G']
PRIMARY = {'C': ('F2', 9315), 'E': ('F2+GA3', 10030), 'F': ('F2', 10031), 'G': ('Fp', 10032),
           'L': ('Fp', 10034), 'L2': ('Fp', 10036)}
REFILL = {'E': 'F2+GA3', 'F': 'F2+M', 'G': 'F2+GA3', 'L': 'F2+GA3', 'L2': 'F2+GA3'}
F_CELLS = ('batch/g1', 'batch/g>1', 'large/g1', 'large/g>1')
G_CELLS = {'GA3/g1': 128, 'GA3/g2': 128, 'GA3/g4': 128, 'GA3/g8': 116, 'GA3/forced4': 128, 'GA3/forced8': 128}
L_CELLS = {'GA2/g1': 57, 'GA2/g>1': 0, 'GA3/g1': 650, 'GA3/g>1': 293}
L2_CELLS = {'GA2/g1': 13, 'GA2/g>1': 0, 'GA3/g1': 1561, 'GA3/g>1': 426}
LIBRARY_CELLS = {'L': L_CELLS, 'L2': L2_CELLS}


def direction(row):
    return f"GA{row['ga']}/" + ('g1' if row['natural'] == 1 else 'g>1')


def resolve(case, first, repeat, drifts):
    others = [gap for key, gap in drifts.items() if key != case]
    require(others, 'no independent between-run floor')
    relative = math.expm1(median(others))

    def threshold(run):
        return max(run['floor'], (100 + run['observed']) * relative)

    cost = first['observed']
    floor = threshold(first)
    second = threshold(repeat) if repeat else None
    confirmed = bool(repeat and cost * repeat['observed'] > 0 and abs(repeat['observed']) > second)
    small = abs(cost) < 3
    return dict(between_pp=100 * relative, floor_pp=floor, repeat_floor_pp=second, small=small,
                confirmed=confirmed, resolved=abs(cost) > floor and (not small or confirmed))


def observations(frame, trace, prices, aliases=None):
    group, rows = frame['cohort'], frame['rows']
    methods = METHODS[group]
    cases = {row['id'] for row in rows}
    require(prices.keys() == cases, 'not one observation per registered body')
    if group == 'C':
        require(aliases and aliases.keys() == cases and set(aliases.values()) <= {'ST', 'AG'}, 'C aliases')
        selected = cohort_c.replicas(frame)
    else:
        require(aliases is None, 'no aliases on held-out panels')
        aliases = dict.fromkeys(cases, 'ST')
        selected = panel.replicas(rows, group)
    labels = measurements(frame, trace, selected, aliases)
    for label in labels:
        values = prices[label['case']]
        require(len(values) == len(methods) and all(finite(value) and value > -100 for value in values)
                and values[-1] == 0, 'invalid price vector')
        label['predicted_pct'] = dict(zip(methods, values))
    return labels


def measurements(frame, trace, selected, aliases):
    """Read first-pass and replica observations independently of any forecast."""
    group, rows = frame['cohort'], frame['rows']
    capture, repeats = trace['rows'], trace['replicates']
    cases = {row['id'] for row in rows}
    require(len(cases) == len({row['body'] for row in rows}) == len({row['uid'] for row in rows}) == len(rows)
            and aliases.keys() == cases == capture.keys(), 'not one observation per registered body')
    require(sorted(repeats) == selected, 'wrong hash replicas')

    def read(records, case):
        run = records[case]
        require(not run['failed'] and run['gpu'] == capture[case]['gpu'] and
                (group == 'C' or set(run['pairs']) == {'ST'}), 'gate, GPU or pair mismatch')
        return measure(run['pairs'][aliases[case]])

    primary = {case: read(capture, case) for case in cases}
    replicas = {case: read(repeats, case) for case in selected}
    drifts = uid_drifts(dict(case=case, dp_pct=primary[case]['observed'], repeat_pct=run['observed'])
                        for case, run in replicas.items())
    labels = []
    for row in rows:
        case = row['id']
        first, second = primary[case], replicas.get(case)
        if group in ('P16', 'P19', 'P20') and frame['contract'].get('singleton'):
            require(len(cases) == len(replicas) == 1 and second is not None, 'missing singleton repeat')
            resolution = dict(between_pp=None, floor_pp=None, repeat_floor_pp=None, small=abs(first['observed']) < 3,
                              confirmed=None, resolved=None, abstention='no independent between-run floor')
        else:
            resolution = resolve(case, first, second, drifts)
        labels.append(dict(case=case, uid=row['uid'], body=row['body'], novel_macro=row['novel_macro'],
                           cell=direction(row) if group == 'C' else panel.category(row), direction=direction(row),
                           natural=row['natural'], parts=row['parts'], gpu=capture[case]['gpu'], pair=aliases[case],
                           observed=first['observed'], first=first,
                           repeat=second, drift_log=drifts.get(case), **resolution))
    return labels


def gains(calls):
    wins = sum(row['resolved'] and row['observed'] < 0 for row in calls)
    lost = sum(row['resolved'] and row['observed'] > 0 for row in calls)
    return dict(calls=len(calls), wins=wins, losses=lost, unresolved=len(calls) - wins - lost,
                precision=fraction(wins, len(calls)))


def audit_method(rows, method, eligible):
    predicted = [row['predicted_pct'][method] for row in rows]
    observed = [row['observed'] for row in rows]
    errors = [abs(log_ratio(price) - log_ratio(cost)) for price, cost in zip(predicted, observed)]
    resolved = [row for row in rows if row['resolved']]
    hits = sum(row['predicted_pct'][method] * row['observed'] > 0 for row in resolved)
    calls = [row for row in rows if row['predicted_pct'][method] < 0]
    strong = [row for row in calls if -row['predicted_pct'][method] > 2 * row['between_pp']]
    gain = gains(calls)
    sufficient = gain['calls'] >= 20 and gain['precision'] >= .8
    qualified = [row['case'] for row in strong] if eligible and sufficient else []
    return dict(median_predicted_pct=med(predicted), median_abs_log_error=med(errors),
                spearman=spearman(predicted, observed), hits=hits, resolved=len(resolved),
                sign_accuracy=fraction(hits, len(resolved)), gains=gain, above_two_floors=gains(strong),
                s94=dict(held_out_cell=eligible, precision_support=sufficient, passed=bool(qualified),
                         qualified=qualified))


def describe(rows, methods, *, eligible=False, stock_coverage=False):
    resolved = [row for row in rows if row['resolved']]
    losses = sum(row['observed'] > 0 for row in resolved)
    coverage = {}
    if stock_coverage:
        accepted = [row for row in rows if not row['conditional_after_stock_refusal']]
        conditional = [row['case'] for row in rows if row['conditional_after_stock_refusal']]
        coverage['stock_only'] = dict(n=len(accepted), refused=conditional, **audit_method(accepted, 'stock', eligible))
    return dict(n=len(rows), median_observed_pct=med(row['observed'] for row in rows), **coverage,
                median_floor_pp=med(row['floor_pp'] for row in rows), resolved=len(resolved),
                always_slower=dict(hits=losses, sign_accuracy=fraction(losses, len(resolved)), gains=gains([])),
                methods={method: audit_method(rows, method, eligible) for method in methods})


def paired(rows, methods, seed, contrasts=None):
    errors = {method: np.array([abs(log_ratio(row['predicted_pct'][method]) - log_ratio(row['observed']))
                                for row in rows]) for method in methods}
    points = {method: float(np.median(values)) for method, values in errors.items()}
    generator = np.random.default_rng(seed)
    draws = {method: [] for method in methods}
    for _ in range(40):
        indices = generator.integers(len(rows), size=(250, len(rows)))
        for method, values in errors.items():
            draws[method].append(np.median(values[indices], axis=1))
    medians = {method: np.concatenate(values) for method, values in draws.items()}
    if contrasts is None:
        contrasts = [(method, 'F0') for method in methods if method != 'F0'] + [('F2', 'F1')]
        if 'Fp' in methods:
            contrasts.extend([('F2', 'Fp'), ('F2+GA3' if 'F2+GA3' in methods else 'F2+M', 'F2')])
        if 'Fp+M' in methods:
            contrasts.append(('Fp+M', 'Fp'))
    results = {}
    for candidate, base in contrasts:
        interval = np.quantile(medians[candidate] - medians[base], [.025, .975]).tolist()
        results[f'{candidate} minus {base}'] = dict(difference=points[candidate] - points[base], interval95=interval)
    return results


def contrast_test(rows, candidate, comparator, seed, comparisons=None):
    contrast = candidate + ' minus ' + comparator
    test = dict(n=len(rows), contrast=contrast, seed=seed, draws=10000 if rows else 0)
    if not rows:
        return dict(**test, difference=None, interval95=None, upper_below_zero=None)
    if comparisons is None:
        methods = (candidate, comparator)
        comparisons = paired(rows, methods, seed, [methods])
    result = comparisons[contrast]
    return dict(**test, **result, upper_below_zero=result['interval95'][1] < 0)


def held_test(rows, group, comparisons=None, *, secondary=False):
    candidate, seed = PRIMARY[group]
    method, comparator = (REFILL[group], 'F2') if secondary else (candidate, 'F0')
    return contrast_test(rows, method, comparator, seed, comparisons)


def restricted(group, rows):
    changed = []
    for row in rows:
        prices = row['predicted_pct']
        moved = prices[REFILL[group]] != prices['F2']
        require(not moved or row['natural'] == 1 and prices[REFILL[group]] > prices['F2'], 'wrong refill direction')
        if 'Fp+M' in METHODS[group]:
            require((prices['Fp+M'] != prices['Fp']) == moved and prices['Fp+M'] >= prices['Fp'],
                    'inconsistent composition support')
        if moved:
            changed.append(row)
    result = dict(population=len(rows), changed=len(changed),
                  status='restricted, defined from predictions before labels' if changed else
                         'M not exercised (0 by construction)' if rows else 'no observations',
                  refill=held_test(changed, group, secondary=True))
    if 'Fp+M' in METHODS[group]:
        result['composition'] = contrast_test(changed, 'Fp+M', 'Fp', PRIMARY[group][1])
    return result


def confirmation_population(labels):
    rows = []
    for row in labels:
        natural, parts = row['natural'], row['parts']
        forced = natural == 1 and parts in (4, 8)
        require(natural in (1, 2, 4, 8) and (forced or parts == (2 if natural == 1 else 1))
                and row['cell'] == ('GA3/forced' + str(parts) if forced else 'GA3/g' + str(natural)),
                'unregistered confirmation cell')
        if not forced:
            rows.append(row)
    return rows


def library_strata(labels, group='L'):
    result = {}
    for field in ('dtype', 'input_output', 'layout', 'size_class', 'macro_class'):
        levels = sorted({row[field] for row in labels})
        if field == 'size_class':
            levels = [size + '/' + depth for size in ('small', 'medium', 'large')
                      for depth in ('shortK', 'midK', 'longK')]
        groups = {}
        for level in levels:
            subset = [row for row in labels if row[field] == level]
            groups[level] = dict(**describe(subset, METHODS[group]), primary_contrast=held_test(subset, group))
        require(sum(item['n'] for item in groups.values()) == len(labels), 'unreported library stratum')
        result[field] = groups
    return result


def library_refills(rows, comparisons=None, group='L'):
    support = restricted(group, rows)
    refill = held_test(rows, group, comparisons, secondary=True)
    composition = contrast_test(rows, 'Fp+M', 'Fp', PRIMARY[group][1], comparisons)
    if not support['changed']:
        for test in (refill, composition):
            test.update(status=support['status'], upper_below_zero=None)
    return dict(key_secondary=refill, composition_secondary=composition, restricted=support)


def correlations(triples):
    from scipy.stats import rankdata

    ranks = rankdata(triples, method='average', axis=-2) - (triples.shape[-2] + 1) / 2
    products = (ranks[..., :1] * ranks[..., 1:]).sum(axis=-2)
    squared = np.square(ranks).sum(axis=-2)
    norm = np.sqrt(squared[..., :1] * squared[..., 1:])
    return np.divide(products, norm, out=np.full_like(products, np.nan), where=norm > 0)


def regularity(labels):
    values = []
    for row in labels:
        if row['natural'] != 1:
            continue
        before, after = row['first']['median_us']
        original, edited = row['workspace_bytes']
        require(row['parts'] == 2 and edited > original == 0 and min(before, after) > 0, 'not an L2 addition')
        values.append((after - before, edited - original, before))
    triples = np.asarray(values, dtype=float)
    require(len(triples) > 1 and np.isfinite(triples).all(), 'missing addition pairs')
    seed = PRIMARY['L2'][1]
    generator = np.random.default_rng(seed)
    points = correlations(triples)
    draws = np.concatenate([correlations(triples[generator.integers(len(values), size=(100, len(values)))])
                            for _ in range(100)])
    result = dict(n=len(values), seed=seed, draws=len(draws), population='all L2 1->2 rows in plan order',
                  metric='Spearman rho with reranked ties; first-pass median_us[T] - median_us[S]',
                  rule='descriptive only; workspace lower 2.5th percentile > 0.5')
    for name, point, sample in zip(('added_workspace_bytes', 'base_us'), points, draws.T):
        defined = np.isfinite(sample)
        result[name] = dict(rho=float(point) if np.isfinite(point) else None, defined_draws=int(defined.sum()),
                            interval95=np.quantile(sample, [.025, .975]).tolist() if defined.all() else None)
    interval = result['added_workspace_bytes']['interval95']
    result['confirmed'] = interval[0] > .5 if interval else None
    return result


def evaluate(group, labels):
    methods = METHODS[group]
    candidate, seed = PRIMARY[group]
    primary = candidate + ' minus F0'
    sample = confirmation_population(labels) if group == 'G' else labels
    comparisons = paired(sample, methods, seed)
    drifts = [row['drift_log'] for row in labels if row['repeat']]
    cells = {'F': F_CELLS, **LIBRARY_CELLS}.get(group, sorted({row['cell'] for row in labels}))
    strata = {}
    for cell in cells:
        subset = [row for row in labels if row['cell'] == cell]
        strata[cell] = describe(subset, methods, eligible=group != 'C', stock_coverage=group == 'F')
        if group != 'C':
            strata[cell]['primary_contrast'] = held_test(subset, group)
            if group in LIBRARY_CELLS:
                strata[cell].update(library_refills(subset, group=group))
            else:
                strata[cell]['key_secondary'] = (restricted(group, subset) if group == 'G'
                                                  else held_test(subset, group, secondary=True))
    require(sum(item['n'] for item in strata.values()) == len(labels), 'unreported cell')
    slices = {'primary' if group == 'G' else 'all': sample, 'new_macro': [row for row in sample if row['novel_macro']]}
    if group == 'F':
        for direction_name in ('GA2/g1', 'GA2/g>1'):
            slices[direction_name] = [row for row in labels if row['direction'] == direction_name]
        slices['R17_supported'] = [row for row in labels if not row['native_fallback']]
        slices['native_fallback'] = [row for row in labels if row['native_fallback']]
    secondary = {}
    if group == 'G':
        require({cell: item['n'] for cell, item in strata.items()} == G_CELLS and len(sample) == 500,
                'different G populations')
        for cell, item in strata.items():
            item['population'] = 'forced secondary' if '/forced' in cell else 'primary component'
            if '/forced' in cell:
                require(item['key_secondary']['changed'] == item['n'], 'unexercised forced refill')
        secondary = dict(key_secondary=restricted(group, sample),
                         population='500 E-like rows only; forced4 and forced8 separate; drift from all 77 repeats')
        require(secondary['key_secondary']['changed'] == 113, 'G primary refill support')
    elif group in LIBRARY_CELLS:
        require({cell: item['n'] for cell, item in strata.items()} == LIBRARY_CELLS[group] and
                all(row['parts'] == (2 if row['natural'] == 1 else 1) and row['cell'] == direction(row)
                    for row in labels), 'different library populations')
        secondary = dict(**library_refills(sample, comparisons, group), strata=library_strata(labels, group),
                         population=f'all priced {group} incumbents; S9.4 only in GA x direction cells; unadjusted secondaries')
        if group == 'L2':
            secondary['regularity'] = regularity(labels)
        for family in ('GridBased', 'Equality'):
            slices[family] = [row for row in labels if row['family'] == family]
        slices['R17_supported'] = [row for row in labels if row['ga'] == 2 and not row['native_fallback']]
        slices['native_fallback'] = [row for row in labels if row['native_fallback']]
    elif group != 'C':
        secondary['key_secondary'] = held_test(labels, group, comparisons, secondary=True)
    return dict(schema='eval10/score/1', panel=group, exposed=group == 'C', methods=methods, **secondary,
                inference=dict(n=len(sample), draws=10000, seed=seed, contrast=primary,
                               metric='difference of median absolute log errors; first pass in plan order',
                               **comparisons[primary], upper_below_zero=comparisons[primary]['interval95'][1] < 0),
                contrasts=comparisons, cells=strata,
                summaries={name: describe(rows, methods, stock_coverage=group == 'F') for name, rows in slices.items()},
                noise=dict(replicated=len(drifts), median_drift_pct=100 * math.expm1(median(drifts)),
                           p90_drift_pct=100 * math.expm1(float(np.quantile(drifts, .9))),
                           mirror_resolved=sum(abs(row['observed']) > row['first']['floor'] for row in labels),
                           drift_resolved=sum(abs(row['observed']) > row['floor_pp'] for row in labels),
                           below_three=sum(row['small'] for row in labels),
                           below_three_resolved=sum(row['small'] and row['resolved'] for row in labels)))


def calibration():
    base = panel.PATH.parent
    raw = verified(base / 'c-C.json', '747badb1544')
    projection = verified(nested.projection('C'), '02e0037825b')
    prices = parse(projection)
    require(sha(projection) == nested.PROJECTIONS['C'] and tuple(prices['ordered_methods']) == METHODS['C'],
            'wrong calibration projection')
    jobs = parse(verified(base / 'c-jobs.json', '747badb1544'))['jobs']
    aliases = {case: job['pairs']['gsu_strict']['edit'] for case, job in jobs.items()}
    labels = observations(protocol.plan('C'), parse(raw), prices['rows'], aliases)
    result = evaluate('C', labels)
    result.update(trace_sha256=sha(raw), forecast_sha256=sha(projection))
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('panel', choices=['C'])
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    report = calibration()
    save(panel.OUT / 'c-calibration.json', encode(report), args.write)
    print(report['inference'], report['noise'])
