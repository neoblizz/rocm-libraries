#!/usr/bin/env python3
# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT
"""
Usage: staggeru_effective.py [--logic-root DIR] [--arch ARCH ...] [--out DIR] [--quiet]

Compute, per shipped problem-size entry, the StaggerU the kernel would *actually*
apply after the device-side clamp -- the "Class 0" question from
polymorphic-tensile/notes/staggeru.md section 6.2.

A solution's logic YAML carries StaggerU, but the kernel clamps it down to what
the problem's K dimension can support. From KernelWriterAssembly.py:8504-8521:

    currentStaggerU = StaggerU & 0xFF
    if PrefetchGlobalRead >= 3 and OrigLoopCounter <= PGR-1:
        currentStaggerU = 0
    while OrigLoopCounter < (currentStaggerU << strideShift):
        currentStaggerU >>= 1                       # step down to smaller stagger
    StaggerUIter = (currentStaggerU - 1) if currentStaggerU >= 1 else 0

StaggerUIter is the mask AND-ed with the workgroup id, so when currentStaggerU
reaches 0 or 1 every workgroup starts at offset 0: the stagger is **inert**, and
converting that solution to StaggerU=0 cannot change a single bit of the result
or a single memory access. Those size entries need no benchmarking.

OrigLoopCounter is the per-workgroup unroll-loop trip count
(KernelWriterAssembly.py:10107-10115):

    loopCounter    = floor(K / DepthU)              # _calculateOrdinaryLoopNumIter:9852-9861
    OrigLoopCounter = floor(loopCounter / GSU)      # calculateLoopNumIterGsu:9799-9817
                                                    # (+1 for the first K%GSU workgroups)

So, with StaggerU >= 2, the stagger is inert exactly when

    OrigLoopCounter < 2 << strideShift

**Direction of the approximations** (all chosen so the reported inert fraction is
a LOWER bound, i.e. the plan is never flattered):

  - GSU: shipped logic often carries GSU -1 (runtime/auto). Larger GSU means a
    smaller OrigLoopCounter means *more* inert, so unknown/auto GSU is scored as
    GSU=1, the least-inert case.
  - The +1 that the first K%GSU workgroups get is ignored (it can only make a
    borderline entry non-inert, and it applies to a minority of workgroups).
  - The PGR>=3 extra zeroing is applied where PrefetchGlobalRead is known; it can
    only add inert entries, and no RDNA solution in this tree uses PGR>=3.
  - Entries whose solution is missing DepthU or _staggerStrideShift are counted
    as "unknown", never as inert.

Outputs (under --out):
  effective_per_arch.json  per-arch counts + the K/DepthU histogram
  effective_summary.md     markdown tables for the note
"""

import argparse
import json
import os
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

RE_SOL_START = re.compile(r"^(?P<pre>(?:- |  )*)- (?P<k>[A-Za-z_0-9]+): (?P<v>.*)$")
RE_SOL_KV = re.compile(r"^(?P<ind>\s+)(?P<k>[A-Za-z_][A-Za-z_0-9]*): (?P<v>.*)$")
# A problem-size row: a bare list of >=4 integers under one or two sequence dashes.
RE_SIZE_ROW = re.compile(r"^[\s-]*\[\s*(\d+(?:\s*,\s*\d+){3,})\s*\]\s*$")
# "- [12, 0.93]": (solutionIndex, efficiency)
RE_MAP_ENTRY = re.compile(r"^\s+- \[(\d+), [-\d.eE+]+\]\s*$")

WANTED = {
    "StaggerU", "StaggerUStride", "StaggerUMapping", "_staggerStrideShift",
    "DepthU", "GlobalSplitU", "PrefetchGlobalRead", "SolutionIndex",
    "SolutionNameMin", "SolutionUID", "MacroTile0", "MacroTile1",
}


def scalar(text):
    t = text.strip()
    if t in ("true", "True"):
        return True
    if t in ("false", "False"):
        return False
    if t in ("null", "~", ""):
        return None
    try:
        return int(t)
    except ValueError:
        pass
    try:
        return float(t)
    except ValueError:
        pass
    return t.strip("'")


