#!/usr/bin/env python3
# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT
"""
Usage:
  uso_predictor.py score  --raw-glob 'PATTERN' [--mt-n-min N]
  uso_predictor.py decide --N TOKENS --mt-n-min MT [--axis col|row] [--M M] [--mt-m-min MT]

The graph-structure predictor for "does this (problem, solution) pair need USO", and a scorer
that checks it against measured per-solution harness output.

THE RULE (notes/uniform-summation-order.md Q3, restated as graph structure). The stagger is a
per-macro-tile offset of the K loop, selected by the StaggerUMapping node: mapping 0 varies the
offset along M, mapping 1 along N. An axis can only disagree with itself if it spans more than
one macro-tile, so

    column clause breaks  <=>  a stagger is issued  AND  mapping == 1  AND  ceil(N / MT_N) >= 2
    row    clause breaks  <=>  a stagger is issued  AND  mapping == 0  AND  ceil(M / MT_M) >= 2

For a POLICY the per-solution MT is not known in advance (selection happens inside the library),
so the policy must be conservative over the admissible set: enable USO if ANY admissible solution
could break the axis, i.e. use the SMALLEST admissible MT along that axis.

    policy: enable USO  <=>  ceil(axis_extent / MT_min_along_axis) >= 2
                        <=>  axis_extent > MT_min_along_axis

This is why the threshold matters. Round 1 proposed "tokens >= 128 for TN nn.Linear", which is
what the rule gives for MT_N_min = 64 -- but 64 was only the smallest MT_N among the first 60
algos it sampled, not among the admissible set. `score` exists to settle that empirically.

The `score` mode parses the harness's per-solution lines

    ALGO <index> <distinct> of <total> first_diff=<i> hash=<h> name=<kernel ... _MT<m>x<n>x<k>_ ...>

and reports, per token count, how the per-solution rule does: how many solutions it predicts
break vs actually break, and -- the number that decides policy safety -- the count of
MISSES (predicted uniform, actually non-uniform).
"""

import argparse
import collections
import glob
import math
import os
import re
import sys

ALGO_RE = re.compile(
    r"^ALGO (\d+) (\d+) of (\d+) first_diff=(-?\d+) hash=\S+(?: col0=\S+)? name=(\S+)")
MT_RE = re.compile(r"_MT(\d+)x(\d+)x(\d+)_")
# thr_<a>_<b>_<d>_<fill>_N<n>_uso<u>_<layout>_<M>x<K>.txt
NAME_RE = re.compile(
    r"thr_(?P<a>[^_]+)_(?P<b>[^_]+)_(?P<d>[^_]+)_(?P<fill>narrow|wide)"
    r"_N(?P<N>\d+)_uso(?P<uso>\d+)_(?P<layout>\w+)_(?P<M>\d+)x(?P<K>\d+)\.txt$")


def breaks(axis_extent, mt_axis):
    """Per-solution rule: the axis spans >= 2 macro-tiles."""
    return math.ceil(axis_extent / mt_axis) >= 2


def parse_raw(path):
    """Yield (solution_index, mt_m, mt_n, mt_k, distinct, axis_count) per ALGO line."""
    with open(path) as fh:
        for line in fh:
            m = ALGO_RE.match(line)
            if not m:
                continue
            kernel = m.group(5)
            mt = MT_RE.search(kernel)
            if not mt:
                continue
            yield (int(m.group(1)), int(mt.group(1)), int(mt.group(2)), int(mt.group(3)),
                   int(m.group(2)), int(m.group(3)))


def cmd_score(args):
    files = sorted(glob.glob(os.path.expanduser(args.raw_glob)))
    if not files:
        sys.exit(f"no files matched {args.raw_glob}")

    # cells[(types, fill, N)] = list of (idx, mt_n, distinct)
    cells = collections.OrderedDict()
    for p in files:
        meta = NAME_RE.search(os.path.basename(p))
        if not meta or meta.group("uso") != "0":
            continue  # the predictor describes the mode-OFF behaviour
        key = (f"{meta.group('a')}/{meta.group('b')}->{meta.group('d')}",
               meta.group("fill"), int(meta.group("N")))
        rows = [(i, n, d) for (i, _m, n, _k, d, _ax) in parse_raw(p)]
        # Every repeat prints its own ALGO line and every one is scored. A format drift (the
        # col0 field, round 2 of pt/codex-review) once parsed 782 lines as 0; fail loudly instead.
        with open(p) as fh:
            algo_lines = sum(1 for line in fh if line.startswith("ALGO "))
        if len(rows) != algo_lines:
            sys.exit(f"{p}: parsed {len(rows)} of {algo_lines} ALGO lines")
        if rows:
            cells.setdefault(key, []).extend(rows)

    if not cells:
        sys.exit("no mode-off cells with parseable ALGO lines")

    print(f"{'types':<18} {'fill':<7} {'N':>5} {'algos':>6} {'MTn_min':>8} "
          f"{'pred_brk':>9} {'act_brk':>8} {'miss':>5} {'false+':>7}")
    total_miss = 0
    for (types, fill, N), rows in cells.items():
        mt_min = min(n for _i, n, _d in rows)
        pred = act = miss = false_pos = 0
        for _i, mt_n, distinct in rows:
            p = breaks(N, mt_n)
            a = distinct > 1
            pred += p
            act += a
            if a and not p:
                miss += 1
            if p and not a:
                false_pos += 1
        total_miss += miss
        print(f"{types:<18} {fill:<7} {N:>5} {len(rows):>6} {mt_min:>8} "
              f"{pred:>9} {act:>8} {miss:>5} {false_pos:>7}")

    print()
    print(f"MISSES (predicted uniform but actually non-uniform): {total_miss}")
    print("A miss is a correctness failure of the rule: the policy would leave USO off on a "
          "GEMM whose equivalence actually breaks.")
    print("False positives are only a cost: USO enabled where it was not needed.")


def cmd_decide(args):
    extent = args.N if args.axis == "col" else args.M
    mt_min = args.mt_n_min if args.axis == "col" else args.mt_m_min
    if extent is None or mt_min is None:
        sys.exit("need --N/--mt-n-min for col, or --M/--mt-m-min for row")
    on = breaks(extent, mt_min)
    print(f"axis={args.axis} extent={extent} MT_min={mt_min} "
          f"tiles={math.ceil(extent / mt_min)} -> USO {'ON' if on else 'OFF'}")
    return 0 if on else 1


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("score")
    s.add_argument("--raw-glob", required=True)
    s.add_argument("--mt-n-min", type=int)
    s.set_defaults(func=cmd_score)

    d = sub.add_parser("decide")
    d.add_argument("--axis", default="col", choices=["col", "row"])
    d.add_argument("--N", type=int)
    d.add_argument("--M", type=int)
    d.add_argument("--mt-n-min", type=int)
    d.add_argument("--mt-m-min", type=int)
    d.set_defaults(func=cmd_decide)

    args = ap.parse_args()
    sys.exit(args.func(args) or 0)


if __name__ == "__main__":
    main()
