#!/usr/bin/env python3
# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT
"""
Usage:
  uso_predictor.py score  --raw-glob 'PATTERN' [--reps R]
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

The `score` mode parses the harness's per-repeat lines (bench/gfx1201/rowcol_equivalence_harness.cpp;
the col0 field is present from the uso-column-mode build on, absent in older logs; both parse)

    ALGO <index> <distinct> of <total> first_diff=<i> hash=<h> [col0=<h>] name=<kernel ... _MT<m>x<n>x<k>_ ...>

and reports, per token count, how the per-solution rule does on EVERY repeat: how many records it
predicts break vs actually break, and -- the number that decides policy safety -- the count of
MISSES (predicted uniform, actually non-uniform). A repeat that differs from its own earlier
repeats is scored on its own, so a late-only break is a miss.

Completeness is checked before anything is scored, and is separate from the policy verdict: a log
that fails any check is rejected (exit 1, no table), whatever its misses. Per log:
  * the file name gives the cell (thr_<a>_<b>_<d>_<fill>_N<n>_uso<u>_<layout>_<M>x<K>.txt);
    logs with uso != 0 are skipped (the rule describes the mode-OFF behaviour);
  * every ALGO / ALGO_REFUSED / SUMMARY line parses exactly (16-digit hex hashes), and exactly one
    SUMMARY ends the log; its dtype, fill, layout, uso, M, K, N match the file name, mode is col;
  * every record has <total> == N, 1 <= distinct <= total, first_diff == -1 iff distinct == 1,
    otherwise 1 <= first_diff < total and distinct <= 1 + total - first_diff (columns
    0..first_diff-1 all hash like column 0, so at most the rest can add new values), and an
    _MT<m>x<n>x<k>_ kernel;
  * each solution's records are one contiguous block of exactly --reps repeats (the declared
    harness --repeat; default 1, the harness default) with one kernel name;
  * every ALGO_REFUSED carries a failure status (status or launch_status != 0; 0 is
    HIPBLAS_STATUS_SUCCESS), no solution is refused twice, and no refused solution has an ALGO
    line: the harness skips a solution the support check refuses and stops a solution's repeats
    at a refused launch, so a full block plus a refusal of the same index cannot come from one
    run (bench/gfx1201/rowcol_equivalence_harness.cpp, matmulIsAlgoSupported and launch branches);
  * SUMMARY ran/uniform/nonuniform equal the FIRST repeat of each solution (that is what the
    harness counts) and refused equals the ALGO_REFUSED lines.
"""

import argparse
import collections
import glob
import math
import os
import re
import sys

ALGO_RE = re.compile(
    r"ALGO (?P<index>\d+) (?P<distinct>\d+) of (?P<total>\d+) first_diff=(?P<first_diff>-?\d+) "
    r"hash=(?P<hash>[0-9a-f]{16})(?: col0=[0-9a-f]{16})? name=(?P<name>\S+)")
REFUSED_RE = re.compile(r"ALGO_REFUSED (?P<index>\d+) (?P<kind>status|launch_status)=(?P<status>-?\d+)")
SUMMARY_RE = re.compile(
    r"SUMMARY mode=(?P<mode>row|col) dtype=(?P<a>[^/\s]+)/(?P<b>[^/\s]+)/(?P<d>[^/\s]+) "
    r"layout=(?P<layout>\S+) uso=(?P<uso>-?\d+) fill=(?P<fill>\S+) M=(?P<M>\d+) K=(?P<K>\d+) "
    r"N=(?P<N>\d+) ran=(?P<ran>\d+) uniform=(?P<uniform>\d+) nonuniform=(?P<nonuniform>\d+) "
    r"refused=(?P<refused>\d+)")
MT_RE = re.compile(r"_MT(\d+)x(\d+)x(\d+)_")
# thr_<a>_<b>_<d>_<fill>_N<n>_uso<u>_<layout>_<M>x<K>.txt
NAME_RE = re.compile(
    r"thr_(?P<a>[^_]+)_(?P<b>[^_]+)_(?P<d>[^_]+)_(?P<fill>narrow|wide)"
    r"_N(?P<N>\d+)_uso(?P<uso>\d+)_(?P<layout>\w+)_(?P<M>\d+)x(?P<K>\d+)\.txt$")


