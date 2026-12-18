#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools python3 -B -m ga3_10.score E|F|G|L|L2 LABEL_COMMIT [--write]. No pricing or GPU access."""

import argparse
from statistics import median

import numpy as np

from ga3_10 import additions, confirm, forecast, released, support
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


def populations(rows):
    primary, movers = [], {key: [] for key in released.G_SUPPORT}
    for row in rows:
        natural, parts = row['natural'], row['parts']
        forced = natural == 1 and parts in (4, 8)
        require(row['cell'] == ('GA3/forced' + str(parts) if forced else 'GA3/g' + str(natural))
                and (forced or parts == (2 if natural == 1 else 1)), 'G intervention drift')
        if not forced:
            primary.append(row)
        if row['extra']:
            require(natural == 1, 'M should not move a removal')
            movers['forced' + str(parts) if forced else 'primary'].append(row)
    require(len(primary) == 500 and {key: len(items) for key, items in movers.items()} == released.G_SUPPORT,
            'wrong primary or restricted population')
    return primary, movers


def confirm_score(rows, peer):
    primary, movers = populations(rows)
    methods, seed = confirm.METHODS, confirm.SEED
    test = 'Fp minus F0'
    secondaries = [('F2+GA3', 'F2'), ('Fp+M', 'Fp')]
    comparisons = [(name, 'F0') for name in methods if name != 'F0'] + [('F2', 'Fp'), ('F2', 'F1'), *secondaries]
    overall = summary(primary, methods, seed, comparisons)
    agree(overall, peer['summaries']['primary'])
    require(peer['inference']['n'] == len(primary) and peer['inference']['contrast'] == test
            and peer['inference']['seed'] == seed and peer['inference']['draws'] == 10000, 'different G primary')
    same_interval(overall['paired'][test], peer['inference'])
    for key, value in overall['paired'].items():
        same_interval(value, peer['contrasts'][key])
    restricted = {key: summary(items, methods, seed, secondaries) for key, items in movers.items()}
    cells = {}
    for cell, count in confirm.CELLS.items():
        selected = [row for row in rows if row['cell'] == cell]
        other = peer['cells'][cell]
        require(len(selected) == other['n'] == count, 'wrong G cell')
        stats = summary(selected, methods, seed, comparisons, exact=True)
        agree(stats, other)
        same_interval(stats['paired'][test], other['primary_contrast'])
        key = 'primary' if cell == 'GA3/g1' else cell.split('/')[1]
        audit = other['key_secondary']
        require(audit['changed'] == stats['affected'], 'different refill support')
        if stats['affected']:
            for name, pair in zip(('refill', 'composition'), secondaries, strict=True):
                item = restricted[key]['paired'][' minus '.join(pair)]
                same_interval(item, audit[name])
                if key == 'primary':
                    same_interval(item, peer['key_secondary'][name])
        else:
            require(all(audit[name]['difference'] is None for name in ('refill', 'composition')), 'spurious test')
            stats['status'] = 'M not exercised (0 by construction)'
        cells[cell] = stats
    return dict(primary=test, population='E-like 500 only; forced additions separate; 77 repeats for one drift floor',
                key_secondary=[' minus '.join(pair) for pair in secondaries], seed=seed, draws=10000,
                overall=overall, cells=cells, restricted=restricted)


def library_score(group, rows, peer):
    module, _, cell_sizes, support_counts = released.LIBRARIES[group]
    methods, seed = confirm.METHODS, module.SEED
    test = 'Fp minus F0'
    secondary = [('F2+GA3', 'F2'), ('Fp+M', 'Fp')]
    contrasts = [(name, 'F0') for name in methods if name != 'F0'] + [('F2', 'Fp'), ('F2', 'F1'), *secondary]
    names = [' minus '.join(pair) for pair in secondary]
    require(peer['inference']['n'] == len(rows) == sum(cell_sizes.values()) and peer['inference']['contrast'] == test
            and peer['inference']['seed'] == seed and peer['inference']['draws'] == 10000, 'different L primary')
    overall = summary(rows, methods, seed, contrasts)
    agree(overall, peer['summaries']['all'])
    same_interval(overall['paired'][test], peer['inference'])
    for key, value in overall['paired'].items():
        same_interval(value, peer['contrasts'][key])

    def refills(items, stats, audit):
        moved = [item for item in items if item['extra']]
        support = audit['restricted']
        require(len(moved) == support['changed'] and all(item['natural'] == 1 for item in moved), 'wrong L movers')
        for name, label in zip(names, ['key_secondary', 'composition_secondary'], strict=True):
            if items:
                same_interval(stats['paired'][name], audit[label])
            else:
                require(audit[label]['difference'] is None, 'empty L cell was scored')
        restricted = summary(moved, methods, seed, secondary)
        if moved:
            for name, label in zip(names, ['refill', 'composition'], strict=True):
                same_interval(restricted['paired'][name], support[label])
            restricted['status'] = 'restricted, defined from predictions before labels'
        elif items:
            restricted['status'] = 'M not exercised (0 by construction)'
        return restricted

    movers = {'all': refills(rows, overall, peer)}
    cells = {}
    for cell, count in cell_sizes.items():
        selected = [row for row in rows if row['cell'] == cell]
        audit = peer['cells'][cell]
        require(len(selected) == audit['n'] == count, 'wrong L cell')
        stats = summary(selected, methods, seed, contrasts, exact=True)
        if selected:
            agree(stats, audit)
            same_interval(stats['paired'][test], audit['primary_contrast'])
        movers[cell] = refills(selected, stats, audit)
        require(movers[cell]['n'] == support_counts.get(cell, 0), 'wrong L support')
        cells[cell] = stats
    strata = {}
    for field in ('dtype', 'input_output', 'layout', 'size_class', 'macro_class'):
        levels = {row[field] for row in rows}
        if field == 'size_class':
            levels = {size + '/' + depth for size in ('small', 'medium', 'large')
                      for depth in ('shortK', 'midK', 'longK')}
        require(levels == peer['strata'][field].keys(), 'different library strata')
        strata[field] = {}
        for level in sorted(levels):
            selected = [row for row in rows if row[field] == level]
            audit = peer['strata'][field][level]
            stats = summary(selected, methods, seed, [('Fp', 'F0')])
            require(stats['n'] == audit['n'], 'different marginal denominator')
            if selected:
                agree(stats, audit)
                same_interval(stats['paired'][test], audit['primary_contrast'])
            strata[field][level] = stats
        require(sum(item['n'] for item in strata[field].values()) == len(rows), 'incomplete L stratum')
    return dict(primary=test, population=f'All priced {group} incumbents; S9.4 only in GA x direction cells',
                key_secondary=names, seed=seed, draws=10000, overall=overall, cells=cells, restricted=movers,
                strata=strata)


