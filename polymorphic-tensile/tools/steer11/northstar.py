#!/usr/bin/env python3
"""Usage: python3 -B tools/steer11/northstar.py PANEL=REF:PATH ... [--methods F0,Fp,...]

Steering's north-star table from eval11's registered scorecards (read-only, git show REF:PATH, PATH relative to
polymorphic-tensile/). For each panel and GA cell: n, resolved (registered mask), and per method the median absolute
log error, Spearman rho with its 95% interval (scorecard 'rank'), sign hits on resolved rows, and gain calls/wins;
plus the always-slower comparator. Prints a markdown table. Numbers are copied from the scorecards, not recomputed;
steering's independent replays of the primaries are separate (tools/steer10/score_replay.py).
"""
import argparse
import json
import subprocess

PREFIX = 'polymorphic-tensile/'


def load(spec):
    ref, _, path = spec.partition(':')
    return json.loads(subprocess.check_output(['git', 'show', f'{ref}:{PREFIX}{path}'], text=True))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('panels', nargs='+')
    ap.add_argument('--methods', default=None)
    a = ap.parse_args()
    print('| Panel | Cell | n | Resolved | Method | Median abs log error | Spearman [95%] | Sign hits (always slower) | Gains wins/calls |')
    print('|---|---|---:|---:|---|---:|---|---|---|')
    for item in a.panels:
        name, _, spec = item.partition('=')
        d = load(spec)
        # Most scorecards keep per-cell results under 'summaries'; L15's (schema with GA4 strata) uses 'cells' plus a
        # pooled 'population', which is its registered primary (review-12 R130).
        cells = sorted((d.get('summaries') or d.get('cells') or {}).items())
        if 'population' in d:
            cells = [('pooled', d['population'])] + cells
        for cell, s in cells:
            if 'methods' not in s:  # empty cell (e.g. no GA2 rows): the scorecard records only n and a reason
                continue
            methods = a.methods.split(',') if a.methods else sorted(s['methods'])
            for m in methods:
                v = s['methods'].get(m)
                if v is None:
                    continue
                r = s.get('rank', {}).get(m) or {}
                rho = r.get('rho')
                ci = r.get('interval95')
                sp = f"{rho:.3f} [{ci[0]:.3f}, {ci[1]:.3f}]" if rho is not None and ci else 'undefined'
                g = v.get('gains') or {}
                print(f"| {name} | {cell} | {s['n']} | {s['resolved']} | {m} | {v['median_abs_log_error']:.4f} | {sp} | "
                      f"{v.get('hits')} ({s['always_slower']['hits']}) | {g.get('wins')}/{g.get('calls')} |")


if __name__ == '__main__':
    main()
