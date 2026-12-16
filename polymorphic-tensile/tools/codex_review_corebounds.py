#!/usr/bin/env python3
"""Usage: codex_review_corebounds.py 33466f469a0 11692bb7c61 — fixed RDNA path bounds, no fitting."""

import argparse
from collections import Counter, defaultdict
from math import expm1, inf, isfinite, log, log1p

from codex_review_common import cohort, locked
from codex_review_corefolds import cell_of, load
from codex_review_folds import indexed, role
from codex_review_graphrows import Snapshot, audit
from codex_review_queue import require


def features(state):
    def imbalance(field):
        channels = state['C']
        spread = min(channels, max(1, state[field]))
        return (channels / spread - 1) / (channels - 1) if channels > 1 else 0.

    weight = state['w_A']
    terms = [weight * imbalance(key) + (1 - weight) * imbalance(key + '_B') for key in ('D_g', 'D_l')]
    terms.append(state['reuse_excess'])
    require(all(isfinite(entry) and entry >= 0 for entry in terms), terms)
    return terms


def envelope(before, after):
    low, high = 0., 0.
    for old, new in zip(before, after, strict=True):
        if old == new:
            continue
        if old == 0:
            high = inf
        elif new == 0:
            low = -inf
        else:
            limit = log(new / old)
            low += min(0., limit)
            high += max(0., limit)
    return low, high


def alias(state, cell):
    return (state['S_stagger'] >= 2 and state['rho'] < .5 and
            cell['K'] * state['regime']['bpe'] in (16384, 32768))


def assess(model, row, name):
    cell = cell_of(row, False)
    require(not row['base_edit'] and cell['arch'] == 'gfx1201', name)
    result = model.predict(cell, model.parse_edit(row['edit']), model.load_constants(None))
    edited = result['edited']
    require(not result['refusals'] and all(item.get('prepacked', True) for item in (cell, edited)), name)
    left, right = (model.mechanism_state(item) for item in (cell, edited))
    require(all(left[key] == right[key] for key in ('C', 'rho', 'g', 'iters_per_wg', 'w_A')), name)
    if alias(left, cell) != alias(right, edited):
        return None
    before, after = features(left), features(right)
    lower, upper = envelope(before, after)
    require(lower - 1e-10 <= log1p(result['delta_pct'] / 100) <= upper + 1e-10, name)
    return 100 * expm1(lower), 100 * expm1(upper), before, after


def check(core, peer):
    observed = audit(peer)
    rows = indexed(peer, 'measurements', 'study cell edit')
    records = locked(peer, cohort(core, peer, rows, observed), rows, observed)
    summary = defaultdict(Counter)
    missed = defaultdict(list)
    overrides = Counter()
    with load(core) as model:
        require(model.CONCURRENCY == 'window', 'not the resident-window model')
        for name, entry in records.items():
            family = rows[name]['case']
            if family == 'stream':
                continue
            band = assess(model, entry, name)
            if band is None:
                summary[family]['changed alias: no bound'] += 1
                continue
            lower, upper, before, after = band
            actual = observed[name]
            error = max(lower - actual, actual - upper, 0.)
            tolerance = float(rows[name]['noise_pct'])
            fixed = lower == upper
            category = 'zero' if fixed else 'cannot win' if lower == 0 else 'cannot lose' if upper == 0 else 'mixed'
            summary[family].update(n=1, impossible_1pp=error > 1 + 1e-7, outside_source=error > tolerance + 1e-7,
                                   fixed_miss_1pp=fixed and error > 1 + 1e-7)
            summary[family][category] += 1
            if error > 1 + 1e-7:
                overrides[role(rows[name])] += 1
                missed[family].append((entry['mid'], name, round(actual, 4), round(lower, 4), round(upper, 4),
                                       tuple(round(term, 6) for term in before + after)))
    for family, counts in sorted(summary.items()):
        print(family, dict(counts))
        print('first two incompatible:', missed[family][:2])
    print('incompatible by role', dict(overrides))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('core')
    parser.add_argument('peer')
    args = parser.parse_args()
    check(Snapshot(args.core), Snapshot(args.peer))
