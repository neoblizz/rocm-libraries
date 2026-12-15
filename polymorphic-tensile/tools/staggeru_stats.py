#!/usr/bin/env python3
# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT
"""
Usage: staggeru_stats.py [--logic-root DIR] [--out DIR] [--arch ARCH ...] [--all] [--quiet]

Survey StaggerU / StaggerUStride / StaggerUMapping across the shipped hipBLASLt
TensileLite logic YAMLs, and correlate them with the other tuning parameters.

Defaults:
  --logic-root  projects/hipblaslt/library/src/amd_detail/rocblaslt/src/Tensile/Logic/asm_full
                (resolved relative to the repo root containing this tool)
  --out         ~/pt-data/staggeru
  --arch        the RDNA archs plus gfx950 (aquavanjaram is opt-in: it is ~3.4 GB)
  --all         every arch directory under the logic root

Outputs (under --out):
  solutions.csv       one row per (arch, logic file, solution)
  per_arch.json       per-arch aggregates + cross tabs
  summary.md          compact markdown tables, meant to be pasted into notes/

Why a hand-rolled line scanner instead of PyYAML: the shipped logic corpus is
several GB (gfx1200 alone is 633 MB), and these files are machine-emitted with a
fixed layout, so a streaming scan is ~100x cheaper than a real YAML parse.
The layout assumption is asserted per file; files that do not match are reported
in `skipped` rather than silently contributing wrong numbers.

Logic YAML layout (hipBLASLt / TensileLite "asm_full" library logic), top level
is a YAML sequence:
  [0] {MinimumRequiredVersion: ...}
  [1] scheduleName (arch)
  [2] architectureName
  [3] [Device ....]
  [4] ProblemType mapping
  [5] list of solutions   <- each solution is a flat mapping of parameter: value
  [6] index assignments
  [7] the problem-size -> [solutionIndex, efficiency] table
  ...
Inside [5] a new solution starts at a line beginning with "- - " (first) or
"  - " (subsequent); its parameters are the "    Key: value" lines that follow.
"""

import argparse
import csv
import json
import os
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

# Parameters kept per solution. Everything else in the YAML is dropped.
WANTED = [
    "StaggerU",
    "StaggerUStride",
    "StaggerUMapping",
    "_staggerStrideShift",
    "MacroTile0",
    "MacroTile1",
    "DepthU",
    "GlobalSplitU",
    "GlobalSplitUAlgorithm",
    "_GlobalAccumulation",
    "StreamK",
    "StreamKAtomic",
    "WorkGroupMapping",
    "WorkGroupMappingXCC",
    "PrefetchGlobalRead",
    "PrefetchLocalRead",
    "DirectToVgprA",
    "DirectToVgprB",
    "DirectToLdsA",
    "DirectToLdsB",
    "BufferLoad",
    "EnableMatrixInstruction",
    "LocalSplitU",
    "WavefrontSize",
    "NumThreads",
    "AssertSummationElementMultiple",
    "SolutionIndex",
    "SolutionNameMin",
    "SolutionUID",
    "CustomKernelName",
    "KernelLanguage",
]
WANTED_SET = set(WANTED)

# A sequence item that opens a mapping: "- - 1LDSBuffer: 1" / "  - BufferLoad: true".
RE_SOL_START = re.compile(r"^(?P<pre>(?:- |  )*)- (?P<k>[A-Za-z_0-9]+): (?P<v>.*)$")
# A continuation key of the mapping opened above, at the same column as its first key.
RE_SOL_KV = re.compile(r"^(?P<ind>\s+)(?P<k>[A-Za-z_][A-Za-z_0-9]*): (?P<v>.*)$")
RE_SUPPORT_CUSTOM_SU = re.compile(r"SupportCustomStaggerU:\s*(true|false)", re.I)
# "- [12, 0.93]" under a size row: (solutionIndex, efficiency)
RE_MAP_ENTRY = re.compile(r"^\s+- \[(\d+), [-\d.eE+]+\]\s*$")
# The problem-size row such a pair hangs under: a bare list of >=4 integers. Required as a
# gate, because RE_MAP_ENTRY also matches the two-element lists inside a solution mapping
# (e.g. "SFCWGM:" is followed by "  - [1, 1]" lines), which would otherwise be miscounted as
# size entries selecting solution 1.
RE_SIZE_ROW = re.compile(r"^[\s-]*\[\s*(\d+(?:\s*,\s*\d+){3,})\s*\]\s*$")

# File name: <arch>_Cijk_<A>_<B>_<types...>.yaml
RE_FNAME = re.compile(r"^(?P<arch>gfx\w+)_Cijk_(?P<a>A\w+?)_(?P<b>B\w+?)_(?P<rest>.*)\.yaml$")


