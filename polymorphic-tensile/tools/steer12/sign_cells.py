#!/usr/bin/env python3
"""P1 gain calls by edit direction and GA mode over revealed sweep batches (descriptive, exposed data only).

Usage, from polymorphic-tensile/: python3 -B tools/steer12/sign_cells.py [--pool N] [--slurm N]
    or [--pool-list p01,...,p18] [--slurm-list s01,...,s09] to name the batches (S07 never ran: name the list).
Per-site rows ('pool', 'slurm') keep the machines apart; the 'all' row pools them and is a count only.
Rows come from the labels (ga, natural, parts, observed, resolved) joined to the frozen P1 price:
graph/codex-sweep12p/pNN-release.json:rows[case].P1 and graph/codex-sweep12s/sNN-prices.json:rows[case].predicted_delta.
A removal is natural > 1 (-> 1), an addition natural = 1 (-> parts). A call is P1 < 0; a win is a call on a resolved
row with observed < 0; a loss a call on a resolved row with observed >= 0. Per-batch call totals are checked against
the evaluator's score file (overall / all). Declared singleton panels (resolved is None, signs null; review-13 R113,
R122) carry no sign inference: they are checked, counted apart and left out of every sign total.
Nothing here is fitted or scored.
"""
import argparse, collections, json, subprocess

def show(ref, path):
    out = subprocess.run(['git', 'show', f'{ref}:polymorphic-tensile/{path}'], capture_output=True, text=True, check=True)
    return out.stdout

def batches(a):
    pool = a.pool_list.split(',') if a.pool_list else [f'p{n:02d}' for n in range(1, a.pool + 1)]
    slurm = a.slurm_list.split(',') if a.slurm_list else [f's{n:02d}' for n in range(1, a.slurm + 1)]
    for b in pool:
        n = int(b[1:])
        ref, base = 'origin/pt/codex-sweep12p', f'graph/codex-sweep12p/p{n:02d}'
        price = {k: v['P1'] for k, v in json.loads(show(ref, base + '-release.json'))['rows'].items()}
        score = json.loads(show(ref, base + '-score.json'))['overall']['methods']['P1']['signs']
        yield 'pool', f'P{n:02d}', ref, base, price, score
    for b in slurm:
        n = int(b[1:])
        ref, base = 'origin/pt/codex-sweep12s', f'graph/codex-sweep12s/s{n:02d}'
        price = {k: v['predicted_delta'] for k, v in json.loads(show(ref, base + '-prices.json'))['rows'].items()}
        score = json.loads(show(ref, base + '-score.json'))['all']['methods']['P1']['signs']
        yield 'slurm', f'S{n:02d}', ref, base, price, score

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--pool', type=int, default=15)
    ap.add_argument('--slurm', type=int, default=4)
    ap.add_argument('--pool-list'); ap.add_argument('--slurm-list')
    a = ap.parse_args()
    tables = collections.defaultdict(collections.Counter)
    singles = []
    for site, name, ref, base, price, score in batches(a):
        mine = collections.Counter()
        labels = [json.loads(line) for line in show(ref, base + '-labels.jsonl').splitlines()]
        if score is None or all(l['resolved'] is None for l in labels):
            if score is not None or any(l['resolved'] is not None for l in labels):
                raise SystemExit(f'{name}: mixed singleton and resolved rows')
            singles.append((name, len(labels)))
            continue
        for l in labels:
            direction = 'removal' if l['natural'] > 1 else 'addition'
            call = price[l['case']] < 0
            outcome = ('unresolved' if not l['resolved'] else 'wins' if l['observed'] < 0 else 'losses') if call else None
            gain = l['resolved'] and l['observed'] < 0
            for key in (('all',), (site,), (direction,), (direction, f"GA{l['ga']}"), (site, direction)):
                c = tables[key]
                c['n'] += 1; c['resolved'] += bool(l['resolved']); c['resolved_gains'] += gain; c['calls'] += call
                if outcome: c[outcome] += 1
            mine['calls'] += call
            if outcome: mine[outcome] += 1
        for f in ('calls', 'wins', 'losses', 'unresolved'):
            if mine[f] != (score.get(f) or 0):
                print(f'WARNING {name}: {f} {mine[f]} here vs {score.get(f)} in the score file')
    for name, n in singles:
        print(f'{name}: declared singleton, {n} row(s), no sign inference; excluded from the totals below')
    for key in sorted(tables, key=lambda t: (len(t), t)):
        c = tables[key]
        prec = c['wins'] / c['calls'] if c['calls'] else float('nan')
        rec = c['wins'] / c['resolved_gains'] if c['resolved_gains'] else float('nan')
        print(f"{'/'.join(key):16s} n {c['n']:6d} resolved {c['resolved']:6d} calls {c['calls']:4d} wins {c['wins']:3d} "
              f"losses {c['losses']:4d} unresolved {c['unresolved']:3d} resolved gains {c['resolved_gains']:4d} "
              f"precision {prec:.3f} recall {rec:.3f}")

if __name__ == '__main__':
    main()
