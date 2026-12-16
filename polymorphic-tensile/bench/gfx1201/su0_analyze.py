#!/usr/bin/env python3
"""Summarise a su0_sweep.py results CSV: per-arm statistics and per-group A/B deltas.

Usage:
  su0_analyze.py RESULTS.csv [--metric min_us|mean_us] [--ref ARM] [--csv OUT.csv]

For each `group` the arms are aggregated over repeats (median of the per-repeat statistic) and
reported as a percentage delta against the reference arm (`--ref`, default: the arm named in the
most groups, else the first alphabetically). Positive delta = slower than the reference.

`mean_us` is the default metric. Over the 3 identical-arm pairs of the measured noise floor it
was the tighter of the two (worst |delta| 0.68% vs 1.91% for `min_us`): hipblaslt-bench --adaptive
collects hundreds of samples, so the mean is well averaged while the min is an extreme-order
statistic that one lucky sample moves. Pass `--metric min_us` to cross-check; the per-arm median
`mean_us` and median within-run `cv` are printed in every report either way, so a disagreement
between the two metrics is visible rather than hidden.
"""
import argparse
import collections
import csv
import statistics
import sys


def med(xs):
    xs = [x for x in xs if x is not None]
    return statistics.median(xs) if xs else None


def fnum(s):
    try:
        return float(s)
    except (TypeError, ValueError):
        return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("results")
    ap.add_argument("--metric", default="mean_us", choices=["min_us", "mean_us", "us"])
    ap.add_argument("--ref", default=None)
    ap.add_argument("--csv", default=None)
    args = ap.parse_args()

    with open(args.results) as f:
        rows = [r for r in csv.DictReader(f)]
    rows = [r for r in rows if r.get("status") not in ("TIMEOUT", "PARSE_FAIL", "")]
    if not rows:
        sys.exit("no usable rows")

    # group -> arm -> list of per-repeat values
    data = collections.defaultdict(lambda: collections.defaultdict(list))
    meanv = collections.defaultdict(lambda: collections.defaultdict(list))
    cvs = collections.defaultdict(lambda: collections.defaultdict(list))
    meta = {}
    for r in rows:
        g, a = r["group"], r["arm"]
        v = fnum(r[args.metric])
        if v is not None:
            data[g][a].append(v)
        mv = fnum(r["mean_us"])
        if mv is not None:
            meanv[g][a].append(mv)
        cv = fnum(r["cv"])
        if cv is not None:
            cvs[g][a].append(cv)
        meta.setdefault(g, r)

    if args.ref:
        ref = args.ref
    else:
        c = collections.Counter(a for g in data for a in data[g])
        ref = c.most_common(1)[0][0]

    out = []
    print(f"metric={args.metric}  reference arm={ref}\n")
    hdr = f"{'group':<20} {'arm':<10} {'n':>2} {'med':>10} {'mean':>10} {'cv%':>6} {'delta%':>8}"
    print(hdr)
    print("-" * len(hdr))
    for g in sorted(data):
        base = med(data[g].get(ref, []))
        for a in sorted(data[g]):
            v = med(data[g][a])
            mv = med(meanv[g].get(a, []))
            cv = med(cvs[g].get(a, []))
            d = (v / base - 1.0) * 100 if (base and v) else None
            print(f"{g:<20} {a:<10} {len(data[g][a]):>2} {v:>10.1f} "
                  f"{(mv or 0):>10.1f} {(cv or 0)*100:>6.2f} "
                  f"{(f'{d:+.2f}' if d is not None else 'ref'):>8}")
            out.append({"group": g, "arm": a, "n": len(data[g][a]),
                        "median_" + args.metric: round(v, 2) if v else "",
                        "median_mean_us": round(mv, 2) if mv else "",
                        "median_cv": round(cv, 5) if cv is not None else "",
                        "delta_pct_vs_" + ref: round(d, 3) if d is not None else "",
                        "M": meta[g]["M"], "N": meta[g]["N"], "K": meta[g]["K"],
                        "dtype": meta[g]["dtype"],
                        "solution_index_used": meta[g].get("solution_index_used", "")})
        print()

    # overall spread of |delta| for arms that are *supposed* to be identical
    if args.csv:
        with open(args.csv, "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(out[0]))
            w.writeheader()
            w.writerows(out)
        print(f"wrote {args.csv}")


if __name__ == "__main__":
    main()
