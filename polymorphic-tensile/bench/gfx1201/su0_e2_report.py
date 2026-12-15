#!/usr/bin/env python3
"""Per-class and per-stratum report for the E2 library-wide StaggerU on/off A/B.

Usage:
  su0_e2_report.py RESULTS.csv [--metric mean_us] [--noise 1.0] [--out-prefix PREFIX]

Each `group` in RESULTS.csv is one shape with a `base` arm (stagger as shipped) and a `su0` arm
(TENSILE_DISABLE_STAGGERU=1). The per-shape delta is

    delta% = 100 * (median su0 / median base - 1)      negative = su0 is FASTER

Shapes are then rolled up by the benchset's own strata columns. `--noise` is the measured
identical-arm noise floor in percent (notes/su0-retune.md: 0.68% on mean_us); a shape is called
a regression or a win only outside that band, and the report always prints the fraction inside
it so "mostly noise" cannot be dressed up as a result.

The headline number is the geometric mean of the per-shape ratios, which is the right average for
a set of speedup ratios (an arithmetic mean over ratios would let one 3x outlier outvote a hundred
1.01x shapes). Worst-case and best-case shapes are printed alongside, because a geomean near 1.0
can hide a bimodal distribution and the whole point of the exercise is to know whether any shape
regresses badly.
"""
import argparse
import collections
import csv
import math
import statistics
import sys


def fnum(s):
    try:
        v = float(s)
        return v if v > 0 else None
    except (TypeError, ValueError):
        return None