def scalar(text):
    """Parse the small subset of YAML scalars these files use."""
    t = text.strip()
    if t in ("true", "True"):
        return True
    if t in ("false", "False"):
        return False
    if t in ("null", "~", ""):
        return None
    if t.startswith("'") and t.endswith("'"):
        return t[1:-1]
    try:
        return int(t)
    except ValueError:
        pass
    try:
        return float(t)
    except ValueError:
        pass
    return t


def transpose_tag(a_tok, b_tok):
    """Tensile tensor tokens -> the usual NN/NT/TN/TT shorthand.

    Ailk: A free index first  -> A not transposed ("N")
    Alik: A summation first   -> A transposed     ("T")
    Bljk: B summation first   -> B not transposed ("N")
    Bjlk: B free index first  -> B transposed     ("T")
    """
    at = "N" if a_tok.startswith("Ailk") else ("T" if a_tok.startswith("Alik") else "?")
    bt = "N" if b_tok.startswith("Bljk") else ("T" if b_tok.startswith("Bjlk") else "?")
    return at + bt


def parse_logic_file(path):
    """Yield (solutions, mapping_counter, note).

    solutions: list of dicts of the WANTED parameters (+ SupportCustomStaggerU).
    mapping_counter: Counter of solutionIndex over the problem-size table, i.e.
        how many shipped size entries select each solution.
    """
    blocks = []
    cur = None
    key_indent = None
    mapping = Counter()
    # Logic-corpus format only: a top-level "DefaultSolution:" mapping holds the
    # parameters every solution inherits, and each entry under "Solutions:" lists
    # only its own overrides. StaggerU is usually in the defaults there, so a
    # solution dict is meaningless until the two are merged.
    defaults = {}
    in_defaults = False
    seen_size_row = False

    def take(d, key, raw):
        if key in WANTED_SET:
            d[key] = scalar(raw)
        elif key == "InternalSupportParams":
            sm = RE_SUPPORT_CUSTOM_SU.search(raw)
            if sm:
                d["SupportCustomStaggerU"] = sm.group(1).lower() == "true"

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
                if "SupportCustomStaggerU" in line:
                    sm = RE_SUPPORT_CUSTOM_SU.search(line)
                    if sm:
                        defaults["SupportCustomStaggerU"] = sm.group(1).lower() == "true"
                    continue
                indent = len(line) - len(line.lstrip())
                if line.strip() and indent == 0:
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
                if "SupportCustomStaggerU" in line:
                    # InternalSupportParams wraps onto a continuation line.
                    sm = RE_SUPPORT_CUSTOM_SU.search(line)
                    if sm:
                        cur["SupportCustomStaggerU"] = sm.group(1).lower() == "true"
                    continue
                # A line that is neither a key at this level nor a deeper
                # continuation (wrapped flow list, nested mapping) ends the block.
                indent = len(line) - len(line.lstrip())
                if line.strip() and indent < key_indent:
                    close()
            if RE_SIZE_ROW.match(line):
                seen_size_row = True
                continue
            mm = RE_MAP_ENTRY.match(line)
            if mm and seen_size_row:
                mapping[int(mm.group(1))] += 1
    close()

    # A solution is a mapping that names itself; everything else a sequence item
    # could open (problem-size rows, nested option lists) lacks these keys.
    solutions = [
        ({**defaults, **b} if defaults else b)
        for b in blocks
        if "SolutionNameMin" in b or "SolutionUID" in b
    ]
    note = "" if solutions else "no solutions parsed (unexpected layout)"
    return solutions, mapping, note


def tile_key(s):
    mt0, mt1, du = s.get("MacroTile0"), s.get("MacroTile1"), s.get("DepthU")
    return f"{mt0}x{mt1}x{du}"


def dtype_tag(rest):
    """First underscore-separated token of the file name tail is the type code."""
    return rest.split("_")[0] if rest else "?"


def bucket(v):
    return "null" if v is None else str(v)


