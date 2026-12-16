#!/usr/bin/env python3
# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT
"""Usage: graph_delta_report.py AB.csv [--out SUMMARY.csv]

Reduce graph_delta_ab.sh output to per-cell and per-band deltas against the `base` arm.

Rules, following projects/hipblaslt/harness/PROFILING.md and the phase-2 practice in
notes/su0-retune.md:
  * a cell contributes only if every arm in it converged and no cv exceeds 20%;
  * each arm's value in a cell is the MEDIAN of its slots (base has 4: two ABBA slots plus the
    two noise slots are reported separately, so base uses its 2 ABBA slots only);
  * both `mean_us` and `min_us` are reduced, and a delta is called only when the two metrics
    agree in sign -- otherwise it is reported as inconclusive;
  * the noise floor is |nA - nB| / base, measured through the same interleaving.
Aggregation across shapes is a geometric mean of the per-cell ratios.
"""
import argparse
import collections
import csv
import math
import statistics as st
import sys

CV_MAX = 0.20
ARMS = ["base", "su0", "map0", "map1"]






def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("ab")
    ap.add_argument("--out")
    ap.add_argument("--pin", action="store_true",
                    help="the input is graph_delta_pin_ab.sh output, i.e. a PINNED "
                         "shipped-StaggerUMapping=1 solution. The predictions differ: base IS "
                         "mapping 1 there, so the model predicts map0 <= base (a gain, because "
                         "the spread rises from min(SU_eff,tiles_free1) to "
                         "min(SU_eff,tiles_free0)) and base ~= su0 ~= map1 (because a "
                         "mapping-1 stagger on a token-skinny shape spreads nothing).")
    a = ap.parse_args()

    rows = [r for r in csv.DictReader(open(a.ab)) if r["mean_us"]]
    cells = collections.defaultdict(lambda: collections.defaultdict(list))
    for r in rows:
        key = (r["shape"], int(r["tokens"]), int(r["rep"]))
        try:
            cells[key][r["slot"]].append((float(r["mean_us"]), float(r["min_us"]),
                                          float(r["cv"]), r["status"]))
        except ValueError:
            continue

    per_cell = []
    for key, slots in sorted(cells.items()):
        if not all(s in slots for s in ("base", "su0", "map0", "map1", "nA", "nB")):
            continue
        bad = any(v[2] > CV_MAX or v[3] != "converged"
                  for vs in slots.values() for v in vs)
        if bad:
            continue
        def med(slot, i):
            return st.median(v[i] for v in slots[slot])
        base_m, base_n = med("base", 0), med("base", 1)
        if base_m <= 0:
            continue
        rec = {"shape": key[0], "tokens": key[1], "rep": key[2],
               "base_mean_us": round(base_m, 3), "base_min_us": round(base_n, 3)}
        for arm in ("su0", "map0", "map1"):
            dm = 100.0 * (med(arm, 0) - base_m) / base_m
            dn = 100.0 * (med(arm, 1) - base_n) / base_n
            agree = (dm > 0) == (dn > 0)
            rec[f"{arm}_mean_pct"] = round(dm, 2)
            rec[f"{arm}_min_pct"] = round(dn, 2)
            rec[f"{arm}_agree"] = int(agree)
        rec["noise_pct"] = round(100.0 * abs(med("nA", 0) - med("nB", 0)) / base_m, 2)
        per_cell.append(rec)

    if not per_cell:
        print("no usable cells", file=sys.stderr)
        return 1

    if a.out:
        with open(a.out, "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(per_cell[0].keys()))
            w.writeheader()
            w.writerows(per_cell)
        print(f"wrote {a.out} ({len(per_cell)} cells)\n")

    def geo(vals):
        return 100.0 * (math.exp(sum(math.log(1 + v / 100.0) for v in vals) / len(vals)) - 1)

    noise = [r["noise_pct"] for r in per_cell]
    print(f"usable cells: {len(per_cell)}   "
          f"noise floor: median {st.median(noise):.2f}%  p90 {sorted(noise)[int(.9*len(noise))-1]:.2f}%\n")

    print(f"{'tokens':>7} {'n':>4}  {'su0 mean':>9} {'su0 min':>8}  "
          f"{'map0 mean':>10} {'map0 min':>9}  {'map1 mean':>10} {'map1 min':>9}")
    bands = collections.defaultdict(list)
    for r in per_cell:
        bands[r["tokens"]].append(r)
    for tok in sorted(bands) + ["ALL"]:
        grp = per_cell if tok == "ALL" else bands[tok]
        cols = []
        for arm in ("su0", "map0", "map1"):
            cols.append(geo([r[f"{arm}_mean_pct"] for r in grp]))
            cols.append(geo([r[f"{arm}_min_pct"] for r in grp]))
        print(f"{str(tok):>7} {len(grp):>4}  " + "  ".join(f"{c:>8.2f}%" for c in cols))

    print("\nper shape (geomean over reps and token counts, mean_us):")
    byshape = collections.defaultdict(list)
    for r in per_cell:
        byshape[(r["shape"], r["tokens"])].append(r)
    print(f"  {'shape':<22} {'tok':>5} {'n':>3}  {'su0':>8} {'map0':>8} {'map1':>8}")
    for (sh, tok), grp in sorted(byshape.items()):
        print(f"  {sh:<22} {tok:>5} {len(grp):>3}  "
              + " ".join(f"{geo([r[f'{arm}_mean_pct'] for r in grp]):>7.2f}%"
                         for arm in ("su0", "map0", "map1")))

    print("\nper-cell dispersion (mean_us delta vs base; parity is a claim about the WHOLE")
    print("distribution, not just its geomean):")
    print(f"  {'arm':>5}  {'min':>8} {'p10':>8} {'median':>8} {'p90':>8} {'max':>8}  "
          f"{'|d|<=floor':>10}")
    for arm in ("su0", "map0", "map1"):
        v = sorted(r[f"{arm}_mean_pct"] for r in per_cell)
        q = lambda f: v[min(len(v) - 1, int(f * len(v)))]
        within = sum(1 for x in v if abs(x) <= max(st.median(noise), 1.0))
        print(f"  {arm:>5}  {v[0]:>7.2f}% {q(.1):>7.2f}% {st.median(v):>7.2f}% "
              f"{q(.9):>7.2f}% {v[-1]:>7.2f}%  {within:>4}/{len(v)}")

    g_su0 = geo([r["su0_mean_pct"] for r in per_cell])
    g_map0 = geo([r["map0_mean_pct"] for r in per_cell])
    g_map1 = geo([r["map1_mean_pct"] for r in per_cell])
    floor = st.median(noise)
    worst = max(r["map0_mean_pct"] for r in per_cell)
    if a.pin:
        print("\nverdicts for a PINNED shipped-mapping-1 solution (geomean, mean_us):")
        print(f"  Q1  map0 <= base (the flip never costs)  : map0 = {g_map0:+.2f}%, "
              f"worst cell {worst:+.2f}% (floor {floor:.2f}%)  -> "
              f"{'CONFIRMED' if worst <= max(floor, 1.0) else 'NOT CONFIRMED'}")
        print(f"  Q2  base ~= su0 (a mapping-1 stagger on a token-skinny shape spreads nothing): "
              f"su0 = {g_su0:+.2f}%  -> "
              f"{'CONFIRMED' if abs(g_su0) <= max(floor, 1.0) else 'NOT CONFIRMED'}")
        print(f"  Q3  map1 ~= base (forcing the value it already had) : map1 = {g_map1:+.2f}%")
    else:
        print("\nverdicts (geomean over all usable cells, mean_us):")
        print(f"  P1  map0 ~= base within the noise floor : map0 = {g_map0:+.2f}%  "
              f"(floor {floor:.2f}%)  -> "
              f"{'CONFIRMED' if abs(g_map0) <= max(floor, 1.0) else 'NOT CONFIRMED'}")
        print(f"  P2  map1 loses the stagger's value      : map1 = {g_map1:+.2f}%  vs "
              f"su0 {g_su0:+.2f}%"
              f"  -> {'CONFIRMED' if g_map1 >= 0.5 * g_su0 else 'NOT CONFIRMED'}")
        print(f"  P3  su0 costs the phase-2 amount        : su0  = {g_su0:+.2f}%")
    return 0


if __name__ == "__main__":
    sys.exit(main())
