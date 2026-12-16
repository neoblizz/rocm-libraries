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
# Parse by NAMED fields, so an extra field (e.g. the `col0=` hash the uso-column-mode harness
# inserts before `name=`, 2f5fb23f55e:rowcol_equivalence_harness.cpp:612) cannot make lines
# silently unparsable (pt/codex-review round 4).
ALGO = re.compile(r"^ALGO (\d+) (\d+) of (\d+) (.*)$")
REF = re.compile(r"^ALGO_REFUSED (\d+)")
SUMMARY = re.compile(r"^SUMMARY .*\bran=(\d+) uniform=(\d+) nonuniform=(\d+) refused=(\d+)")
MT = re.compile(r"_MT(\d+)x(\d+)x(\d+)_")


class Invalid(Exception):
    pass


def parse(path, extent):
    """Return (admitted{idx: (distinct, mt, first_diff)}, refused set). FAILS CLOSED."""
    admitted, refused, summary = {}, set(), None
    with open(path) as fh:
        for line in fh:
            m = ALGO.match(line)
            if m:
                idx, distinct, total = int(m.group(1)), int(m.group(2)), int(m.group(3))
                fields = dict(kv.split("=", 1) for kv in m.group(4).split() if "=" in kv)
                if "name" not in fields or "first_diff" not in fields:
                    raise Invalid(f"{path}: ALGO {idx} lacks name/first_diff")
                mt = MT.search(fields["name"])
                if not mt:
                    raise Invalid(f"{path}: ALGO {idx} has no _MT tile in its kernel name")
                if total != extent:
                    raise Invalid(f"{path}: ALGO {idx} compared {total} lines, extent is {extent}")
                if idx in admitted:
                    raise Invalid(f"{path}: ALGO {idx} reported twice (partial repeats?)")
                admitted[idx] = (distinct, tuple(int(x) for x in mt.groups()), int(fields["first_diff"]))
                continue
            m = REF.match(line)
            if m:
                refused.add(int(m.group(1)))
                continue
            m = SUMMARY.match(line)
            if m:
                summary = tuple(int(x) for x in m.groups())
    if summary is None:
        raise Invalid(f"{path}: no SUMMARY line (run incomplete)")
    ran, uni, non, ref = summary
    if ran != len(admitted) or ref != len(refused) or uni + non != ran:
        raise Invalid(f"{path}: SUMMARY ran={ran} refused={ref} vs parsed {len(admitted)}/{len(refused)}")
    if ran == 0:
        raise Invalid(f"{path}: zero admitted solutions -- not evidence of safety")
    if non != sum(1 for v in admitted.values() if v[0] > 1):
        raise Invalid(f"{path}: SUMMARY nonuniform={non} disagrees with ALGO lines")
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
        try:
            cells.setdefault(key, {})[int(m["uso"])] = parse(p, int(m["E"]))
        except Invalid as e:
            sys.exit(f"FAIL CLOSED: {e}")
    if not cells:
        sys.exit("FAIL CLOSED: no rule_*.txt logs found")

    rows = []
    for key in sorted(cells):
        a, b, d, axis, E = key
        runs = cells[key]
        off = runs.get(0)
        if off is None:
            sys.exit(f"FAIL CLOSED: {key} has no USO-off run")
        if d == "f32" and 1 not in runs:
            sys.exit(f"FAIL CLOSED: {key} (f32) has no USO-on pair")
        adm, ref = off
        ax = 0 if axis == "row" else 1  # MT_M is index 0, MT_N index 1
        mts = [v[1][ax] for v in adm.values() if v[1]]
        mt_min = min(mts) if mts else None
        pred = {i: math.ceil(E / v[1][ax]) >= 2 for i, v in adm.items() if v[1]}
        broke = {i for i, v in adm.items() if v[0] > 1}
        # Every break must begin at a tile boundary of that solution along the tested axis.
        off_boundary = sorted(i for i in broke if adm[i][2] % adm[i][1][ax] != 0)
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
            breaks_not_at_tile_boundary=len(off_boundary),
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