def survey(logic_root, archs, quiet=False):
    rows = []
    per_arch = {}
    for arch in archs:
        adir = logic_root / arch
        if not adir.is_dir():
            print(f"warn: no such arch dir: {adir}", file=sys.stderr)
            continue
        files = sorted(adir.rglob("*.yaml"))
        agg = {
            "arch": arch,
            "logic_files": len(files),
            "solutions": 0,
            "solutions_su_nonzero": 0,
            "support_custom_su_true": 0,
            "support_custom_su_false": 0,
            "map_entries": 0,
            "map_entries_su_nonzero": 0,
            "staggeru_dist": Counter(),
            "staggerustride_dist": Counter(),
            "staggerumapping_dist": Counter(),
            "stride_shift_dist": Counter(),
            "su_by_tile": defaultdict(Counter),
            "su_by_depthu": defaultdict(Counter),
            "su_by_gsu": defaultdict(Counter),
            "su_by_dtype": defaultdict(Counter),
            "su_by_transpose": defaultdict(Counter),
            "su_by_wgm": defaultdict(Counter),
            "su_by_pgr": defaultdict(Counter),
            "su_by_dtv": defaultdict(Counter),
            "su_by_streamk": defaultdict(Counter),
            "su_by_subdir": defaultdict(Counter),
            "skipped": [],
        }
        for fp in files:
            sols, mapping, note = parse_logic_file(fp)
            if note:
                agg["skipped"].append({"file": str(fp.relative_to(logic_root)), "why": note})
                continue
            fm = RE_FNAME.match(fp.name)
            if fm:
                tt = transpose_tag(fm.group("a"), fm.group("b"))
                dt = dtype_tag(fm.group("rest"))
            else:
                tt, dt = "?", "?"
            subdir = fp.relative_to(adir).parts[-2] if len(fp.relative_to(adir).parts) > 1 else "."
            # Position, not SolutionIndex: see the note in staggeru_effective.parse().
            by_index = {}
            pos = 0
            for s in sols:
                by_index[pos] = s.get("StaggerU") or 0
                pos += 1
                su_raw = s.get("StaggerU")
                su = su_raw or 0
                # "0*" = the key is absent from the dumped solution, which the
                # generator treats as StaggerU 0 (Common/GlobalParameters.py default).
                su_b = "0*" if su_raw is None else str(su)
                agg["solutions"] += 1
                if su:
                    agg["solutions_su_nonzero"] += 1
                scs = s.get("SupportCustomStaggerU")
                if scs is True:
                    agg["support_custom_su_true"] += 1
                elif scs is False:
                    agg["support_custom_su_false"] += 1
                agg["staggeru_dist"][su_b] += 1
                agg["staggerustride_dist"][bucket(s.get("StaggerUStride"))] += 1
                agg["staggerumapping_dist"][bucket(s.get("StaggerUMapping"))] += 1
                agg["stride_shift_dist"][bucket(s.get("_staggerStrideShift"))] += 1
                agg["su_by_tile"][tile_key(s)][su_b] += 1
                agg["su_by_depthu"][bucket(s.get("DepthU"))][su_b] += 1
                agg["su_by_gsu"][bucket(s.get("GlobalSplitU"))][su_b] += 1
                agg["su_by_dtype"][dt][su_b] += 1
                agg["su_by_transpose"][tt][su_b] += 1
                agg["su_by_wgm"][bucket(s.get("WorkGroupMapping"))][su_b] += 1
                agg["su_by_pgr"][bucket(s.get("PrefetchGlobalRead"))][su_b] += 1
                dtv = f"A{int(bool(s.get('DirectToVgprA')))}B{int(bool(s.get('DirectToVgprB')))}"
                agg["su_by_dtv"][dtv][su_b] += 1
                agg["su_by_streamk"][bucket(s.get("StreamK"))][su_b] += 1
                agg["su_by_subdir"][subdir][su_b] += 1
                rows.append(
                    {
                        "arch": arch,
                        "subdir": subdir,
                        "file": fp.name,
                        "dtype": dt,
                        "transpose": tt,
                        **{k: s.get(k) for k in WANTED},
                        "SupportCustomStaggerU": s.get("SupportCustomStaggerU"),
                    }
                )
            for sol_idx, n in mapping.items():
                agg["map_entries"] += n
                if by_index.get(sol_idx, 0):
                    agg["map_entries_su_nonzero"] += n
        if not quiet:
            print(
                f"{arch}: files={agg['logic_files']} solutions={agg['solutions']} "
                f"SU!=0 {agg['solutions_su_nonzero']} "
                f"({pct(agg['solutions_su_nonzero'], agg['solutions'])})",
                file=sys.stderr,
            )
        per_arch[arch] = agg
    return rows, per_arch


def pct(n, d):
    return "n/a" if not d else f"{100.0 * n / d:.1f}%"


def jsonable(agg):
    out = {}
    for k, v in agg.items():
        if isinstance(v, Counter):
            out[k] = dict(v.most_common())
        elif isinstance(v, defaultdict):
            out[k] = {kk: dict(vv.most_common()) for kk, vv in sorted(v.items())}
        else:
            out[k] = v
    return out


def md_table(title, rows, headers):
    lines = [f"**{title}**", "", "| " + " | ".join(headers) + " |",
             "|" + "|".join("---" for _ in headers) + "|"]
    for r in rows:
        lines.append("| " + " | ".join(str(c) for c in r) + " |")
    lines.append("")
    return lines


