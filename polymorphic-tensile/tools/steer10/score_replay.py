#!/usr/bin/env python3
"""Usage: python3 -B tools/steer10/score_replay.py PAIRS.jsonl ARM BASE [--seed N] [--draws N] [--cell FIELD,FIELD]
          [--obs FIELD] [--prices FIELD] [--floor FIELD] [--select KEY=VALUE ...]

Steering's independent replay of a held-out primary: one row per body (first pass), observed percent change
(positive = slower) in --obs (default 'observed'), per-method predicted percent change in --prices (default 'prices').
Error = |ln(1 + pred/100) - ln(1 + obs/100)|. Primary = median error(ARM) - median error(BASE), percentile interval
from DRAWS paired body draws with replacement (numpy default_rng(seed), one integers() call of shape (draws, n)).
Also prints, per cell and overall: n, median errors, sign hits on resolved rows (|obs| > floor, if --floor given),
and predicted-gain precision (predicted < 0 -> a gain call; a win is obs < -floor). Reads only the given file.
"""
import argparse
import json
import math
from collections import defaultdict

import numpy as np


def err(pred, obs):
    return abs(math.log1p(pred / 100.0) - math.log1p(obs / 100.0))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('pairs')
    ap.add_argument('arm')
    ap.add_argument('base')
    ap.add_argument('--seed', type=int, default=10030)
    ap.add_argument('--draws', type=int, default=10000)
    ap.add_argument('--cell', default='natural,parts')
    ap.add_argument('--obs', default='observed')
    ap.add_argument('--prices', default='prices')
    ap.add_argument('--floor', default=None)
    ap.add_argument('--select', nargs='*', default=[])
    a = ap.parse_args()
    rows = [json.loads(line) for line in open(a.pairs) if line.strip()]
    for kv in a.select:
        k, v = kv.split('=', 1)
        rows = [r for r in rows if str(r.get(k)) == v or (isinstance(r.get(k), list) and v in r.get(k))]
    methods = sorted({m for r in rows for m in r[a.prices]})
    cells = defaultdict(list)
    for r in rows:
        cells[tuple(r.get(f) for f in a.cell.split(','))].append(r)
    print(f'rows {len(rows)} methods {methods}')

    def summary(name, rs):
        out = [f'{name}: n={len(rs)}']
        for m in methods:
            e = [err(r[a.prices][m], r[a.obs]) for r in rs if m in r[a.prices]]
            out.append(f'{m}={np.median(e):.5f}' if e else f'{m}=NA')
        print('  '.join(out))
        if a.floor:
            for m in methods:
                res = [r for r in rs if abs(r[a.obs]) > r[a.floor]]
                hits = sum(1 for r in res if r[a.prices][m] != 0 and (r[a.prices][m] > 0) == (r[a.obs] > 0))
                calls = [r for r in rs if r[a.prices][m] < 0]
                wins = sum(1 for r in calls if r[a.obs] < -r[a.floor])
                print(f'    {m}: sign hits {hits}/{len(res)} resolved; gain precision {wins}/{len(calls)}')

    summary('all', rows)
    for c in sorted(cells, key=str):
        summary(f'cell {c}', cells[c])
    ea = np.array([err(r[a.prices][a.arm], r[a.obs]) for r in rows])
    eb = np.array([err(r[a.prices][a.base], r[a.obs]) for r in rows])
    point = float(np.median(ea) - np.median(eb))
    rng = np.random.default_rng(a.seed)
    idx = rng.integers(0, len(rows), size=(a.draws, len(rows)))
    diffs = np.median(ea[idx], axis=1) - np.median(eb[idx], axis=1)
    lo, hi = np.percentile(diffs, [2.5, 97.5])
    print(f'primary {a.arm} - {a.base}: {point:+.5f} [{lo:+.5f}, {hi:+.5f}] pass={hi < 0}')


if __name__ == '__main__':
    main()
