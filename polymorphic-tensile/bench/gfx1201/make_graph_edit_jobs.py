#!/usr/bin/env python3
# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT
"""Usage: make_graph_edit_jobs.py {v1,v2} [--pool CAND.csv] [--budget 3] > jobs.csv

Generate the GPU jobs that VALIDATE the graph-edit procedure's predictions for
`uso:mandatory` (== clamp:StaggerU=0) on gfx1201. These are prediction tests, not a sweep:
each experiment has a stated prediction that the measurement can falsify.

  v1  The occupancy/numMT_K sign flip.
      PREDICTION: with numMT_K held FIXED and > 64 -- the regime where origami refuses to
      stagger and where notes/su0-retune.md concluded "converting it to SU=0 is a performance
      win" -- the sign of the stagger's value flips with the batch dimension alone. Removing
      the stagger should COST >5% at N <= 128 and be within noise (or a win) at N >= 2048.
      If instead the delta is flat in N, the occupancy stratum in tools/graph_edit.py is wrong
      and phase 2's Class-1 exclusion stands as written.
      One solution pinned throughout, so there is no selection confound.

  v2  The diversified shortlist and the incumbent guard.
      PREDICTION: measuring the budget-3 diversified shortlist (qe_tw + du_mt0) and keeping
      whichever of {shortlist best, incumbent} is faster beats notes/su0-retune.md Task 3's
      du_mt0-only top-3 arm (+16.09% geomean vs shipped on its worst-case set), mainly by
      avoiding the one catastrophic pick (llama3-70b-q_M512_BBS, +107% under 4 repeats).
      Arms per shape: shipped (stagger on, incumbent) / su0 incumbent / the 3 shortlist picks.

Run the output through orchestration/gpu-lock.sh with bench/gfx1201/su0_sweep.py, which is
resumable and alternates direction per pass (ABBA).
"""
import argparse
import csv
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
import graph_edit as G  # noqa: E402

BENCH = os.path.expanduser("~/pt-build/gfx1201/release/clients/hipblaslt-bench")
FIELDS = ["job_id", "arm", "group", "M", "N", "K", "batch", "dtype", "transA", "transB",
          "env", "solution_index", "a_type", "cd_type", "compute_type", "bench"]
SU0 = "TENSILE_DISABLE_STAGGERU=1"

# v1: llama3-8b-down geometry. K=14336 with the incumbent's DepthU=64 gives numMT_K = 224,
# i.e. deep inside origami's "refuse to stagger" region at EVERY N below.
V1 = dict(M=4096, K=14336, batch=1, transA="T", transB="N",
          Ns=[16, 64, 128, 512, 2048, 8192],
          variants=[("HHS", "f16_r", "f16_r", "f32_r", "10613"),
                    ("BBS", "bf16_r", "bf16_r", "f32_r", "4192")])


def v1(args, w):
    for dt, at, cdt, ct, sol in V1["variants"]:
        for N in V1["Ns"]:
            g = f"v1_K14336_N{N}_{dt}"
            for arm, env in (("stagger", ""), ("su0", SU0)):
                w.writerow(dict(job_id=f"{g}_{arm}", arm=arm, group=g,
                                M=V1["M"], N=N, K=V1["K"], batch=V1["batch"], dtype=dt,
                                transA=V1["transA"], transB=V1["transB"], env=env,
                                solution_index=sol, a_type=at, cd_type=cdt,
                                compute_type=ct, bench=BENCH))


def v2(args, w):
    if not args.pool:
        sys.exit("v2 needs --pool (the recorded candidate enumeration)")
    pool, meta = G.load_pool(args.pool, "gfx1201")
    for g, cands in sorted(pool.items()):
        m = meta[g]
        p = G.problem_of(m, "gfx1201")
        inc = cands[0]
        picks = G.shortlist(cands, p, args.budget, G.DEFAULT_SCORES)
        common = dict(group=g, M=m["M"], N=m["N"], K=m["K"], batch=m.get("batch", "1"),
                      dtype=m["dtype"], transA=m["transA"], transB=m["transB"],
                      a_type=m.get("a_type", ""), cd_type=m.get("cd_type", ""),
                      compute_type=m.get("compute_type", ""), bench=BENCH)
        w.writerow(dict(job_id=f"{g}_shipped", arm="shipped", env="",
                        solution_index=inc["solution_index"], **common))
        w.writerow(dict(job_id=f"{g}_su0_incumbent", arm="su0_incumbent", env=SU0,
                        solution_index=inc["solution_index"], **common))
        for n, i in enumerate(picks, 1):
            w.writerow(dict(job_id=f"{g}_su0_pick{n}", arm=f"su0_pick{n}", env=SU0,
                            solution_index=cands[i]["solution_index"], **common))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("which", choices=["v1", "v2"])
    ap.add_argument("--pool", default=None)
    ap.add_argument("--budget", type=int, default=3)
    args = ap.parse_args()
    w = csv.DictWriter(sys.stdout, fieldnames=FIELDS)
    w.writeheader()
    {"v1": v1, "v2": v2}[args.which](args, w)


if __name__ == "__main__":
    main()