def geomean(xs):
    xs = [x for x in xs if x and x > 0]
    return math.exp(sum(math.log(x) for x in xs) / len(xs)) if xs else float("nan")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("results")
    ap.add_argument("--metric", default="mean_us")
    ap.add_argument("--noise", type=float, default=1.0,
                    help="identical-arm noise floor, percent")
    ap.add_argument("--out-prefix", default=None)
    ap.add_argument("--max-cv", type=float, default=0.20,
                    help="drop individual runs whose within-run coefficient of variation "
                         "exceeds this (default 0.20); a stalled run can report a cv of "
                         "several hundred percent and would otherwise dominate a median")
    ap.add_argument("--min-reps", type=int, default=2,
                    help="require at least this many surviving runs per arm")
    ap.add_argument("--small-us", type=float, default=50.0,
                    help="shapes whose base time is under this are launch-overhead dominated "
                         "on this box and are reported separately")
    args = ap.parse_args()

    raw = [r for r in csv.DictReader(open(args.results))
           if r.get("status") not in ("TIMEOUT", "PARSE_FAIL", "")]
    rows, dropped_cv = [], 0
    for r in raw:
        cv = fnum(r.get("cv")) if r.get("cv") not in (None, "") else 0.0
        if cv is not None and cv > args.max_cv:
            dropped_cv += 1
            continue
        rows.append(r)
    by = collections.defaultdict(lambda: collections.defaultdict(list))
    meta = {}
    for r in rows:
        v = fnum(r[args.metric])
        if v is not None:
            by[r["group"]][r["arm"]].append(v)
        meta.setdefault(r["group"], r)

    shapes, dropped_reps = [], 0
    for g, arms in by.items():
        if "base" not in arms or "su0" not in arms:
            dropped_reps += 1
            continue
        if min(len(arms["base"]), len(arms["su0"])) < args.min_reps:
            dropped_reps += 1
            continue
        b, s = statistics.median(arms["base"]), statistics.median(arms["su0"])
        if not b or not s:
            continue
        m = meta[g]
        shapes.append({
            "group": g, "ratio": s / b, "delta_pct": 100 * (s / b - 1),
            "base_us": round(b, 3), "su0_us": round(s, 3),
            "n_base": len(arms["base"]), "n_su0": len(arms["su0"]),
            "M": m["M"], "N": m["N"], "K": m["K"], "dtype": m["dtype"],
            "transpose": m["transA"] + m["transB"], "MT": m.get("MT", ""),
            "effective_SU": m.get("effective_SU", ""), "origami_SU": m.get("origami_SU", ""),
            "stratum": m.get("stratum", ""),
        })
    if not shapes:
        sys.exit("no complete base/su0 pairs found")

    nz = args.noise
    reg = [s for s in shapes if s["delta_pct"] > nz]
    win = [s for s in shapes if s["delta_pct"] < -nz]
    flat = [s for s in shapes if abs(s["delta_pct"]) <= nz]

    print(f"E2: StaggerU on (base) vs off (su0), metric={args.metric}, "
          f"noise floor +-{nz}%\n")
    print(f"quality filter: dropped {dropped_cv}/{len(raw)} runs with cv > {args.max_cv:.0%}, "
          f"then {dropped_reps} shapes with fewer than {args.min_reps} surviving runs per arm")
    small = [s for s in shapes if s["base_us"] < args.small_us]
    if small:
        print(f"note: {len(small)}/{len(shapes)} shapes run in under {args.small_us:.0f} us and "
              f"are launch-overhead dominated on this box; see the split at the end")
    print(f"\nshapes with both arms: {len(shapes)}")
    print(f"  geomean su0/base   : {geomean([s['ratio'] for s in shapes]):.4f}  "
          f"({100*(geomean([s['ratio'] for s in shapes])-1):+.2f}%)")
    print(f"  median delta       : {statistics.median(s['delta_pct'] for s in shapes):+.2f}%")
    print(f"  inside noise band  : {len(flat)} ({100*len(flat)/len(shapes):.1f}%)")
    print(f"  su0 FASTER (> {nz}%): {len(win)} ({100*len(win)/len(shapes):.1f}%)")
    print(f"  su0 SLOWER (> {nz}%): {len(reg)} ({100*len(reg)/len(shapes):.1f}%)")
    if reg:
        w = max(reg, key=lambda s: s["delta_pct"])
        print(f"  worst regression   : {w['delta_pct']:+.2f}%  "
              f"{w['dtype']} {w['transpose']} M{w['M']} N{w['N']} K{w['K']} MT{w['MT']}")
    if win:
        b = min(win, key=lambda s: s["delta_pct"])
        print(f"  best win           : {b['delta_pct']:+.2f}%  "
              f"{b['dtype']} {b['transpose']} M{b['M']} N{b['N']} K{b['K']} MT{b['MT']}")

    # --- reproducibility: is the per-shape delta a measurement or a coin flip? ---------
    # The noise floor is measured on big shapes, and does not transfer to a set full of
    # 15-30 us ones. Split the repeats and ask whether a shape's delta reproduces. This
    # governs how the per-shape numbers above may be read, so it is printed, not optional.
    split = collections.defaultdict(dict)
    for r in rows:
        v = fnum(r[args.metric])
        if v is not None:
            split[r["group"]].setdefault((r["arm"], r["repeat"]), v)
    halves, deltas = [], []
    for g, v in split.items():
        if all(k in v for k in (("base", "0"), ("su0", "0"), ("base", "1"), ("su0", "1"))):
            a = 100 * (v[("su0", "0")] / v[("base", "0")] - 1)
            b = 100 * (v[("su0", "1")] / v[("base", "1")] - 1)
            halves.append((a - b) / 2)
            deltas.append((g, a, b))
    if len(halves) > 2:
        per_sd = statistics.pstdev(halves)
        agg_sd = per_sd / math.sqrt(len(halves))
        g_all = geomean([s["ratio"] for s in shapes])
        gpct = 100 * (g_all - 1)
        rr = sum(1 for _, a, b in deltas if a > nz and b > nz)
        rw = sum(1 for _, a, b in deltas if a < -nz and b < -nz)
        both = [(a, b) for _, a, b in deltas if abs(a) > nz and abs(b) > nz]
        agree = sum(1 for a, b in both if (a > 0) == (b > 0))
        print(f"\n## reproducibility ({len(deltas)} shapes measured in both repeats)")
        print(f"  per-shape delta noise (sd of half-difference between repeats): {per_sd:.2f}%")
        print(f"  -> the {nz}% floor from the big-shape noise pairs does NOT apply per shape here")
        print(f"  -> aggregate geomean {gpct:+.2f}% +- {agg_sd:.2f}% (sd/sqrt n): "
              f"{'inside' if abs(gpct) < 2*agg_sd else 'OUTSIDE'} 2 sigma")
        print(f"  reproducible regressions (both repeats > +{nz}%): {rr}")
        print(f"  reproducible wins        (both repeats < -{nz}%): {rw}")
        print(f"  sign agreement where both repeats clear {nz}%: {agree}/{len(both)}"
              f" ({100*agree/max(len(both),1):.0f}%, chance is 50%)")

    def rollup(title, keyfn):
        print(f"\n## by {title}")
        print(f"{title:<22} {'n':>4} {'geomean%':>9} {'median%':>8} "
              f"{'flat':>5} {'win':>5} {'reg':>5} {'worst%':>8}")
        buckets = collections.defaultdict(list)
        for s in shapes:
            buckets[keyfn(s)].append(s)
        out = []
        for k in sorted(buckets, key=lambda k: -len(buckets[k])):
            ss = buckets[k]
            g = 100 * (geomean([x["ratio"] for x in ss]) - 1)
            md = statistics.median(x["delta_pct"] for x in ss)
            f_ = sum(1 for x in ss if abs(x["delta_pct"]) <= nz)
            w_ = sum(1 for x in ss if x["delta_pct"] < -nz)
            r_ = sum(1 for x in ss if x["delta_pct"] > nz)
            wo = max(x["delta_pct"] for x in ss)
            print(f"{str(k):<22} {len(ss):>4} {g:>+9.2f} {md:>+8.2f} "
                  f"{f_:>5} {w_:>5} {r_:>5} {wo:>+8.2f}")
            out.append({title: k, "n": len(ss), "geomean_pct": round(g, 3),
                        "median_pct": round(md, 3), "flat": f_, "win": w_, "reg": r_,
                        "worst_pct": round(wo, 3)})
        return out

    # The analytical classes the plan is built on. Class 0 (stagger clamped to nothing) is
    # excluded from the benchset by construction, so the live split here is Class 1
    # (origami refuses: its rule fires iff numMT_K > 64) vs Class 2/3 (origami wants a stagger).
    def cls(s):
        try:
            du = int(s["MT"].split("x")[2])
            nk = int(s["K"]) // du
        except (ValueError, IndexError):
            return "unknown"
        return "class1_origami_refuses(numMT_K>64)" if nk > 64 else "class2/3_origami_staggers"

    rollups = {
        "class": rollup("class", cls),
        "dtype": rollup("dtype", lambda s: s["dtype"]),
        "transpose": rollup("transpose", lambda s: s["transpose"]),
        "effective_SU": rollup("effective_SU", lambda s: s["effective_SU"]),
        "size_class": rollup("size_class", lambda s: (
            f"under_{args.small_us:.0f}us_overhead_bound" if s["base_us"] < args.small_us
            else "over_1ms" if s["base_us"] >= 1000 else "mid")),
        "numMT_K_bucket": rollup("numMT_K_bucket", lambda s: (
            "unknown" if "x" not in s["MT"] else
            next(b for lo, b in ((16, "<=16"), (32, "<=32"), (64, "<=64"),
                                 (128, "<=128"), (10**9, ">128"))
                 if int(s["K"]) // int(s["MT"].split("x")[2]) <= lo))),
    }

    if args.out_prefix:
        with open(args.out_prefix + "_shapes.csv", "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(shapes[0]))
            w.writeheader()
            for s in sorted(shapes, key=lambda x: -x["delta_pct"]):
                s = dict(s)
                s["ratio"] = round(s["ratio"], 5)
                s["delta_pct"] = round(s["delta_pct"], 3)
                w.writerow(s)
        for name, data in rollups.items():
            if not data:
                continue
            with open(f"{args.out_prefix}_by_{name}.csv", "w", newline="") as f:
                w = csv.DictWriter(f, fieldnames=list(data[0]))
                w.writeheader()
                w.writerows(data)
        print(f"\nwrote {args.out_prefix}_shapes.csv and per-rollup CSVs")


if __name__ == "__main__":
    main()