def parse(path):
    """Return (solutions in file order, list of (sizes, position into that list)).

    sizes is the raw problem-size row, [M, N, batch, K, (leading dims...)].
    """
    blocks, cur, key_indent = [], None, None
    defaults, in_defaults = {}, False
    pairs, last_sizes = [], None

    def take(d, k, v):
        if k in WANTED:
            d[k] = scalar(v)

    def close():
        nonlocal cur, key_indent
        if cur is not None:
            blocks.append(cur)
        cur, key_indent = None, None

    with open(path, "r", errors="replace") as fh:
        for line in fh:
            line = line.rstrip("\n")
            if in_defaults:
                m = RE_SOL_KV.match(line)
                if m and len(m.group("ind")) == 2:
                    take(defaults, m.group("k"), m.group("v"))
                    continue
                if line.strip() and len(line) - len(line.lstrip()) == 0:
                    in_defaults = False
                else:
                    continue
            if line.startswith("DefaultSolution:"):
                in_defaults = True
                close()
                continue
            m = RE_SOL_START.match(line)
            if m:
                close()
                cur = {}
                key_indent = len(m.group("pre")) + 2
                take(cur, m.group("k"), m.group("v"))
                continue
            if cur is not None:
                m = RE_SOL_KV.match(line)
                if m and len(m.group("ind")) == key_indent:
                    take(cur, m.group("k"), m.group("v"))
                    continue
                indent = len(line) - len(line.lstrip())
                if line.strip() and indent < key_indent:
                    close()
                else:
                    continue
            m = RE_SIZE_ROW.match(line)
            if m:
                # [M, N, batch, K, (leading dims...)]
                last_sizes = [int(x) for x in m.group(1).split(",")]
                continue
            m = RE_MAP_ENTRY.match(line)
            if m and last_sizes is not None:
                pairs.append((last_sizes, int(m.group(1))))
    close()

    # The size table indexes solutions by POSITION in the Solutions sequence, not by
    # the SolutionIndex field. In the older layouts the two coincide, but the
    # logic-corpus files (gfx1170/gfx1171) carry sparse global SolutionIndex ids
    # (0..516 over 176 solutions) while their ExactLogic indices stay within
    # [0, len(Solutions)-1]. Keying on SolutionIndex silently loses ~15% of entries there.
    sols = [
        ({**defaults, **b} if defaults else b)
        for b in blocks
        if "SolutionNameMin" in b or "SolutionUID" in b
    ]
    return sols, pairs


