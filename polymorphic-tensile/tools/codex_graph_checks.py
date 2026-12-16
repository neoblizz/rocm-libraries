#!/usr/bin/env python3
"""Usage: python3 tools/codex_graph_checks.py [--check] [--legacy-pool candidates.csv]

Post-design sensitivity checks, not additional holdouts. Reuse the frozen
case-held predictions; the optional historical timing pool never trains them.
"""

import argparse
import hashlib
import math
from collections import defaultdict
from pathlib import Path
from statistics import mean, median

import graph_edit
from codex_graph_evidence import OUT, check, collect, percent, publish, table
from codex_graph_model import decisions, folds, graph_record, metrics, pattern, propose, spearman, strata


def subsets(rows):
    """Change reporting weights, never model coefficients or proposal order."""
    _, predictions = folds(rows)
    prices = {item['key']: item['predicted_pct'] for item in predictions}
    publish(OUT / 'predictions.csv', table(predictions), True)
    panels = {
        'r2-clamp': lambda item: item.study == 'r2' and item.edit == 'clamp',
        'live-clamp': lambda item: pattern(item) == 'live removal',
        'v1-and-v1b': lambda item: item.study in ('graph_edit_v1', 'graph_edit_v1b'),
        'v1-and-v1b-intact': lambda item: item.detail.startswith('intact'),
        'mapping-identity': lambda item: pattern(item) == 'mapping identity',
        'mapping-previously-safe': lambda item: pattern(item) == 'previously safe flip',
        'mapping-live-repair': lambda item: pattern(item) == 'axis repair',
        'column-live-repair': lambda item: item.edit == 'column' and pattern(item) == 'axis repair',
        'prepacked': lambda item: item.case == 'remap' and '+' not in item.edit,
        'strip-only': lambda item: item.edit == 'strip',
        'per-call': lambda item: '+' in item.edit,
        'split-without-runtime-duplicate': lambda item: item.case == 'split' and item.edit != 'b8rt',
        'static': lambda item: item.edit == 'sk3',
        'static-grid-as-proposed': lambda item: item.edit == 'sk3' and str(item.regime.grid) == item.realized_grid,
        'static-fallback': lambda item: item.edit == 'hybrid_static',
        'queue-vs-incumbent': lambda item: item.edit == 'queue',
        'steal-increment': lambda item: item.edit == 'steal_increment',
        'stream-as-proposed': lambda item: item.case == 'stream' and item.scope == 'test',
        'genuine-selection': lambda item: item.scope == 'history',
    }
    for name, included in panels.items():
        selected = [item for item in rows if item.key in prices and included(item)]
        yield dict(subset=name, **metrics(selected, [prices[item.key] for item in selected]))


def recovery(menu, frame, exposure, patterns):
    """Price both the arm and its matched increment; outcomes never resolve a prediction tie."""
    actions = set(menu['ranked'].split('>'))
    fallback = menu['baseline']
    regimes = {frame[arm].regime for arm in actions - {'keep'}}
    check(len(regimes) == 1 and fallback in actions, 'incompatible menu')
    ranking = propose(regimes.pop(), menu['requirement'], actions, exposure)
    choice, predicted = ranking[0]
    offered = choice != fallback
    tied = ranking[1][1] == predicted
    observed = {arm: frame[arm].delta_pct if arm != 'keep' else 0.0 for arm in actions}
    best = min(observed.values())
    winners = sorted(arm for arm, value in observed.items() if value == best)
    def associated(arm):
        return patterns[frame[arm].key] if arm != fallback else ''

    projected = percent(100 + predicted, 100 + dict(ranking)[fallback])
    measured = percent(100 + observed[choice], 100 + observed[fallback])
    source = 'direct' if fallback == 'keep' else 'normalized'
    if not offered:
        source = 'identity'
    elif fallback == 'clamp' and frame[choice].vs_clamp_pct is not None:
        measured = frame[choice].vs_clamp_pct
        source = 'paired'
    accepted = not menu['null_failed']
    opportunity = accepted and observed[fallback] - best > 1
    exact = opportunity and not tied and winners == [choice]
    priced = exact and abs(observed[choice] - predicted) <= 1
    both = priced and abs(measured - projected) <= 1
    active = menu['context'] not in ('clamp bypass', 'repeated clamp', 'mapping identity', 'previously safe flip')
    return dict(choice=choice, pattern=associated(choice), best=';'.join(winners),
                best_pattern=';'.join(filter(None, map(associated, winners))), tie=tied,
                predicted_pct=predicted, observed_pct=observed[choice], increment=source,
                predicted_increment_pct=projected, observed_increment_pct=measured,
                failed_null=not accepted, offers=accepted and offered,
                harms=accepted and observed[choice] - observed[fallback] > 1,
                opportunities=opportunity, unique_best=exact, priced_arm=priced, priced_both=both,
                active_opportunities=active and opportunity, active_hits=active and both)