class Invalid(Exception):
    """A log that is incomplete, inconsistent or malformed."""


def breaks(axis_extent, mt_axis):
    """Per-solution rule: the axis spans >= 2 macro-tiles."""
    return math.ceil(axis_extent / mt_axis) >= 2


def read_log(path, reps):
    """Validate one harness log (see the module docstring) and return its cell key and blocks.

    blocks: [(solution_index, [(mt_n, distinct, hash), ... one per repeat])] in log order.
    Raises Invalid with the first defect found.
    """
    meta = NAME_RE.search(os.path.basename(path))
    if not meta:
        raise Invalid("file name is not thr_<a>_<b>_<d>_<fill>_N<n>_uso<u>_<layout>_<M>x<K>.txt")
    algos, refused, summary = [], [], None
    with open(path) as fh:
        for number, line in enumerate(fh, 1):
            line = line.rstrip("\r\n")
            if line.startswith("ALGO_REFUSED"):
                pattern, sink = REFUSED_RE, refused
            elif line.startswith("ALGO"):
                pattern, sink = ALGO_RE, algos
            elif line.startswith("SUMMARY"):
                pattern, sink = SUMMARY_RE, None
            else:
                continue
            m = pattern.fullmatch(line)
            if not m:
                raise Invalid(f"line {number}: malformed {line[:72]!r}")
            if summary is not None:
                raise Invalid(f"line {number}: {line.split()[0]} after the SUMMARY")
            if sink is None:
                summary = m
            else:
                sink.append(m)
    if summary is None:
        raise Invalid("no SUMMARY line")
    for field in ("a", "b", "d", "fill", "layout", "uso", "M", "K", "N"):
        if summary[field] != meta[field]:
            raise Invalid(f"SUMMARY {field}={summary[field]}, the file name says {meta[field]}")
    if summary["mode"] != "col":
        raise Invalid("SUMMARY mode=row; the rule scored here is the column clause")
    n = int(summary["N"])
    blocks = []
    for m in algos:
        index, distinct = int(m["index"]), int(m["distinct"])
        total, first_diff = int(m["total"]), int(m["first_diff"])
        mt = MT_RE.search(m["name"])
        if not mt:
            raise Invalid(f"ALGO {index}: no _MT<m>x<n>x<k>_ in the kernel name")
        if total != n:
            raise Invalid(f"ALGO {index}: {total} columns, SUMMARY N={n}")
        if not 1 <= distinct <= total:
            raise Invalid(f"ALGO {index}: {distinct} distinct of {total}")
        if (distinct == 1) != (first_diff == -1) or (first_diff != -1 and not 1 <= first_diff < total):
            raise Invalid(f"ALGO {index}: first_diff={first_diff} contradicts {distinct} distinct of {total}")
        if first_diff > 0 and distinct > 1 + total - first_diff:
            raise Invalid(f"ALGO {index}: {distinct} distinct of {total} with first_diff={first_diff} "
                          f"(at most {1 + total - first_diff}: columns 0..{first_diff - 1} share one hash)")
        record = (int(mt.group(2)), distinct, m["hash"], m["name"])
        if blocks and blocks[-1][0] == index:
            blocks[-1][1].append(record)
        else:
            blocks.append((index, [record]))
    seen = collections.Counter(index for index, _ in blocks)
    split = sorted(index for index, count in seen.items() if count > 1)
    if split:
        raise Invalid(f"solution(s) {split[:5]} appear in more than one block")
    for index, records in blocks:
        if len(records) != reps:
            raise Invalid(f"solution {index}: {len(records)} repeats, {reps} declared (--reps)")
        if len({name for *_x, name in records}) != 1:
            raise Invalid(f"solution {index}: the kernel name changes between repeats")
    for m in refused:
        if int(m["status"]) == 0:
            raise Invalid(f"ALGO_REFUSED {m['index']}: {m['kind']}=0 is the success status")
    twice = sorted(i for i, c in collections.Counter(int(m["index"]) for m in refused).items() if c > 1)
    if twice:
        raise Invalid(f"solution(s) {twice[:5]} refused more than once")
    both = sorted({int(m["index"]) for m in refused} & set(seen))
    if both:
        raise Invalid(f"solution(s) {both[:5]} refused (support check or launch) and also run")
    first = [records[0][1] for _index, records in blocks]
    counts = {"ran": len(blocks), "uniform": sum(d == 1 for d in first),
              "nonuniform": sum(d > 1 for d in first), "refused": len(refused)}
    for field, value in counts.items():
        if int(summary[field]) != value:
            raise Invalid(f"SUMMARY {field}={summary[field]}, the records give {value} "
                          f"(first repeat of each solution; refused = ALGO_REFUSED lines)")
    key = (f"{meta['a']}/{meta['b']}->{meta['d']}", meta["fill"], n)
    return key, [(index, [r[:3] for r in records]) for index, records in blocks]


