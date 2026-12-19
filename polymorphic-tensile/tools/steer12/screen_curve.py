#!/usr/bin/env python3
"""Graph-screen capture curve on revealed sweep rows (descriptive, exposed data only).

Usage, from polymorphic-tensile/: python3 -B tools/steer12/screen_curve.py [--pool N] [--slurm N]
Ranks edits by the frozen P1 predicted delta (most negative first) and reports, for a verification budget of the top
k% of removals, the share of resolved gains and of total gain size (sum of -observed over resolved gains) it captures.
A random order captures k% in expectation. Additions are counted apart (they are screened out, not ranked). Declared
singleton rows (resolved None) are excluded. Rows: graph/codex-sweep12p/pNN-{release.json,labels.jsonl} and
graph/codex-sweep12s/sNN-{prices.json,labels.jsonl}. This is a design statistic, not a test: nothing is fitted.
"""
import argparse, json, subprocess

def show(ref, path):
    return subprocess.run(['git', 'show', f'{ref}:polymorphic-tensile/{path}'], capture_output=True, text=True, check=True).stdout

def load(a):
    rows = []
    for site, ref, prefix, count, key in (('pool', 'origin/pt/codex-sweep12p', 'p', a.pool, 'release'),
                                          ('slurm', 'origin/pt/codex-sweep12s', 's', a.slurm, 'prices')):
        for n in range(1, count + 1):
            base = f'graph/codex-sweep12{prefix}/{prefix}{n:02d}'
            rel = json.loads(show(ref, f'{base}-{key}.json'))['rows']
            price = {k: (v['P1'] if key == 'release' else v['predicted_delta']) for k, v in rel.items()}
            for line in show(ref, base + '-labels.jsonl').splitlines():
                l = json.loads(line)
                if l['resolved'] is None:
                    continue
                rows.append(dict(site=site, ga=l['ga'], removal=l['natural'] > 1, obs=l['observed'], res=l['resolved'],
                                 p=price[l['case']]))
    return rows

def curve(rows, name, budgets=(0.05, 0.1, 0.2, 0.3, 0.5)):
    rs = sorted(rows, key=lambda r: r['p'])
    gains = [r for r in rs if r['res'] and r['obs'] < 0]
    size = sum(-r['obs'] for r in gains)
    print(f'{name}: n {len(rs)}, resolved gains {len(gains)} ({len(gains) / len(rs):.1%})')
    for b in budgets:
        top = rs[:max(1, round(b * len(rs)))]
        g = [r for r in top if r['res'] and r['obs'] < 0]
        print(f'   verify top {b:4.0%} ({len(top):5d} pairs): {len(g) / len(gains):6.1%} of gains, '
              f'{sum(-r["obs"] for r in g) / size:6.1%} of gain size')

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--pool', type=int, default=15)
    ap.add_argument('--slurm', type=int, default=4)
    a = ap.parse_args()
    rows = load(a)
    rem = [r for r in rows if r['removal']]
    add = [r for r in rows if not r['removal']]
    curve(rem, 'removals')
    curve([r for r in rem if r['ga'] == 3], 'GA3 removals')
    curve([r for r in rem if r['ga'] == 2], 'GA2 removals')
    for site in ('pool', 'slurm'):
        curve([r for r in rem if r['site'] == site], f'{site} removals', (0.2, 0.3, 0.5))
    g = [r for r in add if r['res'] and r['obs'] < 0]
    print(f'additions (screened out): n {len(add)}, resolved gains {len(g)}, gain size share of all gains '
          f'{sum(-r["obs"] for r in g) / sum(-r["obs"] for r in rows if r["res"] and r["obs"] < 0):.1%}')

if __name__ == '__main__':
    main()
