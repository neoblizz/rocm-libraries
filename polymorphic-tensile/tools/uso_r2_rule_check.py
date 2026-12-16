#!/usr/bin/env python3
# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT
"""
Usage: uso_r2_rule_check.py [--raw-dir DIR] [--csv OUT.csv]

Scores bench/gfx1201/uso_r2_rule_sweep.sh output (session uso-fp8-r2, Task 3).

THE CLAIM UNDER TEST, stated as what it is. The policy rule

    enable USO on axis X  <=>  extent_X > MT_min_X     (MT_min over the ADMISSIBLE set)

makes a ONE-SIDED claim: when extent_X <= MT_min_X, every admissible solution has a single
macro-tile along X, so no workgroup along X can start its K loop at a different offset, so the
X-clause holds with USO off. It does NOT claim that extent_X > MT_min_X implies a break (that
direction has false positives by design). This scorer therefore reports, per cell:

  * the admitted and refused algo-ID SETS (and whether they are identical USO off vs on --
    i.e. whether USO filtered anything; reviewer correction: refusals counted on their own),
  * per solution: MT along the tested axis, the per-solution prediction
    breaks_possible = ceil(extent / MT_axis) >= 2, and the observed bitwise result,
  * MISSES (observed non-uniform, predicted impossible) -- must be 0 for soundness,
  * the POLICY decision from MT_min over the admitted set, and VIOLATIONS (policy OFF yet a
    solution broke) -- must be 0,
  * with USO on: non-uniform count -- must be 0.

Outputs with a narrower D (bf16) are a different problem type with a different admissible set,
so they are reported as their own rows and never merged with the f32 rows (masking is counted
separately from uniformity).
"""
import argparse
import csv
import glob
import math
import os
import re
import sys

NAME = re.compile(r"rule_(?P<axis>col|row)_(?P<a>[^_]+)_(?P<b>[^_]+)_(?P<d>[^_]+)_E(?P<E>\d+)_uso(?P<uso>\d)\.txt$")
ALGO = re.compile(r"^ALGO (\d+) (\d+) of (\d+) first_diff=(-?\d+) hash=\S+ name=(\S+)")
REF = re.compile(r"^ALGO_REFUSED (\d+)")
MT = re.compile(r"_MT(\d+)x(\d+)x(\d+)_")


def parse(path):
    admitted, refused = {}, set()
    with open(path) as fh:
        for line in fh:
            m = ALGO.match(line)
            if m:
                idx, distinct = int(m.group(1)), int(m.group(2))
                mt = MT.search(m.group(5))
                admitted[idx] = (distinct, tuple(int(x) for x in mt.groups()) if mt else None)
                continue
            m = REF.match(line)
            if m:
                refused.add(int(m.group(1)))
    return admitted, refused


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw-dir", default=os.path.expanduser("~/pt-data/uso-fp8-r2/raw"))
    ap.add_argument("--csv", default="")
    args = ap.parse_args()

    cells = {}
    for p in glob.glob(os.path.join(args.raw_dir, "rule_*.txt")):
        m = NAME.search(os.path.basename(p))
        if not m:
            continue
        key = (m["a"], m["b"], m["d"], m["axis"], int(m["E"]))
        cells.setdefault(key, {})[int(m["uso"])] = parse(p)

    rows = []
    for key in sorted(cells):
        a, b, d, axis, E = key
        runs = cells[key]
        off = runs.get(0)
        if off is None:
            continue
        adm, ref = off
        ax = 0 if axis == "row" else 1  # MT_M is index 0, MT_N index 1
        mts = [v[1][ax] for v in adm.values() if v[1]]
        mt_min = min(mts) if mts else None
        pred = {i: math.ceil(E / v[1][ax]) >= 2 for i, v in adm.items() if v[1]}
        broke = {i for i, v in adm.items() if v[0] > 1}
        misses = sorted(i for i in broke if not pred.get(i, True))
        fp = sum(1 for i, p in pred.items() if p and i not in broke)
        policy_on = mt_min is not None and E > mt_min
        violations = len(broke) if not policy_on else 0
        on = runs.get(1)
        on_nonunif = on_ran = ""
        same_sets = ""
        if on:
            on_adm, on_ref = on
            on_ran = len(on_adm)
            on_nonunif = sum(1 for v in on_adm.values() if v[0] > 1)
            same_sets = int(set(on_adm) == set(adm) and on_ref == ref)
        rows.append(dict(
            a=a, b=b, d=d, axis=axis, extent=E, admitted=len(adm), refused=len(ref),
            mt_min_axis=mt_min, policy="ON" if policy_on else "OFF",
            pred_possible=sum(pred.values()), broke_off=len(broke), misses=len(misses),
            miss_ids=" ".join(map(str, misses)), false_pos=fp, policy_violations=violations,
            broke_ids=" ".join(map(str, sorted(broke))),
            on_admitted=on_ran, on_nonuniform=on_nonunif, admit_refuse_sets_identical=same_sets))

    cols = list(rows[0].keys()) if rows else []
    w = csv.DictWriter(open(args.csv, "w") if args.csv else sys.stdout, fieldnames=cols)
    w.writeheader()
    for r in rows:
        w.writerow(r)
    if args.csv:
        tot = sum(r["admitted"] for r in rows if r["d"] == "f32")
        print(f"cells={len(rows)} f32 solution-verdicts={tot} "
              f"misses={sum(r['misses'] for r in rows)} "
              f"policy_violations={sum(r['policy_violations'] for r in rows)} "
              f"uso_on_nonuniform={sum(int(r['on_nonuniform'] or 0) for r in rows)} "
              f"sets_identical={sum(1 for r in rows if r['admit_refuse_sets_identical'] == 1)}"
              f"/{sum(1 for r in rows if r['admit_refuse_sets_identical'] != '')}")


if __name__ == "__main__":
    main()
