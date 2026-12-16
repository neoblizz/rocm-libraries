#!/usr/bin/env python3
"""Usage: codex_review_scorecard.py ba543d92523 36e4b52975f. Replay the locked panels, no refits."""

import argparse
from collections import Counter, defaultdict
from contextlib import redirect_stdout
import io
from math import expm1, log1p
from statistics import median

from codex_review_corefolds import load
from codex_review_corev3 import ARMS, Snapshot, audit, keyed, require, strict_json
from codex_review_cross import compare, rank
from codex_review_envelope import plan
from codex_review_folds import contrast, folds, indexed, shape
from codex_review_graphrows import PREFIX, exact, match
from codex_review_overlap_scores import context_of, statistics
from codex_review_recovery import links, opportunities, replay_card


def core_summary(peer, rows, held, *, gated=False):
    expected = indexed(peer, 'gates-core' if gated else 'scorecard-core', 'family arm')
    groups = defaultdict(list)
    for mid, row in rows.items():
        if row['usable']:
            groups['all'].append(mid)
            groups[row['family']].append(mid)
            if 'null_failed' not in row['tags']:
                groups['null-clean'].append(mid)
    require((len(groups['all']), len(groups['null-clean'])) == (893, 887), 'score cohort')
    prices = held | {'zero': dict.fromkeys(rows, 0.)}
    for arm in (() if gated else ARMS):
        prices[arm + '-printed'] = {
            mid: log1p(float(f'{100 * expm1(held[arm][mid]):.3f}') / 100) for mid in rows}
    for family, members in groups.items():
        for model, estimates in prices.items():
            saved = expected.pop(family + '/' + model)
            grouped = defaultdict(list)
            error, pairs, noise = [], [], []
            for mid in members:
                row, value = rows[mid], estimates[mid]
                actual, price = float(row['meas_pct']), 100 * expm1(value)
                pairs.append((actual, price))
                error.append(abs(row['y'] - value))
                grouped[row['problem']].append(error[-1])
                if row['floor']:
                    noise.append(abs(price - actual) <= float(row['noise_pct']))
            match(saved, rho=rank(pairs), n=len(error), problems=len(grouped), med_abs_log=median(error),
                  problem_log=median(map(median, grouped.values())), floors=len(noise), hits=sum(noise) if noise else None)
            if family in ('all', 'null-clean'):
                print(family, model, saved['rho'], saved['med_abs_log'], saved['problem_log'], saved['hits'])
    require(not expected, 'extra core scores')
    if not gated and all(row['decimals'] == 6 for row in rows.values()):
        for arm in ARMS:
            for family, members in groups.items():
                raw = rank([(float(rows[mid]['meas_pct']), 100 * expm1(held[arm][mid])) for mid in members])
                stored = rank([(float(rows[mid]['meas_pct']), float(rows[mid]['forecast']['loco_' + arm + '_pct']))
                               for mid in members])
                if family == 'all' or raw != stored:
                    print('six decimals', arm, family, raw, stored)


def common_summary(peer, rows, held, gated=None):
    original = Snapshot('8ac4c8e47ea')
    fields = set(original.csv('graph/measurements.csv')[2])
    with redirect_stdout(io.StringIO()), load(original) as model:
        panel, prices, data, observed = compare(original, peer, model)
    interval, _ = plan(peer, 'interval', data)
    prices['interval'] = interval
    expected = indexed(peer, 'scorecard-common', 'family model')
    if gated is not None:
        added = indexed(peer, 'gates-common', 'family model')
        require(len(added) == 5 and expected.keys().isdisjoint(added), 'common gate coverage')
        expected.update(added)
        prices['gated'] = {}
    cases = defaultdict(list)
    retired = []
    for key, source in panel.items():
        mid = source['mid']
        row = rows[mid]
        allowed = {'exclude', 'coverage', 'cell_key', 'problem_key', 'dtypeB'}
        require(all(row[field] == source[field] for field in fields - allowed), (key, mid))
        if not row['usable']:
            require(row['n'] == '4+1' and row['exclude'].startswith('singleton arm'), mid)
            retired.append(mid)
            continue
        prices['core'][key] = 100 * expm1(held['structure'][mid])
        if gated is not None:
            prices['gated'][key] = 100 * expm1(gated['gated_structure'][mid])
        cases['all'].append(key)
        cases[data[key]['case']].append(key)
    require(retired == ['m23298ba0c4'] and len(cases['all']) == 333, retired)
    for case, members in cases.items():
        for label, forecasts in prices.items():
            saved = expected.pop(case + '/' + label)
            result = statistics(members, data, observed, [forecasts[key] for key in members])
            require(set(saved) == set(result) | {'family', 'model'}, set(saved) ^ set(result))
            match(saved, **result)
            print(case, label, len(members), saved['rho'], saved['med_abs_log'], saved['problem_log'],
                  round(result['within_noise'] * len(members)), round(result['within_1pp'] * len(members)),
                  'vs zero', result['better'], result['equal'], result['worse'])
    require(not expected, 'extra common scores')
    return {key: panel[key]['mid'] for key in cases['all']}, data, observed, prices


