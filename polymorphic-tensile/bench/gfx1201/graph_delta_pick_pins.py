#!/usr/bin/env python3
# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT
"""Usage: graph_delta_pick_pins.py --out JOBS.csv [--per-shape 1] [--iters 4]

Pick, for each LLM projection shape, an admissible solution whose SHIPPED StaggerUMapping is 1
and whose StaggerU is non-zero -- the input graph_delta_pin_ab.sh needs to test the rewire
without the heuristic confound (see that script's header).

Enumerates with `--algo_method heuristic --requested_solution -1 --print_kernel_info`, which
makes hipblaslt-bench print one "--Solution index:" / "--Solution name:" pair per admissible
solution; the name carries the SU/SUM/MT tokens (same parsing as bench/gfx1201/su0_compensate.py).

Preference order among the SUM1 candidates, from notes/graph-delta.md section 4.3: the larger
tiles_free0 / tiles_free1 is, the more the flip to mapping 0 should gain, so the pick maximises
that ratio and requires SU_eff >= 2 under the device clamp.

MUST be run through orchestration/gpu-lock.sh (it launches kernels).
"""
import argparse
import csv
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
import graph_delta as gd  # noqa: E402

BENCH = os.environ.get("BENCH_BIN",
                       os.path.expanduser("~/pt-build/gfx1201/release/clients/hipblaslt-bench"))

# name:K_in:N_out, the set from bench/gfx1201/shapes.sh
SHAPES = [
    ("llama3-8b-q", 4096, 4096),
    ("llama3-8b-kv", 4096, 1024),
    ("llama3-8b-gateup", 4096, 14336),
    ("llama3-8b-down", 14336, 4096),
    ("llama3-70b-q", 8192, 8192),
    ("llama3-70b-gateup", 8192, 28672),
]
TOKENS = [128, 512]

TOK = {k: re.compile(r"_%s(\d+)" % k) for k in ("SU", "SUM", "SUS", "GSU")}
MT_RE = re.compile(r"_MT(\d+)x(\d+)x(\d+)")


def enumerate_solutions(nout, tokens, k, iters):
    cmd = [BENCH, "--transA", "T", "--transB", "N",
           "-m", str(nout), "-n", str(tokens), "-k", str(k),
           "--precision", "f16_r", "--compute_type", "f32_r",
           "--algo_method", "heuristic", "--requested_solution", "-1",
           "--iters", str(iters), "--cold_iters", "2", "--print_kernel_info"]
    p = subprocess.run(cmd, capture_output=True, text=True, timeout=1800)
    out = []
    for line in p.stdout.splitlines():
        s = line.strip()
        if s.startswith("--Solution index:"):
            out.append({"solution_index": s.split(":", 1)[1].strip()})
        elif s.startswith("--Solution name:") and out:
            out[-1]["solution_name"] = s.split(":", 1)[1].strip()
    if not out:
        sys.stderr.write(f"[warn] no solutions parsed for m={nout} n={tokens} k={k}\n"
                         + p.stdout[-400:] + "\n")
    return out


def parse(name):
    d = {}
    m = MT_RE.search(name)
    if m:
        d["MT0"], d["MT1"], d["DU"] = (int(x) for x in m.groups())
    for key, rx in TOK.items():
        m = rx.search(name)
        if m:
            d[key] = int(m.group(1))
    return d


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--per-shape", type=int, default=1)
    ap.add_argument("--iters", type=int, default=4)
    a = ap.parse_args()

    jobs = []
    for name, K, NOUT in SHAPES:
        for tokens in TOKENS:
            cands = []
            for s in enumerate_solutions(NOUT, tokens, K, a.iters):
                d = parse(s.get("solution_name", ""))
                if d.get("SUM") != 1 or not d.get("SU") or "MT0" not in d:
                    continue
                shift = gd.stride_shift(d.get("SUS"), d["DU"], 2)
                su_eff = gd.effective_su(d["SU"], shift, K, d["DU"])
                if su_eff < 2:
                    continue
                t0 = -(-NOUT // d["MT0"])
                t1 = -(-tokens // d["MT1"])
                gain = gd.spread(su_eff, t0) / gd.spread(su_eff, t1)
                cands.append((gain, s["solution_index"], s["solution_name"],
                              su_eff, t0, t1))
            cands.sort(key=lambda c: -c[0])
            for c in cands[:a.per_shape]:
                jobs.append({"name": name, "N_out": NOUT, "tokens": tokens, "K": K,
                             "solution_index": c[1], "shipped_SUM": 1})
                print(f"{name} t={tokens}: sol {c[1]} SU_eff={c[3]} "
                      f"tiles_free0={c[4]} tiles_free1={c[5]} spread gain x{c[0]:.1f}")
                print(f"    {c[2]}")
            if not cands:
                print(f"{name} t={tokens}: no admissible SUM1 solution with a live stagger")

    if not jobs:
        print("no jobs picked", file=sys.stderr)
        return 1
    with open(a.out, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["name", "N_out", "tokens", "K",
                                          "solution_index", "shipped_SUM"])
        w.writeheader()
        w.writerows(jobs)
    print(f"\nwrote {a.out} ({len(jobs)} jobs)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
