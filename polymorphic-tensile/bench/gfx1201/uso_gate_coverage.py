#!/usr/bin/env python3
# Usage: uso_gate_coverage.py [-n SAMPLE] [-o CSV] [--bench PATH] [--benchset PATH]
#        (run under orchestration/gpu-lock.sh)
#
# Does the USO gate ever refuse anything on gfx1201, across the dtypes and transposes the
# stratified benchset actually contains?
#
# The numeric harness (rowcol_equivalence_harness.cpp) only encodes f16/bf16, so most of
# data/benchset_gfx1201.csv is outside it. This answers the narrower *gate* question for the
# strata hipblaslt-bench can express unambiguously: the API says hipblasLtMatmul() returns
# HIPBLAS_STATUS_INVALID_VALUE "when no uniform-safe configuration exists for the resolved
# launch" (library/include/hipblaslt/hipblaslt.h:442). So a case that runs with
# --uniform_summation_order off and fails with it on is a USO refusal; one that runs in both is
# not. This says nothing about whether the output is uniform -- only whether the mode was usable.
#
# DTYPE_MAP is imported from make_e2_jobs.py rather than re-derived: that module already made the
# judgement about which TensileLite type codes hipblaslt-bench can express via
# --a_type/--b_type/--c_type/--d_type/--compute_type, and the mixed fp8 codes it leaves out are
# the ones su0-retune found "too easy to mis-specify silently". Codes outside the map are skipped
# and counted, so the coverage gap is visible rather than silent.

import argparse
import csv
import os
import subprocess
import sys
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from make_e2_jobs import DTYPE_MAP  # noqa: E402

TRANS = {"TN": ("T", "N"), "NN": ("N", "N"), "NT": ("N", "T"), "TT": ("T", "T")}


def run(bench, row, uso):
    """True if hipblaslt-bench completes this case with the mode set as asked."""
    ab, cd, cp = DTYPE_MAP[row["dtype"]]
    ta, tb = TRANS[row["transpose"]]
    cmd = [bench,
           "-m", row["M"], "-n", row["N"], "-k", row["K"],
           "--transA", ta, "--transB", tb,
           "--a_type", ab, "--b_type", ab, "--c_type", cd, "--d_type", cd,
           "--compute_type", cp,
           "--uniform_summation_order", uso,
           "--iters", "2", "--cold_iters", "1"]
    try:
        p = subprocess.run(cmd, capture_output=True, timeout=300)
    except subprocess.TimeoutExpired:
        return False
    return p.returncode == 0


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    ap = argparse.ArgumentParser()
    ap.add_argument("-n", "--sample", type=int, default=120)
    ap.add_argument("-o", "--out", default=os.path.expanduser("~/pt-data/uso/uso_gate_coverage.csv"))
    ap.add_argument("--bench",
                    default=os.path.expanduser("~/pt-build/gfx1201/release/clients/hipblaslt-bench"))
    ap.add_argument("--benchset", default=os.path.join(here, "..", "..", "data", "benchset_gfx1201.csv"))
    args = ap.parse_args()

    rows = list(csv.DictReader(open(args.benchset)))
    usable = [r for r in rows if r["dtype"] in DTYPE_MAP and r["transpose"] in TRANS]
    skipped_codes = Counter(r["dtype"] for r in rows if r["dtype"] not in DTYPE_MAP)

    # Even stride so every represented stratum appears, not just the head of the file.
    step = max(1, len(usable) // max(1, args.sample))
    sample = usable[::step][:args.sample]

    print(f"benchset rows: {len(rows)}   expressible: {len(usable)}   sampled: {len(sample)}")
    if skipped_codes:
        print("NOT COVERED (no unambiguous hipblaslt-bench mapping): "
              + ", ".join(f"{k}x{v}" for k, v in skipped_codes.most_common()), file=sys.stderr)

    os.makedirs(os.path.dirname(args.out), exist_ok=True)
    refused = admitted = no_signal = 0
    with open(args.out, "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["dtype", "transpose", "M", "N", "K", "off_ok", "on_ok", "verdict"])
        for r in sample:
            off_ok = run(args.bench, r, "off")
            on_ok = run(args.bench, r, "on") if off_ok else False
            if not off_ok:
                verdict = "unsupported_both"   # not runnable here at all; tells us nothing
                no_signal += 1
            elif on_ok:
                verdict = "admitted"
                admitted += 1
            else:
                verdict = "REFUSED_BY_USO"
                refused += 1
            w.writerow([r["dtype"], r["transpose"], r["M"], r["N"], r["K"],
                        int(off_ok), int(on_ok), verdict])
            fh.flush()

    print(f"\ncomparable cases (ran with the mode off): {admitted + refused}")
    print(f"  admitted once the mode was on         : {admitted}")
    print(f"  REFUSED once the mode was on          : {refused}")
    print(f"not runnable either way (no signal)     : {no_signal}")
    print(f"CSV: {args.out}")


if __name__ == "__main__":
    main()
