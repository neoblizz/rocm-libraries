#!/usr/bin/env python3
"""Generate the E2 job list: library-wide StaggerU on/off A/B over data/benchset_gfx1201.csv.

Usage: make_e2_jobs.py [--benchset CSV] [--dtypes LIST] [--limit N] [--nulls N] > jobs_e2.csv

E2 is the "zero-cost A/B of the whole library" of notes/staggeru.md section 8: the arms are the
same binary and the same shipped library, differing only by TENSILE_DISABLE_STAGGERU=1. Task 0(b)
measured that this env var is bit-identical to TENSILE_FIXED_STAGGERU=0 and leaves kernel
selection untouched, so the comparison is "the incumbent solution, with and without its stagger"
with no selection confound. It is an upper bound on the regression of a logic-side SU:0
conversion, not an estimate of the final library -- the final library may also change which
solution is selected.

The benchset's `dtype` column is the TensileLite type code from the logic file name: the
concatenated `char` fields of (A/B type, C/D type, compute type) from
tensilelite/Utilities/DataTypes.py (S=f32, H=f16, B=bf16, I=i32, I8=int8, F8=fp8, B8=bf8).
DTYPE_MAP translates the ones hipblaslt-bench can express directly via --a_type/--b_type/
--c_type/--d_type/--compute_type. Codes outside the map are skipped and reported on stderr, so
the coverage gap is visible rather than silent.

Solutions are NOT pinned here (unlike E3): E2 deliberately measures what the shipped heuristic
actually selects for each shape, which is the thing a converted library would change.
"""
import argparse
import csv
import sys

# TensileLite type code -> (a/b type, c/d type, compute type) for hipblaslt-bench
DTYPE_MAP = {
    "S":    ("f32_r",  "f32_r",  "f32_r"),
    "HHS":  ("f16_r",  "f16_r",  "f32_r"),
    "HSS":  ("f16_r",  "f32_r",  "f32_r"),
    "BBS":  ("bf16_r", "bf16_r", "f32_r"),
    "BSS":  ("bf16_r", "f32_r",  "f32_r"),
    "I8II": ("i8_r",   "i32_r",  "i32_r"),
    "D":    ("f64_r",  "f64_r",  "f64_r"),
}

ARMS = [("base", ""), ("su0", "TENSILE_DISABLE_STAGGERU=1")]

FIELDS = ["job_id", "arm", "group", "M", "N", "K", "batch", "dtype", "transA", "transB",
          "env", "solution_index", "a_type", "cd_type", "compute_type",
          "stratum", "effective_SU", "origami_SU", "MT", "shipped_SUM", "origami_SUM"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--benchset", default="polymorphic-tensile/data/benchset_gfx1201.csv")
    ap.add_argument("--dtypes", default=",".join(DTYPE_MAP),
                    help="comma-separated subset of the mappable type codes")
    ap.add_argument("--limit", type=int, default=0)
    args = ap.parse_args()

    keep = set(args.dtypes.split(","))
    rows = list(csv.DictReader(open(args.benchset)))
    skipped = {}
    out = []
    for i, r in enumerate(rows):
        dt = r["dtype"]
        if dt not in DTYPE_MAP or dt not in keep:
            skipped[dt] = skipped.get(dt, 0) + 1
            continue
        ab, cd, cp = DTYPE_MAP[dt]
        ta, tb = r["transpose"][0], r["transpose"][1]
        gid = f"s{i:04d}"
        for arm, env in ARMS:
            out.append({
                "job_id": f"{gid}_{arm}", "arm": arm, "group": gid,
                "M": r["M"], "N": r["N"], "K": r["K"], "batch": r["batch"],
                "dtype": dt, "transA": ta, "transB": tb,
                "env": env, "solution_index": "-1",
                "a_type": ab, "cd_type": cd, "compute_type": cp,
                "stratum": r["stratum"], "effective_SU": r["effective_SU"],
                "origami_SU": r["origami_SU"], "MT": r["MT"],
                "shipped_SUM": r["shipped_SUM"], "origami_SUM": r["origami_SUM"],
            })
        if args.limit and len(out) >= args.limit * len(ARMS):
            break

    w = csv.DictWriter(sys.stdout, fieldnames=FIELDS)
    w.writeheader()
    w.writerows(out)
    n_shapes = len(out) // len(ARMS)
    print(f"[e2] {n_shapes} shapes x {len(ARMS)} arms = {len(out)} jobs", file=sys.stderr)
    if skipped:
        tot = sum(skipped.values())
        print(f"[e2] skipped {tot} shapes whose type code hipblaslt-bench cannot express "
              f"directly: {dict(sorted(skipped.items(), key=lambda kv: -kv[1]))}", file=sys.stderr)


if __name__ == "__main__":
    main()
