#!/usr/bin/env python3
"""P1 gain calls by edit direction and GA mode over revealed sweep batches (descriptive, exposed data only).

Usage, from polymorphic-tensile/: python3 -B tools/steer12/sign_cells.py [--pool N] [--slurm N]
Reads graph/codex-sweep12p/pNN-score.json:by_class and graph/codex-sweep12s/sNN-score.json:stratum.
Class keys are GA mode / g / A / B / D; g>1 is a removal (natural GSU > 1 -> 1), g1 an addition
(tools/eval12/screen.py:110). X1-F keys carry an extra X1-F/ prefix. Nothing here is fitted or scored.
"""
import argparse, collections, json, subprocess

def show(ref, path):
    out = subprocess.run(['git', 'show', f'{ref}:polymorphic-tensile/{path}'], capture_output=True, text=True, check=True)
    return json.loads(out.stdout)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--pool', type=int, default=14)
    ap.add_argument('--slurm', type=int, default=3)
    a = ap.parse_args()
    rows = []
    for n in range(1, a.pool + 1):
        d = show('origin/pt/codex-sweep12p', f'graph/codex-sweep12p/p{n:02d}-score.json')
        rows += [('pool', k, v) for k, v in d['by_class'].items()]
    for n in range(1, a.slurm + 1):
        d = show('origin/pt/codex-sweep12s', f'graph/codex-sweep12s/s{n:02d}-score.json')
        rows += [('slurm', k, v) for k, v in d['stratum'].items()]

    def cell(key):
        parts = key.split('/')
        if parts[0] == 'X1-F':
            parts = parts[1:]
        return parts[0], 'removal' if parts[1] == 'g>1' else 'addition'

    tables = collections.defaultdict(collections.Counter)
    for site, key, v in rows:
        s = v['methods']['P1']['signs']
        ga, direction = cell(key)
        for name in (('all',), (direction,), (direction, ga), (site, direction)):
            c = tables[name]
            c['n'] += v['n']
            for f in ('calls', 'wins', 'losses', 'unresolved', 'resolved_gains'):
                c[f] += s.get(f) or 0
    for name in sorted(tables, key=lambda t: (len(t), t)):
        c = tables[name]
        prec = c['wins'] / c['calls'] if c['calls'] else float('nan')
        rec = c['wins'] / c['resolved_gains'] if c['resolved_gains'] else float('nan')
        print(f"{'/'.join(name):18s} n {c['n']:6d} calls {c['calls']:4d} wins {c['wins']:3d} losses {c['losses']:4d} "
              f"unresolved {c['unresolved']:3d} resolved gains {c['resolved_gains']:4d} precision {prec:.3f} recall {rec:.3f}")

if __name__ == '__main__':
    main()