def cmd_score(args):
    if args.reps < 1:
        sys.exit("--reps must be >= 1")
    files = sorted(glob.glob(os.path.expanduser(args.raw_glob)))
    if not files:
        sys.exit(f"no files matched {args.raw_glob}")

    # Validate every log before printing anything: a rejected log must not leave a table that
    # looks complete. cells[(types, fill, N)] = [(idx, [(mt_n, distinct, hash) per repeat])]
    cells = collections.OrderedDict()
    errors, skipped, logs = [], 0, 0
    for p in files:
        meta = NAME_RE.search(os.path.basename(p))
        if meta and meta.group("uso") != "0":
            skipped += 1
            continue  # the predictor describes the mode-OFF behaviour
        try:
            key, blocks = read_log(p, args.reps)
        except Invalid as e:
            errors.append(f"{p}: {e}")
            continue
        logs += 1
        cells.setdefault(key, []).extend(blocks)
    if errors:
        for e in errors:
            print(f"REJECTED {e}", file=sys.stderr)
        sys.exit(f"{len(errors)} of {len(files)} logs rejected; nothing scored")
    if not any(cells.values()):
        sys.exit("no mode-off log with a solution that ran")

    print(f"{'types':<18} {'fill':<7} {'N':>5} {'records':>7} {'MTn_min':>8} "
          f"{'pred_brk':>9} {'act_brk':>8} {'miss':>5} {'false+':>7}")
    total_miss = solutions = drifting = 0
    for (types, fill, N), blocks in cells.items():
        if not blocks:
            continue
        rows = [record for _index, records in blocks for record in records]
        mt_min = min(n for n, _d, _h in rows)
        pred = act = miss = false_pos = 0
        for mt_n, distinct, _hash in rows:
            p = breaks(N, mt_n)
            a = distinct > 1
            pred += p
            act += a
            if a and not p:
                miss += 1
            if p and not a:
                false_pos += 1
        total_miss += miss
        solutions += len(blocks)
        drifting += sum(len({h for _n, _d, h in records}) > 1 for _index, records in blocks)
        print(f"{types:<18} {fill:<7} {N:>5} {len(rows):>7} {mt_min:>8} "
              f"{pred:>9} {act:>8} {miss:>5} {false_pos:>7}")

    print()
    print(f"Evidence: {logs} logs ({skipped} with uso != 0 skipped), {solutions} solutions x "
          f"{args.reps} declared repeats, every repeat scored; all completeness checks passed.")
    print(f"Solutions whose repeats differ in D hash: {drifting} (each differing repeat is scored).")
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
    s.add_argument("--reps", type=int, default=1,
                   help="repeats per solution the run declared (the harness --repeat; default 1, "
                        "the harness default). Every solution must have exactly this many.")
    s.add_argument("--mt-n-min", type=int, help="unused by score (kept for old command lines)")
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
