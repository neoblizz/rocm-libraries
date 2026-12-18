#!/usr/bin/env python3
"""D29 scorer (frozen before SG2 timing): does ranking by the frozen P1 predicted delta concentrate resolved gains?

Usage, from polymorphic-tensile/:
  python3 -B tools/steer12/screen_test.py REF LABELS RELEASE [--key P1] [--seed 12008] [--draws 10000]
REF is a git ref; LABELS a labels.jsonl path and RELEASE a release/prices JSON path (both under polymorphic-tensile/).
RELEASE rows[case] must hold the price under --key (default P1) for every row: no fallback (review-13 R132). Use
--fallback-predicted-delta only for exposed sweep12s prices files (rows[case]['predicted_delta']), never for D29.
Coverage and order: the label cases must equal the release row keys exactly (as a set, no duplicates), and with
--plan PLAN (a plan JSON whose 'rows' list carries 'id' in plan order) the label order must equal the plan order;
otherwise the run is refused. Release files may be keyed in sorted order; plan order comes from the labels/plan. A row is a resolved gain iff resolved is True and observed < 0. Rows with resolved None are refused.
Ranking: ascending price, ties by plan order (in a bootstrap sample: by position in the sample). With no resolved gain
the test is reported untestable. Bootstrap draws with no resolved gain are discarded and their count is printed.
Primary: share of resolved gains in the top half (k = round(n/2)); pass iff the 2.5th percentile of 10,000 paired row
bootstraps (seeded) exceeds 0.5, the expected share for a random order. Secondary, descriptive: top 30% share, gain-size
shares. Nothing is fitted; the budgets and seed are fixed here.
D29c (secondary, added before any SG2 timing): the same capture share at the 20% budget for two rankings, P1 and the no-fit
area baseline (ascending M*N from the label's problem "arch|M|N|K|batch", ties by plan order); paired bootstrap of the
difference P1 - area with the same draws (seed 12009 stream); pass iff its 2.5th percentile > 0. The 50% budget is
reported for both rankings, descriptively.
With --additions LABELS [LABELS ...] (D29b), print instead the resolved-gain rate over the given fresh addition rows
(natural == 1) and its exact one-sided 97.5% binomial upper bound; pass iff the bound is below 0.01. The denominator is
every addition row with a non-null resolution (resolved True or False); unresolved rows count in n, never in x.
"""
import argparse, json, random, subprocess

def show(ref, path):
    return subprocess.run(['git', 'show', f'{ref}:polymorphic-tensile/{path}'], capture_output=True, text=True, check=True).stdout

def shares(rows, frac, col=0):
    order = sorted(range(len(rows)), key=lambda i: (rows[i][col], i))
    k = max(1, round(frac * len(rows)))
    gains = [r for r in rows if r[1]]
    if not gains:
        return None, None
    top = [rows[i] for i in order[:k]]
    size = sum(r[2] for r in gains)
    return sum(r[1] for r in top) / len(gains), sum(r[2] for r in top if r[1]) / size

def upper(x, n, conf=0.975):
    """Exact one-sided upper bound for a binomial proportion (Clopper-Pearson), by bisection on the CDF."""
    from math import comb
    lo, hi = x / n, 1.0
    for _ in range(100):
        mid = (lo + hi) / 2
        cdf = sum(comb(n, i) * mid ** i * (1 - mid) ** (n - i) for i in range(x + 1))
        lo, hi = (mid, hi) if cdf > 1 - conf else (lo, mid)
    return hi

def additions(ref, paths):
    n = x = 0
    for path in paths:
        for line in show(ref, path).splitlines():
            l = json.loads(line)
            if l['natural'] != 1 or l['resolved'] is None:
                continue
            n += 1
            x += bool(l['resolved']) and l['observed'] < 0
    u = upper(x, n)
    print(f'additions n {n}, resolved gains {x}, rate {x / n:.5f}, 97.5% upper {u:.5f}; pass={u < 0.01}')

