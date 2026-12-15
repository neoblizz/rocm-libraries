#!/usr/bin/env python3
"""Generate the Task-4 fairpair A/B job list: shipped library vs the converted SU=0 library.

Usage: make_fairpair_jobs.py [--benchset CSV] [--baseline-bench BIN] [--su0-bench BIN]
                             [--llm-set] > jobs_fairpair.csv

This is the real candidate test, and it differs from E2 in the one way that matters. E2 flips
`TENSILE_DISABLE_STAGGERU` on a single binary, so the heuristic still selects whatever the
shipped logic says and the measurement is "the incumbent solution, run without its stagger" --
an upper bound on the regression. Here the two arms are two separately built libraries, so the
converted one is free to select a *different* solution for a shape, which is what a shipped SU=0
library would actually do.

Both binaries resolve their own libhipblaslt.so and device library through rpath, so no
HIPBLASLT_TENSILE_LIBPATH juggling is needed; the arm is simply which binary runs.

--llm-set adds the LLM-shaped GEMMs from bench/gfx1201/shapes.sh (the baseline sweep's set:
llama3 q/gate-up/down projections and square cases, swept over M), so the report covers the
traffic the project actually cares about and not only the stratified benchset.
"""
import argparse
import csv
import os
import sys

FIELDS = ["job_id", "arm", "group", "M", "N", "K", "batch", "dtype", "transA", "transB",
          "env", "solution_index", "a_type", "cd_type", "compute_type",
          "stratum", "effective_SU", "origami_SU", "MT", "bench"]

DTYPE_MAP = {
    "S":    ("f32_r",  "f32_r",  "f32_r"),
    "HHS":  ("f16_r",  "f16_r",  "f32_r"),
    "HSS":  ("f16_r",  "f32_r",  "f32_r"),
    "BBS":  ("bf16_r", "bf16_r", "f32_r"),
    "BSS":  ("bf16_r", "f32_r",  "f32_r"),
    "I8II": ("i8_r",   "i32_r",  "i32_r"),
    "D":    ("f64_r",  "f64_r",  "f64_r"),
}

# (name, N, K) from bench/gfx1201/shapes.sh -- LLM projection shapes, swept over M below.
LLM_SHAPES = [
    ("llama3-8b-q",       4096,  4096),
    ("llama3-8b-gateup",  14336, 4096),
    ("llama3-8b-down",    4096,  14336),
    ("llama3-70b-q",      8192,  8192),
    ("llama3-70b-gateup", 28672, 8192),
    ("square-4096",       4096,  4096),
    ("square-8192",       8192,  8192),
]
LLM_M = [16, 128, 512, 2048, 8192]   # M=1 omitted: it takes the wvSplitK path, which has no
                                     # StaggerU at all (notes/baseline-gfx1201.md), so it cannot
                                     # move and would only dilute the geomean.


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--benchset", default="polymorphic-tensile/data/benchset_gfx1201.csv")
    ap.add_argument("--baseline-bench",
                    default=os.path.expanduser("~/pt-build/gfx1201/release/clients/hipblaslt-bench"))
    ap.add_argument("--su0-bench",
                    default=os.path.expanduser("~/pt-build/su0-retune/release/clients/hipblaslt-bench"))
    ap.add_argument("--llm-set", action="store_true")
    ap.add_argument("--only-llm", action="store_true")
    args = ap.parse_args()

    arms = [("base", args.baseline_bench), ("su0lib", args.su0_bench)]
    out = []

    if not args.only_llm:
        for i, r in enumerate(csv.DictReader(open(args.benchset))):
            if r["dtype"] not in DTYPE_MAP:
                continue
            ab, cd, cp = DTYPE_MAP[r["dtype"]]
            gid = f"s{i:04d}"
            for arm, binary in arms:
                out.append({
                    "job_id": f"{gid}_{arm}", "arm": arm, "group": gid,
                    "M": r["M"], "N": r["N"], "K": r["K"], "batch": r["batch"],
                    "dtype": r["dtype"], "transA": r["transpose"][0], "transB": r["transpose"][1],
                    "env": "", "solution_index": "-1",
                    "a_type": ab, "cd_type": cd, "compute_type": cp,
                    "stratum": r["stratum"], "effective_SU": r["effective_SU"],
                    "origami_SU": r["origami_SU"], "MT": r["MT"], "bench": binary,
                })

    if args.llm_set or args.only_llm:
        for name, N, K in LLM_SHAPES:
            for M in LLM_M:
                for dt, (ab, cd, cp) in (("HHS", DTYPE_MAP["HHS"]), ("BBS", DTYPE_MAP["BBS"])):
                    gid = f"llm_{name}_M{M}_{dt}"
                    for arm, binary in arms:
                        out.append({
                            "job_id": f"{gid}_{arm}", "arm": arm, "group": gid,
                            # TN == PyTorch nn.Linear: -m N -n M -k K (see notes/baseline-gfx1201.md)
                            "M": str(N), "N": str(M), "K": str(K), "batch": "1",
                            "dtype": dt, "transA": "T", "transB": "N",
                            "env": "", "solution_index": "-1",
                            "a_type": ab, "cd_type": cd, "compute_type": cp,
                            "stratum": f"llm|{name}", "effective_SU": "", "origami_SU": "",
                            "MT": "", "bench": binary,
                        })

    w = csv.DictWriter(sys.stdout, fieldnames=FIELDS)
    w.writeheader()
    w.writerows(out)
    print(f"[fairpair] {len(out)//2} shapes x 2 arms = {len(out)} jobs", file=sys.stderr)


if __name__ == "__main__":
    main()
