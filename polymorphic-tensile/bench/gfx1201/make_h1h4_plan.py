#!/usr/bin/env python3
# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT
"""Usage: make_h1h4_plan.py --lists DIR --out PLAN.csv [--k 4096 --n 4096]

Generates the hypothesis-H1..H4 plan for bench/gfx1201/invariance_sweep.sh from the solution
lists produced by `invariance_harness --list` (one file per M, named k<K>_n<N>_m<M>_uso1.txt).

Picks solutions by *signature* (tools/sig_parse.py) rather than by hand, so the pairs tested are
a systematic walk of the only two signature fields that vary on gfx1201 f16 -- DepthU and
GlobalSplitU -- crossed with a wide spread of macro-tiles, which is what H2 needs in order to
separate "macro-tile matters" from "DepthU matters".

Plan rows: exp,m,k,n,solution_index,uso
"""
import argparse
import collections
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "tools"))
from sig_parse import parse_name, read_list_file  # noqa: E402

# M values: the phase-1 grid plus deliberately awkward ones (3, 17, 100, 1000) that are not
# multiples of any shipped macro-tile N, so the last tile is a partial one.
M_SET = [1, 3, 16, 17, 100, 128, 512, 1000, 2048, 8192]
# Fixed M values at which the cross-solution panel runs.
PANEL_M = [512, 2048]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--lists", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--k", type=int, default=4096)
    ap.add_argument("--n", type=int, default=4096)
    args = ap.parse_args()

    # Solutions valid at every M in the phase-1 grid: only these can be pinned across the sweep.
    per_m = {}
    info = {}
    for m in [1, 16, 128, 512, 2048, 8192]:
        path = os.path.join(args.lists, f"k{args.k}_n{args.n}_m{m}_uso1.txt")
        rows = read_list_file(path)
        per_m[m] = {r[0] for r in rows}
        for idx, ws, sol in rows:
            info[idx] = (ws, sol)
    common = set.intersection(*per_m.values())

    by_key = collections.defaultdict(list)
    for idx in common:
        p = parse_name(info[idx][1])
        by_key[(p["depthu"], p["gsu"], p["mt0"], p["mt1"])].append(idx)

    def pick(depthu, gsu, mt0, mt1):
        v = by_key.get((depthu, gsu, mt0, mt1))
        return min(v) if v else None

    plan = []

    def add(exp, m, idx, uso):
        plan.append((exp, m, args.k, args.n, idx, uso))

    # ---- baseline: what the shipped library does on its own, with and without USO ----
    for m in M_SET:
        add("baseline-default", m, -1, -1)
        add("baseline-uso", m, -1, 1)

    # ---- H1: ONE pinned solution across every M, stagger as shipped vs clamped off by USO ----
    h1 = [
        pick(32, 1, 64, 64),      # the most populated signature
        pick(64, 1, 96, 128),     # phase-1's M=2048/8192 heuristic pick family
        pick(16, 1, 128, 128),    # smallest DepthU available at GSU=1
    ]
    for idx in filter(None, h1):
        for m in M_SET:
            add(f"h1-pin{idx}-default", m, idx, -1)
            add(f"h1-pin{idx}-uso", m, idx, 1)

    # ---- H2: many solutions at a fixed M. Same signature but very different macro-tile should
    # agree; different DepthU is the one signature field that can disagree. ----
    panel = []
    for depthu, mts in [
        (32, [(16, 16), (16, 128), (64, 64), (128, 128), (256, 256), (128, 16), (64, 256)]),
        (64, [(16, 16), (64, 64), (96, 128), (128, 64)]),
        (128, [(16, 16), (64, 64), (128, 64)]),
        (16, [(128, 128)]),
        (192, [(16, 16), (32, 64)]),   # 192 does NOT divide K=4096 -> a tail loop exists
        (256, [(16, 32)]),
    ]:
        for mt0, mt1 in mts:
            idx = pick(depthu, 1, mt0, mt1)
            if idx is not None:
                panel.append((depthu, mt0, mt1, idx))
    for depthu, mt0, mt1, idx in panel:
        for m in PANEL_M:
            add(f"h2-du{depthu}-mt{mt0}x{mt1}-uso", m, idx, 1)
        add(f"h2-du{depthu}-mt{mt0}x{mt1}-default", PANEL_M[0], idx, -1)

    # ---- H3: GlobalSplitU. GSU=-1 is "auto": calculateAutoGSU resolves it per launch from the
    # problem size, so its reduction order can change with M even though USO admits it
    # (GlobalAccumulation=MultipleBuffer is row-uniform within a launch). ----
    h3 = []
    for depthu, mt0, mt1 in [(32, 64, 64), (32, 128, 128), (64, 64, 64)]:
        idx = pick(depthu, -1, mt0, mt1)
        if idx is not None:
            h3.append((f"h3-autogsu-du{depthu}-mt{mt0}x{mt1}", idx))
    for key, idxs in by_key.items():
        if key[1] not in (1, -1) and key[1] is not None:
            h3.append((f"h3-gsu{key[1]}-du{key[0]}-mt{key[2]}x{key[3]}", min(idxs)))
    for exp, idx in h3:
        for m in M_SET:
            add(f"{exp}-uso", m, idx, 1)

    with open(args.out, "w") as f:
        f.write("exp,m,k,n,solution_index,uso\n")
        for row in plan:
            f.write(",".join(str(x) for x in row) + "\n")
    print(f"wrote {args.out}: {len(plan)} plan rows "
          f"({len(common)} solutions valid at every M; H2 panel = {len(panel)} solutions)")


if __name__ == "__main__":
    main()