def main():
    import sys
    if len(sys.argv) > 2 and sys.argv[2] == '--additions':
        return additions(sys.argv[1], sys.argv[3:])
    ap = argparse.ArgumentParser()
    ap.add_argument('ref'); ap.add_argument('labels'); ap.add_argument('release')
    ap.add_argument('--key', default='P1'); ap.add_argument('--seed', type=int, default=12008)
    ap.add_argument('--draws', type=int, default=10000)
    ap.add_argument('--fallback-predicted-delta', action='store_true')
    ap.add_argument('--plan')
    a = ap.parse_args()
    rel = json.loads(show(a.ref, a.release))['rows']
    labels = [json.loads(line) for line in show(a.ref, a.labels).splitlines()]
    cases = [l['case'] for l in labels]
    if len(set(cases)) != len(cases) or set(cases) != set(rel):
        raise SystemExit('labels do not cover the release rows exactly')
    if a.plan:
        plan = json.loads(show(a.ref, a.plan))['rows']
        if cases != [r['id'] for r in plan]:
            raise SystemExit('label order differs from the plan order')
    rows = []
    for l in labels:
        if l['resolved'] is None:
            raise SystemExit('singleton row refused')
        p = rel[l['case']]
        if a.key in p:
            price = p[a.key]
        elif a.fallback_predicted_delta:
            price = p['predicted_delta']
        else:
            raise SystemExit(f'row {l["case"]} has no {a.key} column')
        gain = bool(l['resolved']) and l['observed'] < 0
        _, m, nn, _, _ = l['problem'].split('|')
        rows.append((price, gain, -l['observed'] if gain else 0.0, int(m) * int(nn)))
    n = len(rows)
    if not any(r[1] for r in rows):
        print(f'n {n}, resolved gains 0: untestable')
        return
    half, half_size = shares(rows, 0.5)
    third, third_size = shares(rows, 0.3)
    rng = random.Random(a.seed)
    draws = []
    for _ in range(a.draws):
        sample = [rows[rng.randrange(n)] for _ in range(n)]
        s, _ = shares(sample, 0.5)
        if s is not None:
            draws.append(s)
    discarded = a.draws - len(draws)
    draws.sort()
    lo, hi = draws[int(0.025 * len(draws))], draws[int(0.975 * len(draws)) - 1]
    print(f'bootstrap draws used {len(draws)}, discarded with no resolved gain {discarded}')
    print(f'n {n}, resolved gains {sum(r[1] for r in rows)}')
    print(f'top 50%: {half:.4f} of gains [{lo:.4f}, {hi:.4f}], {half_size:.4f} of gain size; pass={lo > 0.5}')
    print(f'top 30% (descriptive): {third:.4f} of gains, {third_size:.4f} of gain size')
    p20, _ = shares(rows, 0.2); a20, _ = shares(rows, 0.2, col=3); a50, _ = shares(rows, 0.5, col=3)
    rng2 = random.Random(12009)
    diffs = []
    for _ in range(a.draws):
        sample = [rows[rng2.randrange(n)] for _ in range(n)]
        x, _ = shares(sample, 0.2); y, _ = shares(sample, 0.2, col=3)
        if x is not None:
            diffs.append(x - y)
    diffs.sort()
    print(f'D29c bootstrap draws used {len(diffs)}, discarded with no resolved gain {a.draws - len(diffs)}')
    dlo, dhi = diffs[int(0.025 * len(diffs))], diffs[int(0.975 * len(diffs)) - 1]
    print(f'D29c top 20%: P1 {p20:.4f} vs area {a20:.4f}, difference {p20 - a20:+.4f} [{dlo:+.4f}, {dhi:+.4f}]; pass={dlo > 0}')
    print(f'D29c top 50% (descriptive): P1 {half:.4f} vs area {a50:.4f}')

if __name__ == '__main__':
    main()
