#!/usr/bin/env python3
# Usage: analyze_uso_perf.py CSV [--out SUMMARY_CSV]
#
# Analyses the output of bench/gfx1201/uso_perf_ab.sh: the cost of turning uniform summation order
# on, against the stock gfx1201 library.
#
# Each (shape, tokens, rep) cell holds six timings in ABBA order plus a noise pair:
#   A1 off, B1 on, B2 on, A2 off, N1 off, N2 off
# ABBA cancels monotonic drift: mean(A1,A2) and mean(B1,B2) sit at the same cell midpoint.
# N1/N2 are two more OFF runs, so |N1-N2| measures the floor with the same interleaving the
# comparison uses -- it is measured, not assumed. A delta smaller than the floor is not a result.
#
# Reports delta = on/off - 1 in percent (positive = USO is slower), per token count and overall,
# as a geometric mean over cells.

import argparse
import csv
import math
import statistics
from collections import defaultdict


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("csv")
    ap.add_argument("--out")
    # A cell whose own OFF-vs-OFF noise exceeds this is too unstable to read a delta from.
    ap.add_argument("--max-noise", type=float, default=5.0,
                    help="drop cells whose |N1-N2| noise exceeds this percent (default 5)")
    args = ap.parse_args()

    cells = defaultdict(dict)
    bad_status = 0
    with open(args.csv) as fh:
        for row in csv.DictReader(fh):
            if not row.get("us"):
                continue
            # --adaptive reports whether it converged. A "noisy" run hit the measurement ceiling
            # without the mean stabilising, so its timing is not comparable; drop the whole cell
            # rather than average it in.
            if row.get("status") and row["status"] not in ("converged", "stable"):
                bad_status += 1
                continue
            try:
                cells[(row["shape"], int(row["tokens"]), int(row["rep"]))][row["arm"]] = float(row["us"])
            except ValueError:
                continue

    per_cell = []
    dropped = 0
    for (shape, tokens, rep), arms in sorted(cells.items()):
        if not {"A1", "A2", "B1", "B2", "N1", "N2"} <= arms.keys():
            dropped += 1
            continue
        off = (arms["A1"] + arms["A2"]) / 2.0
        on = (arms["B1"] + arms["B2"]) / 2.0
        # Noise floor for this cell: two OFF runs that bracket nothing but drift.
        noise = abs(arms["N1"] - arms["N2"]) / ((arms["N1"] + arms["N2"]) / 2.0) * 100.0
        if noise > args.max_noise:
            dropped += 1
            continue
        delta = (on / off - 1.0) * 100.0
        per_cell.append(dict(shape=shape, tokens=tokens, rep=rep,
                             off_us=off, on_us=on, delta=delta, noise=noise))

    if not per_cell:
        print("no usable cells")
        return

    def geomean_pct(deltas):
        # Geometric mean of the ratios, reported back as a percent delta.
        return (math.exp(sum(math.log(1 + d / 100.0) for d in deltas) / len(deltas)) - 1) * 100.0

    print(f"usable cells: {len(per_cell)}   dropped (incomplete or noise > {args.max_noise}%): {dropped}"
          f"   runs dropped for non-convergence: {bad_status}")
    floor = statistics.median(c["noise"] for c in per_cell)
    print(f"median measured noise floor (|N1-N2|, OFF vs OFF): {floor:.2f}%")
    print()

    print(f"{'tokens':>7} {'n':>4} {'geomean delta':>14} {'median':>8} {'worst':>8} {'best':>8}")
    by_tok = defaultdict(list)
    for c in per_cell:
        by_tok[c["tokens"]].append(c)
    for tok in sorted(by_tok):
        ds = [c["delta"] for c in by_tok[tok]]
        print(f"{tok:>7} {len(ds):>4} {geomean_pct(ds):>13.2f}% {statistics.median(ds):>7.2f}% "
              f"{max(ds):>7.2f}% {min(ds):>7.2f}%")
    alld = [c["delta"] for c in per_cell]
    print(f"{'ALL':>7} {len(alld):>4} {geomean_pct(alld):>13.2f}% {statistics.median(alld):>7.2f}% "
          f"{max(alld):>7.2f}% {min(alld):>7.2f}%")
    print()

    print("worst 10 cells (USO slower):")
    for c in sorted(per_cell, key=lambda c: -c["delta"])[:10]:
        print(f"  {c['shape']:>20} t={c['tokens']:<5} delta={c['delta']:+7.2f}%  "
              f"off={c['off_us']:8.1f}us on={c['on_us']:8.1f}us noise={c['noise']:.2f}%")

    if args.out:
        with open(args.out, "w", newline="") as fh:
            w = csv.writer(fh)
            w.writerow(["shape", "tokens", "rep", "off_us", "on_us", "delta_pct", "noise_pct"])
            for c in per_cell:
                w.writerow([c["shape"], c["tokens"], c["rep"], f"{c['off_us']:.2f}",
                            f"{c['on_us']:.2f}", f"{c['delta']:.3f}", f"{c['noise']:.3f}"])
        print(f"\nper-cell CSV: {args.out}")


if __name__ == "__main__":
    main()
