#!/usr/bin/env python3
# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT
"""Usage: analyze_ab.py RESULTS.csv [--noise NOISE.csv] [--out SUMMARY.csv]

Summarises bench/gfx1201/policy_ab.sh output: per (shape, M) the median time of each arm, the
policy/default ratio, and whether the two arms produced the same row-0 bits.

With --noise, the same statistic is computed on a noise-floor run (arm A against a second copy of
arm A) and reported as the band inside which a ratio means nothing. Per
projects/hipblaslt/harness/PROFILING.md and this session's spec, a difference inside the floor is
not reported as a win or a regression.

Each ABBA cell contributes two "default" samples (orders 1 and 4) and two "B" samples (orders 2
and 3); the per-(shape,M) statistic is the median over all reps and both positions, so a monotone
drift during a cell biases the two arms equally.
"""
import argparse
import collections
import csv
import statistics
import sys


def load(path, col="us"):
    """Load a policy_ab.sh or arm_ab.sh results CSV.

    arm_ab.sh names its arms freely and adds a burst_us column; policy_ab.sh always calls arm A
    "default". Treat the first arm name seen as A and anything else as B, so both schemas load.
    """
    out = collections.defaultdict(lambda: collections.defaultdict(list))
    hashes = collections.defaultdict(lambda: collections.defaultdict(set))
    sols = collections.defaultdict(lambda: collections.defaultdict(set))
    first_arm = None
    with open(path) as f:
        for r in csv.DictReader(f):
            if not r.get(col):
                continue
            key = (r["shape"], int(r["m"]))
            if first_arm is None:
                first_arm = r["arm"]
            arm = "default" if r["arm"] == first_arm else "B"
            out[key][arm].append(float(r[col]))
            if r["row0_hash"]:
                hashes[key][arm].add(r["row0_hash"])
            if r["solution_index"]:
                sols[key][arm].add(r["solution_index"])
    return out, hashes, sols


def ratios(data):
    res = {}
    for key, arms in data.items():
        if "default" in arms and "B" in arms and arms["default"] and arms["B"]:
            res[key] = statistics.median(arms["B"]) / statistics.median(arms["default"])
    return res


def geomean(xs):
    if not xs:
        return float("nan")
    import math
    return math.exp(sum(math.log(x) for x in xs) / len(xs))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("results")
    ap.add_argument("--noise")
    ap.add_argument("--out")
    ap.add_argument("--col", default="us",
                    help="us (per-call latency, host overhead included) or burst_us "
                         "(back-to-back launches, host overhead amortised)")
    args = ap.parse_args()

    data, hashes, sols = load(args.results, args.col)
    rat = ratios(data)

    # The noise floor is strongly M-dependent on this box (small-M GEMMs are launch-bound and
    # this WSL instance cannot pin clocks -- notes/baseline-gfx1201.md), so a single global band
    # would be set by the noisiest small-M cell and would hide every real effect at large M.
    # Use a per-M band, falling back to the global one for an M the noise run did not cover.
    band_by_m = {}
    band = 0.0
    if args.noise:
        ndata, _, _ = load(args.noise, args.col)
        nrat = ratios(ndata)
        if nrat:
            vals = sorted(nrat.values())
            band = max(abs(min(vals) - 1), abs(max(vals) - 1))
            per_m = collections.defaultdict(list)
            for (_s, m), r in nrat.items():
                per_m[m].append(r)
            for m, v in per_m.items():
                band_by_m[m] = max(abs(min(v) - 1), abs(max(v) - 1))
            print(f"== noise floor (arm A against a second copy of arm A, {len(vals)} cells) ==")
            print(f"  global: ratio {min(vals):.4f} .. {max(vals):.4f}  "
                  f"median {statistics.median(vals):.4f}  geomean {geomean(vals):.4f}")
            print("  per-M band (|ratio-1| at or below this is inside the floor):")
            for m in sorted(band_by_m):
                print(f"    M={m:<6} n={len(per_m[m])}  band=+-{band_by_m[m]*100:.1f}%")
            print()

    print(f"== arm B vs arm A, per (shape, M)  [metric: {args.col}] ==")
    print(f"{'shape':<20} {'M':>6} {'default_us':>11} {'policy_us':>10} {'ratio':>7} "
            f"{'verdict':<10} {'bits':<10} sols(default->policy)")
    rows = []
    for key in sorted(rat, key=lambda k: (k[0], k[1])):
        shape, m = key
        d = statistics.median(data[key]["default"])
        b = statistics.median(data[key]["B"])
        r = rat[key]
        cell_band = band_by_m.get(m, band)
        if cell_band and abs(r - 1) <= cell_band:
            verdict = "in-floor"
        elif r > 1:
            verdict = f"+{(r-1)*100:.1f}% cost"
        else:
            verdict = f"-{(1-r)*100:.1f}% gain"
        hd, hb = hashes[key]["default"], hashes[key]["B"]
        bits = "same" if (hd and hd == hb) else ("differ" if hd and hb else "?")
        sd = ",".join(sorted(sols[key]["default"]))
        sb = ",".join(sorted(sols[key]["B"]))
        print(f"{shape:<20} {m:>6} {d:>11.2f} {b:>10.2f} {r:>7.3f} {verdict:<10} {bits:<10} {sd}->{sb}")
        rows.append({"shape": shape, "m": m, "default_us": round(d, 3), "policy_us": round(b, 3),
                     "ratio": round(r, 4), "verdict": verdict, "bits": bits,
                     "default_solution": sd, "policy_solution": sb})

    print("\n== cost distribution (policy_us / default_us; >1 means the policy is slower) ==")
    allr = list(rat.values())
    print(f"  all cells:      n={len(allr)}  geomean={geomean(allr):.3f}  "
          f"median={statistics.median(allr):.3f}  worst={max(allr):.3f}  best={min(allr):.3f}")
    by_m = collections.defaultdict(list)
    for (shape, m), r in rat.items():
        by_m[m].append(r)
    for m in sorted(by_m):
        v = by_m[m]
        print(f"  M={m:<6}        n={len(v):<3} geomean={geomean(v):.3f}  "
              f"median={statistics.median(v):.3f}  worst={max(v):.3f}")

    nonm1 = [r for (s, m), r in rat.items() if m > 1]
    if nonm1:
        print(f"  all M>1:        n={len(nonm1)}  geomean={geomean(nonm1):.3f}  "
              f"worst={max(nonm1):.3f}")

    if args.out:
        with open(args.out, "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
            w.writeheader()
            w.writerows(rows)
        print(f"\nwrote {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
