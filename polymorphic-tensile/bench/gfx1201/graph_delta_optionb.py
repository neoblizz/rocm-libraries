#!/usr/bin/env python3
# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT
"""Usage: graph_delta_optionb.py --out CSV [--tokens 128] [--reps 4] [--iters 6]

Measures OPTION B of notes/graph-delta.md: can split-K with `GlobalSplitUCoalesced=0` carry the
spread duty that StaggerU was carrying, for a caller that needs BOTH output axes bitwise uniform?

Why it is the only candidate: the kernel has exactly two per-workgroup K-start offset sources,
and GSU/GSUC=0 is the one whose driver is a SUMMATION index (`gsuOffset = DepthU*GSUSumIdx`,
Components/GSU.py:434-465), so it indexes no output axis and breaks neither clause -- provided
the resolved GlobalAccumulation is 2, 3 or 4, which the USO gate itself certifies as row-uniform
at any GSU (ContractionSolution.cpp:7316-7327).

Method, with no rebuild. For each shape it enumerates the admissible solutions
(`--algo_method heuristic --requested_solution -1 --print_kernel_info`), parses the MT / SU /
GSU / GSUC tokens out of each kernel name, and looks for a pair that shares a macro-tile and
DepthU but differs in GSU:

    incumbent : MT m, GSU 1,  a live StaggerU         -> arms `base` and `su0`
    candidate : MT m, GSU>1 or -1 (auto), GSUC 0      -> arm `gsuB`, run with StaggerU forced 0

Same tile, same algorithm, different GSU: a codegen difference, not a different algorithm, and
NOT the kernel substitution rejected in notes/decisions.md -- the comparison is reported as what
it is (a same-tile GSU variant) rather than as a same-code-object change like option A.

Arms, ABBA, all on the same binary and library:
    base : incumbent, stagger as shipped                 (the parity target)
    su0  : incumbent, TENSILE_FIXED_STAGGERU=0           (the uso:mandatory cost)
    gsuB : candidate, TENSILE_FIXED_STAGGERU=0           (option B)

KNOWN DEFECT, found by running it (notes/graph-delta.md section 7): the "same macro-tile,
different GSU" pairing is too loose. Admissible solutions that share a macro-tile routinely
differ in MIWT / StoreVectorWidth / CLR / EPS / PGR as well, so the pair is a different KERNEL,
not the same kernel with GSU changed -- and the candidates it picks carry GlobalSplitU=-1, whose
resolved GSU is not recorded and may well be 1. Its output is NOT a measurement of option B.
Fixing it needs either a build with one solution regenerated at GSU>1 (everything else held), or
at minimum TENSILE_AUTO_GSU_ALGO=1 to record the resolved GSU per arm.

MUST be run through orchestration/gpu-lock.sh.
"""
import argparse
import csv
import os
import re
import statistics as st
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
import graph_delta as gd  # noqa: E402

BENCH = os.environ.get("BENCH_BIN",
                       os.path.expanduser("~/pt-build/gfx1201/release/clients/hipblaslt-bench"))
SHAPES = [
    ("llama3-8b-q", 4096, 4096),
    ("llama3-8b-kv", 4096, 1024),
    ("llama3-8b-gateup", 4096, 14336),
]
MT_RE = re.compile(r"_MT(\d+)x(\d+)x(\d+)")
TOKRE = {k: re.compile(r"_%s(n?\d+)" % k) for k in ("SU", "SUM", "SUS", "GSU", "GSUC")}


def tok(name, key):
    m = TOKRE[key].search(name)
    if not m:
        return None
    v = m.group(1)
    return -int(v[1:]) if v.startswith("n") else int(v)


def enumerate_solutions(nout, tokens, k, iters):
    cmd = [BENCH, "--transA", "T", "--transB", "N", "-m", str(nout), "-n", str(tokens),
           "-k", str(k), "--precision", "f16_r", "--compute_type", "f32_r",
           "--algo_method", "heuristic", "--requested_solution", "-1",
           "--iters", str(iters), "--cold_iters", "2", "--print_kernel_info"]
    p = subprocess.run(cmd, capture_output=True, text=True, timeout=2400)
    out = []
    for line in p.stdout.splitlines():
        s = line.strip()
        if s.startswith("--Solution index:"):
            out.append({"idx": s.split(":", 1)[1].strip()})
        elif s.startswith("--Solution name:") and out:
            out[-1]["name"] = s.split(":", 1)[1].strip()
    return [d for d in out if "name" in d]