def crosstab_rows(d, topn=14):
    """defaultdict(key -> Counter(su -> n)) -> rows of (key, total, nonzero, pct, top SU values)."""
    out = []
    for k, c in d.items():
        total = sum(c.values())
        nz = total - c.get("0", 0) - c.get("0*", 0)
        tops = ", ".join(f"{su}:{n}" for su, n in c.most_common(4) if su not in ("0", "0*"))
        out.append((k, total, nz, pct(nz, total), tops or "-"))
    out.sort(key=lambda r: -r[1])
    return out[:topn]


def write_summary(per_arch, out_dir):
    lines = ["# StaggerU statistics over the shipped hipBLASLt logic corpus", ""]
    lines += md_table(
        "Per arch",
        [
            (
                a,
                g["logic_files"],
                g["solutions"],
                g["solutions_su_nonzero"],
                pct(g["solutions_su_nonzero"], g["solutions"]),
                g["support_custom_su_true"],
                g["support_custom_su_false"],
                g["map_entries"],
                g["map_entries_su_nonzero"],
                pct(g["map_entries_su_nonzero"], g["map_entries"]),
            )
            for a, g in per_arch.items()
        ],
        ["arch", "files", "solutions", "SU!=0", "SU!=0 %", "SCSU true", "SCSU false",
         "size entries", "entries->SU!=0", "entries %"],
    )
    for a, g in per_arch.items():
        lines.append(f"## {a}")
        lines.append("")
        for name, key in [
            ("StaggerU distribution", "staggeru_dist"),
            ("StaggerUStride distribution", "staggerustride_dist"),
            ("StaggerUMapping distribution", "staggerumapping_dist"),
            ("_staggerStrideShift distribution", "stride_shift_dist"),
        ]:
            lines += md_table(
                name,
                [(k, v, pct(v, g["solutions"])) for k, v in g[key].most_common()],
                ["value", "solutions", "share"],
            )
        for name, key in [
            ("SU!=0 by macro tile (MT0xMT1xDepthU)", "su_by_tile"),
            ("SU!=0 by DepthU", "su_by_depthu"),
            ("SU!=0 by GlobalSplitU", "su_by_gsu"),
            ("SU!=0 by data-type code", "su_by_dtype"),
            ("SU!=0 by transpose layout", "su_by_transpose"),
            ("SU!=0 by WorkGroupMapping", "su_by_wgm"),
            ("SU!=0 by PrefetchGlobalRead", "su_by_pgr"),
            ("SU!=0 by DirectToVgpr", "su_by_dtv"),
            ("SU!=0 by StreamK", "su_by_streamk"),
            ("SU!=0 by logic sub-library", "su_by_subdir"),
        ]:
            lines += md_table(
                name,
                crosstab_rows(g[key]),
                ["bucket", "solutions", "SU!=0", "SU!=0 %", "top SU values"],
            )
        if g["skipped"]:
            lines.append(f"_skipped {len(g['skipped'])} file(s) with an unexpected layout_")
            lines.append("")
    (out_dir / "summary.md").write_text("\n".join(lines))


DEFAULT_ARCHS = [
    "gfx1103", "gfx1150", "gfx1151", "gfx1152", "gfx1153",
    "gfx1170", "gfx1171", "gfx1200", "gfx1201", "gfx1250", "gfx1250-strict",
    "gfx950",
]


def main():
    here = Path(__file__).resolve()
    repo = here.parents[2]
    default_root = (
        repo / "projects/hipblaslt/library/src/amd_detail/rocblaslt/src/Tensile/Logic/asm_full"
    )
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--logic-root", type=Path, default=default_root)
    ap.add_argument("--out", type=Path, default=Path(os.path.expanduser("~/pt-data/staggeru")))
    ap.add_argument("--arch", action="append", default=None)
    ap.add_argument("--all", action="store_true", help="every arch dir under the logic root")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args()

    if not args.logic_root.is_dir():
        sys.exit(f"logic root not found: {args.logic_root}")
    if args.all:
        archs = sorted(p.name for p in args.logic_root.iterdir() if p.is_dir())
    else:
        archs = args.arch or DEFAULT_ARCHS

    args.out.mkdir(parents=True, exist_ok=True)
    rows, per_arch = survey(args.logic_root, archs, quiet=args.quiet)

    with open(args.out / "solutions.csv", "w", newline="") as fh:
        fields = ["arch", "subdir", "file", "dtype", "transpose"] + WANTED + ["SupportCustomStaggerU"]
        w = csv.DictWriter(fh, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)
    (args.out / "per_arch.json").write_text(
        json.dumps({a: jsonable(g) for a, g in per_arch.items()}, indent=1)
    )
    write_summary(per_arch, args.out)
    print(f"wrote {args.out}/solutions.csv ({len(rows)} rows), per_arch.json, summary.md")


if __name__ == "__main__":
    main()
