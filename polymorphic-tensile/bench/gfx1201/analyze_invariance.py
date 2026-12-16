#!/usr/bin/env python3
# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT
"""Usage: analyze_invariance.py RESULTS.csv [--out-csv SUMMARY.csv] [--classes]

Reads the output of bench/gfx1201/invariance_sweep.sh and answers two questions:

  (1) Per experiment: is each hashed output row bitwise identical at every M where that row
      exists?  That is batch invariance ("zero logP difference") for that experiment.
  (2) Across experiments: which (experiment, M) cells share a row hash?  Rows that agree are in
      the same equivalence class of summation order, which is the evidence for the signature
      function (hypothesis H2).

Row r only exists when r < M, so an experiment is judged on the M values where the row is
present; a row observed at fewer than two M values is reported as "n/a" rather than "pass".
"""
import argparse
import collections
import csv
import sys


def load(path):
    with open(path) as f:
        return [r for r in csv.DictReader(f)]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("results")
    ap.add_argument("--out-csv")
    ap.add_argument("--classes", action="store_true")
    args = ap.parse_args()

    rows = load(args.results)
    refused = [r for r in rows if r["status"] != "ok"]
    ok = [r for r in rows if r["status"] == "ok"]

    # (1) per-experiment invariance over M, per output row
    by_exp_row = collections.defaultdict(dict)  # exp -> row -> {M: hash}
    for r in ok:
        by_exp_row[r["exp"]].setdefault(int(r["row"]), {})[int(r["m"])] = r["row_hash"]

    summary = []
    print("== (1) batch invariance per experiment (row hash constant over M) ==")
    print(f"{'experiment':<34} {'verdict':<10} {'rows':<6} detail")
    for exp in sorted(by_exp_row):
        per_row = by_exp_row[exp]
        verdicts = {}
        for row, hm in sorted(per_row.items()):
            if len(hm) < 2:
                verdicts[row] = "n/a"
            elif len(set(hm.values())) == 1:
                verdicts[row] = "PASS"
            else:
                verdicts[row] = "FAIL"
        vals = [v for v in verdicts.values() if v != "n/a"]
        verdict = "n/a" if not vals else ("PASS" if all(v == "PASS" for v in vals) else "FAIL")
        detail = ""
        if verdict == "FAIL":
            bad = [r for r, v in verdicts.items() if v == "FAIL"]
            row0 = per_row[bad[0]]
            groups = collections.defaultdict(list)
            for m, h in sorted(row0.items()):
                groups[h].append(m)
            detail = f"row {bad[0]}: " + " | ".join(
                f"{h[:8]}@M={','.join(str(m) for m in ms)}" for h, ms in groups.items())
        print(f"{exp:<34} {verdict:<10} {len(verdicts):<6} {detail}")
        summary.append({"experiment": exp, "verdict": verdict,
                        "rows_checked": len(vals), "detail": detail})

    if refused:
        print(f"\n== refusals ({len(refused)}) ==")
        seen = collections.Counter()
        for r in refused:
            seen[(r["exp"].rsplit("-", 1)[0], r["solution_name"])] += 1
        for (exp, msg), n in seen.most_common():
            print(f"  {exp} x{n}: {msg}")

    # (2) equivalence classes of row hashes: which experiments produce the same bits
    if args.classes:
        print("\n== (2) summation-order equivalence classes (row 0, per M) ==")
        by_m = collections.defaultdict(lambda: collections.defaultdict(list))
        for r in ok:
            if int(r["row"]) == 0:
                by_m[int(r["m"])][r["row_hash"]].append(r["exp"])
        for m in sorted(by_m):
            print(f"  M={m}: {len(by_m[m])} distinct row-0 hashes over {sum(len(v) for v in by_m[m].values())} experiments")
            for h, exps in sorted(by_m[m].items(), key=lambda kv: -len(kv[1])):
                print(f"    {h[:12]}  n={len(exps):<3} {', '.join(sorted(exps)[:6])}"
                      + (" ..." if len(exps) > 6 else ""))

    if args.out_csv:
        with open(args.out_csv, "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=["experiment", "verdict", "rows_checked", "detail"])
            w.writeheader()
            w.writerows(summary)
        print(f"\nwrote {args.out_csv}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