def recovery_cards(rows):
    """Use the original menus and held coefficients, once per stratum and once per case test."""
    scores, predictions = folds(rows)
    publish(OUT / 'folds.csv', table(scores), True)
    menus = list(decisions(rows, scores))
    publish(OUT / 'decisions.csv', table(menus), True)
    graph = graph_record(rows, predictions)
    links = {item['compensation_edit_id']: item['id'] for item in graph['patterns']}
    patterns = {key: links[item['id']] for item in graph['edits'] if item['id'] in links for key in item['row_keys']}
    frames = defaultdict(dict)
    for row in rows:
        if row.scope in ('test', 'control'):
            frames[row.study, row.cell][row.edit] = row
    scales = {(item['axis'], item['fold']): item['exposure'] for item in scores if item['model'] == 'purged'}
    cards = []
    for line, menu in enumerate(menus, 2):
        frame = frames[menu['study'], menu['cell']]
        regimes = {arm.regime for arm in frame.values()}
        check(len(regimes) == 1, 'stratum changes inside a menu')
        tests = {'case': menu['fold']}
        if menu['fold'] != 'removal':
            tests.update(strata(regimes.pop()))
        for axis, name in tests.items():
            result = recovery(menu, frame, scales[axis, name], patterns)
            if axis == 'case':
                check((result['choice'], result['predicted_pct']) == (menu['choice'], menu['predicted_pct']),
                      'LOCO decision drift')
            cards.append(dict(axis=axis, fold=name, decision_line=line, **result))
    fields = ('failed_null', 'offers', 'harms', 'opportunities', 'unique_best', 'priced_arm', 'priced_both',
              'active_opportunities', 'active_hits')
    summary = []
    for axis, name in scales:
        matches = [card for card in cards if (card['axis'], card['fold']) == (axis, name)]
        summary.append(dict(axis=axis, fold=name, menus=len(matches),
                            **{key: sum(item[key] for item in matches) for key in fields}))
    return cards, summary


def historical(path):
    expected = '505062a9e7e7be2be8871f4e5e5099febf3e1fff749ba02f3ba4fb304c9fddca'
    check(hashlib.sha256(path.read_bytes()).hexdigest() == expected, 'not the archived 7800-row pool')
    groups, meta = graph_edit.load_pool(path, 'gfx1201')
    absolute, relative, within = [], [], []
    for name, frame in groups.items():
        features = graph_edit.problem_of(meta[name])
        pairs = [(graph_edit.predict_us(item, features), item['_us']) for item in frame]
        absolute.extend(pairs)
        within.append(spearman(*zip(*pairs)))
        relative.extend((pred / pairs[0][0], obs / pairs[0][1]) for pred, obs in pairs)
    error = median(abs(math.log(pred / obs)) for pred, obs in relative)
    return dict(n=len(relative), groups=len(groups), rho_absolute=spearman(*zip(*absolute)),
                rho_ratio=spearman(*zip(*relative)), mean_within=mean(within), median_within=median(within),
                med_abs_log=error, factor=math.exp(error))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true', help='verify committed sensitivity table')
    parser.add_argument('--legacy-pool', type=Path, help='optional read-only archived pool for historical comparison')
    args = parser.parse_args()
    rows = collect()
    checks = list(subsets(rows))
    publish(OUT / 'sensitivity.csv', table(checks), args.check)
    cards, summary = recovery_cards(rows)
    publish(OUT / 'recovery-prices.csv', table(cards), args.check)
    publish(OUT / 'recovery-folds.csv', table(summary), args.check)
    print(len(cards), 'decisions across', len(summary), 'folds')
    print(f'{len(checks)} overlapping diagnostics; no refit')
    if args.legacy_pool:
        print(table([historical(args.legacy_pool)]), end='')


if __name__ == '__main__':
    main()