def regularity(rows, audit):
    stats = additions.replicate(rows)
    require(stats['n'] == audit['n'] == 1574 and audit['draws'] == additions.DRAWS and audit['seed'] == additions.SEED
            and stats['lower_above_half'] == audit['confirmed'], 'wrong regularity population or decision')
    for short, label in [('workspace', 'added_workspace_bytes'), ('base', 'base_us')]:
        reference = audit[label]
        ours = [stats['rho_added_' + short], *stats['interval95'][short]]
        theirs = [reference['rho'], *reference['interval95']]
        require(reference['defined_draws'] == additions.DRAWS and np.allclose(ours, theirs, rtol=0, atol=2e-15),
                'different rank statistic or bootstrap: ' + short)
    return stats


def analyze(group, rows, peer):
    if group in released.LIBRARIES:
        result = library_score(group, rows, peer)
        if group == 'L2':
            result['descriptive'] = regularity(rows, peer['regularity'])
        return result
    if group == 'G':
        return confirm_score(rows, peer)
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
    pressure = [row['drift_log'] for row in rows if row['drift_log'] is not None]
    small = [row for row in rows if abs(row['observed']) < 3]
    noise = dict(repeats=len(pressure), median_drift_pp=100 * float(np.expm1(median(pressure))),
                 median_sd_pp=median(row['sd_pp'] for row in rows), median_floor_pp=median(row['floor_pp'] for row in rows),
                 below_three=len(small), below_three_resolved=sum(row['resolved'] for row in small))
    decisions = {cell: {name: measure['qualified'] for name, measure in stats.get('methods', {}).items()
                        if measure['qualified']} for cell, stats in results['cells'].items()}
    full = results['overall']['paired']
    measured = dict(file=observed.relative_to(ROOT).as_posix(), sha256=digest, key='observed',
                    metric='100*(T/S-1), median block ratio, positive slower; first passes in plan order')
    if group in released.LIBRARIES:
        module, freeze, _, _ = released.LIBRARIES[group]
        contract = parse(verified(module.EDIT, freeze))
        source['contract'] = contract['evidence']
        sparse = [name for name, stats in results['strata']['size_class'].items() if stats['n'] < 2]
        limits = ' or '.join(['GA2 removals', *sparse])
        return dict(contract, schema='ga3-10/library-measured/1', panel=group, status='held-out; scored',
                    measured_delta=measured, evidence=source, tests=results, noise=noise, qualified=decisions,
                    verdict=dict(primary=full[results['primary']]['upper_below_zero'],
                                 key_secondary={name: full[name]['upper_below_zero'] for name in results['key_secondary']},
                                 enable=any(decisions.values())),
                    interpretation=f'Class sample, not traffic weighted. No inference on {limits}. '
                                   'No selection or substitution. Marginal intervals are not deployment tests.')
    if group == 'G':
        contract = parse(verified(confirm.EDIT, released.G_FREEZE))
        source['contract'] = contract['evidence']
        increment = {key: {name: item['upper_below_zero'] for name, item in stats['paired'].items()}
                     for key, stats in results['restricted'].items()}
        return dict(contract, schema='ga3-10/confirmation-measured/1', panel=group, status='held-out; scored',
                    measured_delta=measured, evidence=source, tests=results, noise=noise, qualified=decisions,
                    verdict=dict(primary=full[results['primary']]['upper_below_zero'], key_secondary=increment,
                                 enable=any(decisions.values())),
                    interpretation='Fp vs F0 is a magnitude test. M comparisons only on price movers per intervention. '
                                   'No pooling of forced cells; no selection or dispatch change.')
    contract = parse(verified(forecast.RECORD, support.FREEZE))
    formulas = contract['panels'][group]
    return dict(schema='ga3-10/held-measured/1', panel=group, regime=contract['regime'],
                nodes=contract['nodes'], edges=contract['edges'], ops=contract['ops'], structural_changes=[],
                predicted_delta=formulas, measured_delta=measured,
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
    if group in released.LIBRARIES:
        for name in (results['primary'], *results['key_secondary']):
            print(name, results['overall']['paired'][name])
        if group == 'L2':
            print('descriptive', results['descriptive'])
        return
    if group == 'G':
        print(results['primary'], results['overall']['paired'][results['primary']])
        for population, item in results['restricted'].items():
            print(population, item['n'], item['paired'])
        return
    for key in ('primary', 'key_secondary'):
        print(results[key], results['overall']['paired'][results[key]])
    print('S12', results['restricted']['paired'])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('group', choices=[*support.CELLS, 'G', *released.LIBRARIES])
    parser.add_argument('revision')
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    score(args.group, args.revision, args.write)