def effective_staggeru(k, sol):
    """Return (effective StaggerU, reason) for one size entry, or (None, why)."""
    su = sol.get("StaggerU") or 0
    if su == 0:
        return 0, "already_su0"
    depthu = sol.get("DepthU")
    shift = sol.get("_staggerStrideShift")
    if not depthu or shift is None:
        return None, "unknown_params"
    gsu = sol.get("GlobalSplitU")
    # GSU <= 0 means runtime/auto; GSU=1 is the least-inert assumption.
    gsu = gsu if isinstance(gsu, int) and gsu > 0 else 1
    loop_counter = (k // depthu) // gsu
    pgr = sol.get("PrefetchGlobalRead")
    if isinstance(pgr, int) and pgr >= 3 and loop_counter <= pgr - 1:
        return 0, "pgr3_zeroed"
    cur = su
    while cur >= 1 and loop_counter < (cur << shift):
        cur >>= 1
    return cur, "clamped"


def survey(logic_root, archs, quiet):
    out = {}
    for arch in archs:
        adir = logic_root / arch
        if not adir.is_dir():
            print(f"warn: no such arch dir: {adir}", file=sys.stderr)
            continue
        agg = {
            "arch": arch,
            "entries": 0,
            "entries_su0_solution": 0,   # solution already ships StaggerU 0
            "entries_inert": 0,          # effective stagger <= 1 -> no stagger applied
            "entries_active": 0,         # effective stagger >= 2 -> stagger really happens
            "entries_unknown": 0,
            # Of the unknowns, those whose solution does declare StaggerU != 0. Tracked
            # separately so the totals reconcile exactly against staggeru_stats.py, whose
            # "entries -> SU!=0" counts them (it needs only the solution's StaggerU, not
            # the DepthU/strideShift this tool also requires).
            "entries_unknown_on_staggered": 0,
            "effective_dist": Counter(),
            "declared_vs_effective": Counter(),
            "active_by_depthu": Counter(),
            "active_by_shift": Counter(),
            "inert_k_hist": Counter(),
            "active_k_hist": Counter(),
            "files": 0,
            "files_no_pairs": 0,
        }
        for fp in sorted(adir.rglob("*.yaml")):
            agg["files"] += 1
            sols, pairs = parse(fp)
            if not pairs:
                agg["files_no_pairs"] += 1
                continue
            for sizes, idx in pairs:
                k = sizes[3]
                sol = sols[idx] if 0 <= idx < len(sols) else None
                agg["entries"] += 1
                if sol is None:
                    agg["entries_unknown"] += 1
                    continue
                eff, why = effective_staggeru(k, sol)
                if eff is None:
                    agg["entries_unknown"] += 1
                    if sol.get("StaggerU"):
                        agg["entries_unknown_on_staggered"] += 1
                    continue
                declared = sol.get("StaggerU") or 0
                if declared == 0:
                    agg["entries_su0_solution"] += 1
                    continue
                agg["effective_dist"][str(eff)] += 1
                agg["declared_vs_effective"][f"{declared}->{eff}"] += 1
                kb = f"{1 << (k.bit_length() - 1)}" if k > 0 else "0"
                if eff <= 1:
                    agg["entries_inert"] += 1
                    agg["inert_k_hist"][kb] += 1
                else:
                    agg["entries_active"] += 1
                    agg["active_k_hist"][kb] += 1
                    agg["active_by_depthu"][str(sol.get("DepthU"))] += 1
                    agg["active_by_shift"][str(sol.get("_staggerStrideShift"))] += 1
        staggered = agg["entries_inert"] + agg["entries_active"]
        agg["staggered_solution_entries"] = staggered
        if not quiet:
            p = "n/a" if not staggered else f"{100*agg['entries_inert']/staggered:.1f}%"
            print(
                f"{arch}: entries={agg['entries']} on-SU!=0-solution={staggered} "
                f"inert={agg['entries_inert']} ({p}) active={agg['entries_active']} "
                f"unknown={agg['entries_unknown']}",
                file=sys.stderr,
            )
        out[arch] = agg
    return out


def jsonable(agg):
    return {k: (dict(v.most_common()) if isinstance(v, Counter) else v) for k, v in agg.items()}


def pct(n, d):
    return "n/a" if not d else f"{100.0 * n / d:.1f}%"


def write_summary(per_arch, out_dir):
    L = ["# Effective StaggerU after the device-side clamp, per shipped size entry", "",
         "`inert` = the kernel's clamp drives StaggerU to 0 or 1, so every workgroup starts at",
         "offset 0 and converting the solution to StaggerU=0 is a provable no-op (Class 0).",
         "`active` = the stagger really happens and the entry is a benchmark candidate.", "",
         "| arch | size entries | on a SU!=0 solution | inert | inert % | active | active % | unknown |",
         "|---|--:|--:|--:|--:|--:|--:|--:|"]
    for a, g in per_arch.items():
        s = g["staggered_solution_entries"]
        L.append(f"| {a} | {g['entries']} | {s} | {g['entries_inert']} | {pct(g['entries_inert'], s)} "
                 f"| {g['entries_active']} | {pct(g['entries_active'], s)} | {g['entries_unknown']} |")
    L.append("")
    for a, g in per_arch.items():
        L += [f"## {a}", "",
              f"- effective StaggerU distribution: "
              + ", ".join(f"`{k}`:{v}" for k, v in g["effective_dist"].most_common(10)),
              f"- declared -> effective: "
              + ", ".join(f"`{k}`:{v}" for k, v in g["declared_vs_effective"].most_common(10)),
              f"- active entries by DepthU: "
              + ", ".join(f"`{k}`:{v}" for k, v in g["active_by_depthu"].most_common(8)),
              f"- active entries by _staggerStrideShift: "
              + ", ".join(f"`{k}`:{v}" for k, v in g["active_by_shift"].most_common(8)),
              f"- active entries by K (rounded down to a power of 2): "
              + ", ".join(f"`{k}`:{v}" for k, v in sorted(g["active_k_hist"].items(), key=lambda x: int(x[0]))),
              f"- inert entries by K (rounded down to a power of 2): "
              + ", ".join(f"`{k}`:{v}" for k, v in sorted(g["inert_k_hist"].items(), key=lambda x: int(x[0]))),
              ""]
    (out_dir / "effective_summary.md").write_text("\n".join(L))


DEFAULT_ARCHS = ["gfx1103", "gfx1150", "gfx1151", "gfx1152", "gfx1153",
                 "gfx1170", "gfx1171", "gfx1200", "gfx1201", "navi31", "navi32", "navi33"]


def main():
    here = Path(__file__).resolve()
    repo = here.parents[2]
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--logic-root", type=Path, default=repo
                    / "projects/hipblaslt/library/src/amd_detail/rocblaslt/src/Tensile/Logic/asm_full")
    ap.add_argument("--out", type=Path, default=Path(os.path.expanduser("~/pt-data/staggeru")))
    ap.add_argument("--arch", action="append", default=None)
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args()

    if not args.logic_root.is_dir():
        sys.exit(f"logic root not found: {args.logic_root}")
    args.out.mkdir(parents=True, exist_ok=True)
    per_arch = survey(args.logic_root, args.arch or DEFAULT_ARCHS, args.quiet)
    (args.out / "effective_per_arch.json").write_text(
        json.dumps({a: jsonable(g) for a, g in per_arch.items()}, indent=1))
    write_summary(per_arch, args.out)
    print(f"wrote {args.out}/effective_per_arch.json, effective_summary.md")


if __name__ == "__main__":
    main()
