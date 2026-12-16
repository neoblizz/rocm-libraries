#!/usr/bin/env python3
# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT
"""
Usage: analyze_uso_fp8_perf.py CSV [--mode ab|policy] [--out SUMMARY_CSV] [--max-noise PCT]

Analyses the output of uso_fp8_perf_ab.sh (`ab`) and uso_policy_ab.sh (`policy`).

Both schemas carry per-tensor types, so results are reported per dtype combination as well as
per token count -- the point of the fp8 round is that the strata differ.

`ab` cells hold    A1 off, B1 on, B2 on, A2 off, N1 off, N2 off.
`policy` cells hold OFF1, ON1, POL1, POL2, ON2, OFF2, N1, N2.

In both, the arms are interleaved so each sits symmetrically about the cell midpoint and
monotonic drift cancels, and N1/N2 are two extra same-arm runs whose spread is that cell's
MEASURED noise floor. Cells noisier than --max-noise, and runs the adaptive timer did not
report as converged, are dropped rather than averaged in. A delta smaller than the floor is
not a result.

Deltas are reported as geometric means of the per-cell ratios. Positive = slower than OFF.
"""

import argparse
import csv
import math
import statistics
from collections import defaultdict

AB_ARMS = {"A1", "A2", "B1", "B2", "N1", "N2"}
POLICY_ARMS = {"OFF1", "OFF2", "ON1", "ON2", "POL1", "POL2", "N1", "N2"}


def geomean_pct(deltas):
    return (math.exp(sum(math.log(1 + d / 100.0) for d in deltas) / len(deltas)) - 1) * 100.0


def load(path, mode, max_noise):
    cells = defaultdict(dict)
    decisions = {}
    bad_status = 0
    with open(path) as fh:
        for row in csv.DictReader(fh):
            if not row.get("us"):
                continue
            if row.get("status") and row["status"] not in ("converged", "stable"):
                bad_status += 1
                continue
            types = f"{row['a_type']}/{row['b_type']}->{row['d_type']}"
            try:
                key = (types, row["shape"], int(row["tokens"]), int(row["rep"]))
                cells[key][row["arm"]] = float(row["us"])
            except ValueError:
                continue
            if mode == "policy" and row.get("policy_decision"):
                decisions[key[:3]] = row["policy_decision"]

    need = AB_ARMS if mode == "ab" else POLICY_ARMS
    per_cell, dropped = [], 0
    for key, arms in sorted(cells.items()):
        if not need <= arms.keys():
            dropped += 1
            continue
        noise = abs(arms["N1"] - arms["N2"]) / ((arms["N1"] + arms["N2"]) / 2.0) * 100.0
        if noise > max_noise:
            dropped += 1
            continue
        types, shape, tokens, rep = key
        c = dict(types=types, shape=shape, tokens=tokens, rep=rep, noise=noise)
        if mode == "ab":
            off = (arms["A1"] + arms["A2"]) / 2.0
            on = (arms["B1"] + arms["B2"]) / 2.0
            c.update(off_us=off, on_us=on, delta_on=(on / off - 1.0) * 100.0)
        else:
            off = (arms["OFF1"] + arms["OFF2"]) / 2.0
            on = (arms["ON1"] + arms["ON2"]) / 2.0
            pol = (arms["POL1"] + arms["POL2"]) / 2.0
            c.update(off_us=off, on_us=on, pol_us=pol,
                     delta_on=(on / off - 1.0) * 100.0,
                     delta_pol=(pol / off - 1.0) * 100.0,
                     decision=decisions.get(key[:3], "?"))
        per_cell.append(c)
    return per_cell, dropped, bad_status


def report(per_cell, mode, max_noise, dropped, bad_status):
    print(f"usable cells: {len(per_cell)}   dropped (incomplete or noise > {max_noise}%): "
          f"{dropped}   runs dropped for non-convergence: {bad_status}")
    if not per_cell:
        return
    print(f"median measured noise floor (same-arm pair): "
          f"{statistics.median(c['noise'] for c in per_cell):.2f}%")
    print()

    fields = [("delta_on", "USO on vs off")]
    if mode == "policy":
        fields.append(("delta_pol", "policy vs off"))

    for field, label in fields:
        print(f"=== {label} (positive = slower) ===")
        print(f"{'dtype':<22} {'tokens':>7} {'n':>4} {'geomean':>9} {'median':>8} "
              f"{'worst':>8} {'best':>8}")
        by = defaultdict(list)
        for c in per_cell:
            by[(c["types"], c["tokens"])].append(c[field])
        for (types, tok) in sorted(by):
            ds = by[(types, tok)]
            print(f"{types:<22} {tok:>7} {len(ds):>4} {geomean_pct(ds):>8.2f}% "
                  f"{statistics.median(ds):>7.2f}% {max(ds):>7.2f}% {min(ds):>7.2f}%")
        # per-dtype roll-up, then overall
        bydt = defaultdict(list)
        for c in per_cell:
            bydt[c["types"]].append(c[field])
        print()
        for types in sorted(bydt):
            ds = bydt[types]
            print(f"{types:<22} {'ALL':>7} {len(ds):>4} {geomean_pct(ds):>8.2f}% "
                  f"{statistics.median(ds):>7.2f}% {max(ds):>7.2f}% {min(ds):>7.2f}%")
        alld = [c[field] for c in per_cell]
        print(f"{'OVERALL':<22} {'ALL':>7} {len(alld):>4} {geomean_pct(alld):>8.2f}% "
              f"{statistics.median(alld):>7.2f}% {max(alld):>7.2f}% {min(alld):>7.2f}%")
        print()

    if mode == "policy":
        print("=== what the policy bought ===")
        on_all = geomean_pct([c["delta_on"] for c in per_cell])
        pol_all = geomean_pct([c["delta_pol"] for c in per_cell])
        print(f"always-on costs {on_all:+.2f}% geomean; the policy costs {pol_all:+.2f}% geomean, "
              f"i.e. it recovers {on_all - pol_all:+.2f} points.")
        byd = defaultdict(list)
        for c in per_cell:
            byd[c["decision"]].append(c)
        for dec in sorted(byd):
            cs = byd[dec]
            print(f"  cells where the policy said {dec:<3}: n={len(cs):<4} "
                  f"always-on {geomean_pct([c['delta_on'] for c in cs]):+7.2f}%   "
                  f"policy {geomean_pct([c['delta_pol'] for c in cs]):+7.2f}%")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("csv")
    ap.add_argument("--mode", default="ab", choices=["ab", "policy"])
    ap.add_argument("--out")
    ap.add_argument("--max-noise", type=float, default=5.0)
    args = ap.parse_args()

    per_cell, dropped, bad_status = load(args.csv, args.mode, args.max_noise)
    report(per_cell, args.mode, args.max_noise, dropped, bad_status)

    if args.out and per_cell:
        keys = list(per_cell[0].keys())
        with open(args.out, "w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=keys)
            w.writeheader()
            w.writerows(per_cell)
        print(f"\nper-cell CSV: {args.out}")


if __name__ == "__main__":
    main()
