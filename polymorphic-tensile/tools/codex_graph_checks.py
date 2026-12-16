#!/usr/bin/env python3
"""Usage: python3 tools/codex_graph_checks.py [--check] [--legacy-pool candidates.csv]

Post-design sensitivity checks, not additional holdouts. Reuse the frozen
case-held predictions; the optional historical timing pool never trains them.
"""

import argparse
import hashlib
import math
from pathlib import Path
from statistics import mean, median

import graph_edit
from codex_graph_evidence import OUT, check, collect, publish, table
from codex_graph_model import folds, metrics, pattern, spearman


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
    checks = list(subsets(collect()))
    publish(OUT / 'sensitivity.csv', table(checks), args.check)
    print(f'{len(checks)} overlapping diagnostics; no refit')
    if args.legacy_pool:
        print(table([historical(args.legacy_pool)]), end='')


if __name__ == '__main__':
    main()
