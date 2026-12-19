#!/usr/bin/env python3
"""Usage: python3 -B tools/steer12/sign_replay.py LABELS PRICES [--ga3 METHOD] [--ga2 METHOD] [--seed 12001]
          [--draws 10000] [--by FIELD ...]

Steering's independent replay of the phase-12 SG sign primary (notes/claude-steer-12.md:S1 D2.1, S2, S3; review-13
R1/R8; eval12 E2/E3) and of its additions clip secondary. Read-only.

LABELS and PRICES are REF:PATH (git show; PATH relative to polymorphic-tensile/) or plain paths. LABELS is a JSONL of
first-pass rows with 'case', 'observed' (percent, positive = slower), 'resolved' (bool), 'natural', 'ga'. PRICES is a
JSON whose 'rows' map case -> {method: percent} (an evaluator release) or case -> {'delta_pct': {method: percent}}
(a builder pricing file). The SG price is METHOD by GA (defaults: --ga3 default --ga2 F0, where 'default' is the
P1 forecaster's own field when present).

Removals (natural > 1): contribution +1 for a resolved gain called a gain (pred < 0 and obs < 0), -1 for a resolved
slowdown called a gain, 0 otherwise; primary = mean over ALL removal rows; paired body draws with
numpy default_rng(seed).integers(0, n, (draws, n)); linear percentiles. Also: all-call precision (every gain call in
the denominator, unresolved included), resolved-only precision, recall of resolved gains, per --by field.
Additions (natural == 1): clip secondary = median |ln(1+clip/100) - ln(1+obs/100)| minus the unclipped median, with
clip = max(0, pred), paired draws, plus how many rows the clip changes.
"""
import argparse
import json
import math
import subprocess
from collections import defaultdict

import numpy as np

TOP = subprocess.check_output(['git', 'rev-parse', '--show-toplevel'], text=True).strip()


def read(spec):
    if ':' in spec and not spec.startswith('/'):
        ref, path = spec.split(':', 1)
        return subprocess.check_output(['git', '-C', TOP, 'show', f'{ref}:polymorphic-tensile/{path}'], text=True)
    return open(spec).read()


def price_of(entry, method):
    if 'delta_pct' in entry and isinstance(entry['delta_pct'], dict):
        if method == 'default' and entry.get('predicted_delta') is not None:
            return entry['predicted_delta']
        return entry['delta_pct'].get(method)
    return entry.get(method)


def interval(values, rng_draws):
    means = values[rng_draws].mean(axis=1)
    return float(np.percentile(means, 2.5)), float(np.percentile(means, 97.5))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('labels')
    ap.add_argument('prices')
    ap.add_argument('--ga3', default='default')
    ap.add_argument('--ga2', default='F0')
    ap.add_argument('--seed', type=int, default=12001)
    ap.add_argument('--draws', type=int, default=10000)
    ap.add_argument('--by', nargs='*', default=['ga', 'logic_file'])
    a = ap.parse_args()
    labels = [json.loads(line) for line in read(a.labels).splitlines() if line.strip()]
    prices = json.loads(read(a.prices))
    prices = prices.get('rows', prices)
    rem, add, missing = [], [], 0
    for r in labels:
        entry = prices.get(r['case'])
        method = a.ga3 if int(r['ga']) == 3 else a.ga2
        p = price_of(entry, method) if entry is not None else None
        if p is None or (isinstance(p, float) and math.isnan(p)):
            missing += 1
            continue
        row = dict(r, pred=float(p))
        (rem if int(r['natural']) > 1 else add).append(row)
    out = {'labels': len(labels), 'missing_price': missing, 'methods': {'GA3': a.ga3, 'GA2': a.ga2}}
    if rem:
        c = np.array([(1 if r['observed'] < 0 else -1) if (r['resolved'] and r['pred'] < 0) else 0 for r in rem],
                     dtype=float)
        rng = np.random.default_rng(a.seed)
        draws = rng.integers(0, len(rem), (a.draws, len(rem)))
        lo, hi = interval(c, draws)
        calls = sum(r['pred'] < 0 for r in rem)
        wins = sum(r['pred'] < 0 and r['resolved'] and r['observed'] < 0 for r in rem)
        losses = sum(r['pred'] < 0 and r['resolved'] and r['observed'] > 0 for r in rem)
        gains = sum(r['resolved'] and r['observed'] < 0 for r in rem)
        out['removals'] = dict(n=len(rem), resolved=sum(bool(r['resolved']) for r in rem), resolved_gains=gains,
                               gain_calls=calls, wins=wins, losses=losses, unresolved_calls=calls - wins - losses,
                               primary=float(c.mean()), interval=[lo, hi],
                               precision_all_calls=(wins / calls) if calls else None,
                               precision_resolved=(wins / (wins + losses)) if wins + losses else None,
                               recall=(wins / gains) if gains else None,
                               passes=bool(lo > 0 and calls and wins / calls > .51 and gains and wins / gains > .16))
        for field in a.by:
            cells = defaultdict(lambda: [0, 0, 0, 0])
            for r, ci in zip(rem, c):
                k = str(r.get(field))
                cells[k][0] += 1
                cells[k][1] += ci
                cells[k][2] += r['pred'] < 0
                cells[k][3] += bool(r['resolved'] and r['observed'] < 0)
            out['removals'][f'by_{field}'] = {k: dict(n=v[0], net=int(v[1]), calls=int(v[2]), gains=int(v[3]))
                                             for k, v in sorted(cells.items())}
    if add:
        def err(p, o):
            return abs(math.log1p(p / 100.0) - math.log1p(o / 100.0))
        e0 = np.array([err(r['pred'], r['observed']) for r in add])
        e1 = np.array([err(max(0.0, r['pred']), r['observed']) for r in add])
        rng = np.random.default_rng(a.seed)
        draws = rng.integers(0, len(add), (a.draws, len(add)))
        diff = np.median(e1[draws], axis=1) - np.median(e0[draws], axis=1)
        out['additions'] = dict(n=len(add), clipped_rows=int(sum(r['pred'] < 0 for r in add)),
                                median_clip=float(np.median(e1)), median_unclipped=float(np.median(e0)),
                                clip_minus_unclipped=float(np.median(e1) - np.median(e0)),
                                interval=[float(np.percentile(diff, 2.5)), float(np.percentile(diff, 97.5))],
                                faster_resolved=sum(bool(r['resolved'] and r['observed'] < 0) for r in add))
    print(json.dumps(out, indent=1))


if __name__ == '__main__':
    main()
