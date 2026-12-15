#!/usr/bin/env python3
# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT
"""Usage: report_policy.py --data DIR [--col us] [--out-csv SUMMARY.csv]

Turns this session's A/B CSVs into the markdown that goes in notes/batch-invariance.md section 6,
so the note's numbers are generated from the data rather than transcribed.

Reads, from DIR (default ~/pt-data/batch-invariance):
  ab_noise.csv, ab_noise2.csv  noise floor (arm A against a second copy of arm A)
  ab_policy.csv                shipped default   vs  uniform summation order + class filter
  ab_uso.csv                   same pinned solution, uniform summation order off vs on
  ab_pin.csv                   shipped default   vs  one pinned solution per (N,K)
  policy_table.csv             what the policy filter lands on, and the end-to-end row hashes

Every ratio is reported against the per-M noise band, and a ratio inside the band is printed as
"in-floor" rather than as a win or a regression.
"""
import argparse
import collections
import csv
import math
import os
import statistics
import sys


def geomean(xs):
    xs = [x for x in xs if x and x > 0]
    return math.exp(sum(math.log(x) for x in xs) / len(xs)) if xs else float("nan")


def load_ratios(path, col):
    """-> {(shape, M): ratio_B_over_A}, plus the arm names and the per-arm row-0 hashes."""
    times = collections.defaultdict(lambda: collections.defaultdict(list))
    hashes = collections.defaultdict(lambda: collections.defaultdict(set))
    sols = collections.defaultdict(lambda: collections.defaultdict(set))
    names = []
    with open(path) as f:
        for r in csv.DictReader(f):
            if not r.get(col):
                continue
            if r["arm"] not in names:
                names.append(r["arm"])
            key = (r["shape"], int(r["m"]))
            times[key][r["arm"]].append(float(r[col]))
            if r.get("row0_hash"):
                hashes[key][r["arm"]].add(r["row0_hash"])
            if r.get("solution_index"):
                sols[key][r["arm"]].add(r["solution_index"])
    if len(names) < 2:
        return {}, names, hashes, sols
    a, b = names[0], names[1]
    rat = {k: statistics.median(v[b]) / statistics.median(v[a])
           for k, v in times.items() if v.get(a) and v.get(b)}
    return rat, [a, b], hashes, sols


def bands(noise_paths, col):
    vals = collections.defaultdict(list)
    for p in noise_paths:
        if not os.path.exists(p):
            continue
        rat, _, _, _ = load_ratios(p, col)
        for (_s, m), r in rat.items():
            vals[m].append(r)
    return {m: max(abs(min(v) - 1), abs(max(v) - 1)) for m, v in vals.items()}, vals


def bucket_table(rat, band, title):
    by_m = collections.defaultdict(list)
    for (_s, m), r in rat.items():
        by_m[m].append(r)
    out = [f"| M | n | geomean | median | worst | noise band |",
           "|---:|---:|---:|---:|---:|---:|"]
    for m in sorted(by_m):
        v = by_m[m]
        bd = band.get(m)
        out.append(f"| {m} | {len(v)} | {geomean(v):.3f} | {statistics.median(v):.3f} | "
                   f"{max(v):.3f} | {'+-%.1f%%' % (bd * 100) if bd else 'n/a'} |")
    allv = list(rat.values())
    out.append(f"| **all** | {len(allv)} | **{geomean(allv):.3f}** | "
               f"{statistics.median(allv):.3f} | {max(allv):.3f} | |")
    return f"**{title}**\n\n" + "\n".join(out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default=os.path.expanduser("~/pt-data/batch-invariance"))
    ap.add_argument("--col", default="us")
    ap.add_argument("--out-csv")
    args = ap.parse_args()
    D = args.data

    band, raw = bands([f"{D}/ab_noise.csv", f"{D}/ab_noise2.csv"], args.col)
    print("### Noise floor\n")
    print("Arm A against a second copy of arm A, same ABBA machinery, "
          f"{sum(len(v) for v in raw.values())} cells. "
          "A ratio inside the band for its M is not reported as a win or a regression.\n")
    print("| M | " + " | ".join(str(m) for m in sorted(raw)) + " |")
    print("|---|" + "---|" * len(raw))
    print("| band | " + " | ".join(f"±{band[m]*100:.1f}%" for m in sorted(raw)) + " |")
    print("| cells | " + " | ".join(str(len(raw[m])) for m in sorted(raw)) + " |")

    rows = []
    for fn, title in [
        ("ab_policy.csv", "Policy (uniform summation order + invariant-class filter) vs the shipped default"),
        ("ab_uso.csv", "Uniform summation order alone: the SAME pinned solution, mode off vs on"),
        ("ab_pin.csv", "One pinned solution per (N,K), StaggerU as shipped, vs the shipped default"),
    ]:
        p = f"{D}/{fn}"
        if not os.path.exists(p):
            print(f"\n_(missing: {fn})_")
            continue
        rat, names, hashes, sols = load_ratios(p, args.col)
        if not rat:
            print(f"\n_(no complete cells yet in {fn})_")
            continue
        print(f"\n### {title}\n")
        print(f"Arms: A = `{names[0]}`, B = `{names[1]}`; "
              f"ratio = B/A, so >1 means B is slower. Metric: `{args.col}`.\n")
        print(bucket_table(rat, band, f"{names[1]} / {names[0]}"))
        # Where did the two arms select different solutions?
        diff = sorted({(s, m) for (s, m) in rat
                       if sols[(s, m)].get(names[0]) != sols[(s, m)].get(names[1])})
        if diff:
            ms = sorted({m for _s, m in diff})
            print(f"\nThe two arms selected a different solution in {len(diff)} of {len(rat)} "
                  f"cells, at M ∈ {{{', '.join(str(m) for m in ms)}}}.")
        else:
            print(f"\nThe two arms selected the identical solution in every cell, so the whole "
                  f"difference is the mode, not the pick.")
        for (s, m), r in rat.items():
            rows.append({"source": fn, "shape": s, "m": m, "ratio": round(r, 4),
                         "band": round(band.get(m, 0), 4),
                         "in_floor": abs(r - 1) <= band.get(m, 0)})

    # End-to-end invariance of the policy's picks
    pt = f"{D}/policy_table.csv"
    if os.path.exists(pt):
        per = collections.defaultdict(lambda: collections.defaultdict(dict))
        with open(pt) as f:
            for r in csv.DictReader(f):
                if r.get("row_hash"):
                    per[r["arm"]][(r["shape"], int(r["row"]))][int(r["m"])] = r["row_hash"]
        print("\n### End-to-end invariance of the policy's picks\n")
        print("| arm | (shape,row) series checked | invariant over M | not invariant |")
        print("|---|---:|---:|---:|")
        for arm in sorted(per):
            ok = bad = 0
            for _key, hm in per[arm].items():
                if len(hm) < 2:
                    continue
                if len(set(hm.values())) == 1:
                    ok += 1
                else:
                    bad += 1
            print(f"| {arm} | {ok + bad} | {ok} | {bad} |")

    if args.out_csv and rows:
        with open(args.out_csv, "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
            w.writeheader()
            w.writerows(rows)
        print(f"\n_wrote {args.out_csv}_")
    return 0


if __name__ == "__main__":
    sys.exit(main())