def run_one(nout, tokens, k, si, su0, measure=150):
    env = dict(os.environ)
    env.pop("TENSILE_FIXED_STAGGERU_MAPPING", None)
    if su0:
        env["TENSILE_FIXED_STAGGERU"] = "0"
    else:
        env.pop("TENSILE_FIXED_STAGGERU", None)
    cmd = [BENCH, "-m", str(nout), "-n", str(tokens), "-k", str(k),
           "--transA", "T", "--transB", "N", "--precision", "f16_r",
           "--compute_type", "f32_r", "--algo_method", "index", "--solution_index", str(si),
           "--adaptive", "--adaptive_measure_time", str(measure),
           "--adaptive_max_measure_time", "400"]
    p = subprocess.run(cmd, env=env, capture_output=True, text=True, timeout=600)
    hdr = data = None
    for line in p.stdout.splitlines():
        if line.startswith("[0]:"):
            hdr = [h.strip() for h in line.split(":", 1)[1].split(",")]
        elif hdr and line.startswith("    "):
            data = [d.strip() for d in line.strip().split(",")]
            break
    if not hdr or not data:
        return None
    def pick(*names):
        for n in names:
            if n in hdr and hdr.index(n) < len(data):
                return data[hdr.index(n)]
        return ""
    try:
        return (float(pick("mean_us", "us")), float(pick("min_us")),
                float(pick("cv") or 1), pick("status"))
    except ValueError:
        return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--tokens", type=int, default=128)
    ap.add_argument("--reps", type=int, default=4)
    ap.add_argument("--iters", type=int, default=6)
    a = ap.parse_args()

    rows = []
    for name, K, NOUT in SHAPES:
        sols = enumerate_solutions(NOUT, a.tokens, K, a.iters)
        if not sols:
            print(f"{name}: no solutions enumerated", file=sys.stderr)
            continue
        incumbents, cands = {}, {}
        for s in sols:
            m = MT_RE.search(s["name"])
            if not m:
                continue
            mt = tuple(int(x) for x in m.groups())
            gsu, gsuc, su = tok(s["name"], "GSU"), tok(s["name"], "GSUC"), tok(s["name"], "SU")
            if gsu == 1 and su and gd.effective_su(
                    su, gd.stride_shift(tok(s["name"], "SUS"), mt[2], 2), K, mt[2]) >= 2:
                incumbents.setdefault(mt, s)
            elif gsu is not None and gsu != 1 and gsuc == 0:
                cands.setdefault(mt, s)
        pair = next(((mt, incumbents[mt], cands[mt]) for mt in incumbents if mt in cands), None)
        if pair is None:
            print(f"{name} t={a.tokens}: no same-tile (GSU=1, GSU!=1 & GSUC=0) pair among "
                  f"{len(sols)} admissible solutions -- option B is not reachable here "
                  f"without a build")
            continue
        mt, inc, cand = pair
        print(f"{name} t={a.tokens} MT{mt[0]}x{mt[1]}x{mt[2]}")
        print(f"  incumbent {inc['idx']}  {inc['name']}")
        print(f"  candidate {cand['idx']}  {cand['name']}")
        arms = [("base", inc["idx"], False), ("su0", inc["idx"], True),
                ("gsuB", cand["idx"], True), ("gsuB", cand["idx"], True),
                ("su0", inc["idx"], True), ("base", inc["idx"], False)]
        for rep in range(1, a.reps + 1):
            for arm, si, su0 in arms:
                r = run_one(NOUT, a.tokens, K, si, su0)
                rows.append({"shape": name, "K": K, "N_out": NOUT, "tokens": a.tokens,
                             "MT": "x".join(map(str, mt)), "rep": rep, "arm": arm,
                             "solution_index": si,
                             "mean_us": r[0] if r else "", "min_us": r[1] if r else "",
                             "cv": r[2] if r else "", "status": r[3] if r else ""})
            print(f"  rep {rep} done")

    if not rows:
        print("nothing measured", file=sys.stderr)
        return 1
    with open(a.out, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    print(f"\nwrote {a.out} ({len(rows)} rows)\n")

    import collections
    by = collections.defaultdict(lambda: collections.defaultdict(list))
    for r in rows:
        if r["mean_us"] != "" and float(r["cv"]) <= 0.20:
            by[r["shape"]][r["arm"]].append(float(r["mean_us"]))
    print(f"{'shape':<20} {'base us':>9} {'su0':>9} {'gsuB':>9}")
    for sh, arms in sorted(by.items()):
        if "base" not in arms:
            continue
        b = st.median(arms["base"])
        def d(k):
            return f"{100*(st.median(arms[k])-b)/b:+8.2f}%" if arms.get(k) else "       --"
        print(f"{sh:<20} {b:>9.1f} {d('su0'):>9} {d('gsuB'):>9}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