def decisions(core, peer, rows, prior, binding, data, observed, prices, *, gated=False):
    from codex_review_gatefit import terms as contributions

    terms = {key: contrast(row) for key, row in data.items() if row['scope'] in ('test', 'control', 'intent')
             or (row['scope'] in ('history', 'repeat') and row['alternative_mt'])}
    replay = {}
    with redirect_stdout(io.StringIO()):
        scales = folds(peer, data, observed, terms, replay)
    coefficients = keyed(strict_json(core, 'folds'), 'fold')
    full = [menu for menu in strict_json(core, 'success')['menus'] if menu['arm'] == 'structure']
    available = {frozenset(arm['mid'] for arm in menu['options']): menu for menu in full}
    require(len(available) == len(full) == 120, 'core menu inventory')
    expected = dict(opportunities(data))
    results = indexed(peer, 'scorecard-menus', 'decision_line model')
    if gated:
        added = indexed(peer, 'gates-menus', 'decision_line model')
        require(len(added) == 58 and results.keys().isdisjoint(added), 'decision coverage')
        results.update(added)
    patterns = links(peer)
    counts, missed = Counter(), Counter()
    profiles = defaultdict(Counter)
    for line, saved in peer.csv(PREFIX + 'decisions.csv').items():
        family, study, cell, requirement = (saved[key] for key in ('fold', 'study', 'cell', 'requirement'))
        arms = expected.pop((family, study, cell, requirement, frozenset(saved['ranked'].split('>'))))
        require(saved['baseline'] == arms[0] and len(arms) == len(saved['ranked'].split('>')), line)
        if family == 'removal':
            continue
        counts['frames'] += 1
        keys = {arm: f'{study}/{cell}/{arm}' for arm in arms if arm != 'keep'}
        if set(keys.values()) - binding.keys():
            continue
        counts['complete'] += 1
        mids = {arm: binding[key] for arm, key in keys.items()}
        mapping = frozenset(mids.get(arm) for arm in arms)
        require(len(arms) == len(mapping), line)
        reference = available.pop(mapping, None)
        if reference is None:
            missed[family, study, tuple(arms)] += 1
            continue
        context = context_of(data[keys[arms[1]]], arms)
        exact(saved, context=context, null_failed=False)
        require(not reference['null_failed'] and not reference['contaminated'], line)
        require(reference['requirement'] == {'column': 'col', 'both': 'both', 'optional': 'none'}[requirement], line)
        require(reference['options'][0]['id'] == 'keep' and reference['options'][0]['mid'] == mids.get(arms[0]), line)
        require(len({(shape(data[key]), data[key]['pin']) for key in keys.values()}) == 1, line)
        _, train = replay['case', family]
        for key in keys.values():
            require(all(data[key]['source'] != data[fit]['source'] and shape(data[key]) != shape(data[fit])
                        for fit in train), key)
        fold = 'LOCO:' + reference['family']
        require(reference['fold'] == fold, line)
        constants = prior | coefficients[fold,]['arms']['structure']['constants']
        estimates = {keys[arm]: 100 * expm1(rows[mid]['price'](constants, 'structure')) for arm, mid in mids.items()}
        counts[family] += 1
        vectors = {'core': estimates, 'independent': None, 'interval': prices['interval']}
        if gated:
            detail = coefficients[fold,]['arms']['structure']
            enabled = {key for key, switch in detail['gates'].items() if switch['priced']}
            vectors['gated'] = {}
            for arm, mid in mids.items():
                parts = contributions(rows[mid], constants, 'structure')
                vectors['gated'][keys[arm]] = 100 * expm1(sum(value for key, value in parts.items() if key in enabled))
        for label, vector in vectors.items():
            report = results.pop(f'{line}/{label}')
            exact(report, family=family, context=context, core_fold=fold, mids=';'.join(sorted(mids.values())))
            flags, active, measured, prediction = replay_card(report, arms, keys, patterns, data, observed, terms,
                                                             scales[family], fixed=vector)
            profiles[label, active].update(menus=1, ties=report['tie'] == 'True', **flags)
            if flags['active_hits']:
                print('active joint hit', label, line, cell, report['choice'], report['increment'],
                      round(prediction, 5), round(measured, 5))
    require(not expected and not results and counts == {'frames': 344, 'complete': 78, 'column': 23,
                                                      'remap': 6, 'stream': 29}, counts)
    print('matched', dict(counts), 'excluded', dict(missed))
    for label, tally in sorted(profiles.items()):
        print('decisions', *label, dict(tally))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('core')
    parser.add_argument('peer')
    parser.add_argument('--menus', action='store_true', help='compare only the complete exact menu intersection')
    parser.add_argument('--gates', action='store_true', help='also validate the peer gated tables at 92b1072857a')
    args = parser.parse_args()
    core, peer = Snapshot(args.core), Snapshot(args.peer)
    frames = defaultdict(dict) if args.gates else None
    with load(core) as model:
        rows, held = audit(core, model, frames)
        prior = model.load_constants(None)
    core_summary(peer, rows, held)
    extra = None
    if args.gates:
        from codex_review_gatefit import peer_tables
        peer_tables(core, peer, prior, rows, frames)
        extra = {'gated_' + arm: {mid: entry[1] for mid, entry in frames['loco', arm].items()} for arm in ARMS}
        core_summary(peer, rows, extra, gated=True)
    intersection = common_summary(peer, rows, held, extra)
    if args.menus:
        decisions(core, peer, rows, prior, *intersection, gated=args.gates)
