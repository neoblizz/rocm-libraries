#!/usr/bin/env python3
# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT
"""Usage: streamk_corpus.py <reach|entries> --arch A [--arch B ...] [--csv OUT.csv] [--jobs N]

CPU-only comparison of how the shipped logic uses Stream-K, per architecture.
No GPU, no build, no generator: it only reads the logic YAMLs under
projects/hipblaslt/library/src/amd_detail/rocblaslt/src/Tensile/Logic/asm_full.

Why two commands. notes/param-graph.md 6.2 counted Stream-K by *solution*, pooled
over a whole architecture. That count answers "what did the tuner emit", not
"what does a GEMM actually run", and the two differ sharply on gfx942:

  reach    Per library directory: solution counts by resolved execution policy,
           the directory's PerfMetric / LibraryType, and whether the runtime can
           reach it by default. A directory whose PerfMetric is ExperimentalStreamK
           is skipped by ExactLogicLibrary unless TENSILE_SOLUTION_SELECTION_METHOD=2
           (ExactLogicLibrary.hpp:88,114,203,309; Debug.cpp:250-252), so its
           solutions are shipped but unreachable in a default run.

  entries  Per *size entry* of every ExactLogic table: the policy of the solution
           that entry selects, bucketed by shape regime (tiles per CU, and K
           iterations per tile). This is the tuned-shape view: it says in which
           regimes a real problem is dispatched to a Stream-K kernel.

Shape regimes are computed from the selected solution's own geometry:
    tiles = ceil(M/MacroTile0) * ceil(N/MacroTile1) * batch
    iters = ceil(K/DepthU)
with tiles/CU using --cu (default: 304 for gfx942/aquavanjaram, 256 for gfx950,
64 for gfx1201, 128 for gfx1250 -- override with --cu when analysing a partition).

Examples:
  ./streamk_corpus.py reach --arch aquavanjaram --arch gfx950 --arch gfx1250
  ./streamk_corpus.py entries --arch aquavanjaram --arch gfx950 --csv ../data/streamk_entry_regimes.csv
"""

import argparse
import csv
import math
import re
import sys
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import logic_param_stats as lps  # noqa: E402

DEFAULT_LOGIC_ROOT = lps.DEFAULT_LOGIC_ROOT

# ExecutionPolicy.py:172-176 ({StaticGrid: 3, DynamicWorkQueue: 4, Hybrid: 5}, 0 = None).
LEGACY_STREAMK = {
    "0": ("None", "StaticGrid"),
    "3": ("StreamK", "StaticGrid"),
    "4": ("StreamK", "DynamicWorkQueue"),
    "5": ("StreamK", "Hybrid"),
}

# Physical CU counts of the reference parts (device properties, not repo code).
DEFAULT_CU = {
    "aquavanjaram": 304,  # MI300X, gfx942, SPX
    "gfx942": 304,
    "gfx950": 256,  # MI355X
    "gfx1201": 64,
    "gfx1200": 60,
    "gfx1250": 128,
}

EXACT_SIZE_RE = re.compile(r"^- - \[(.*)\]\s*$")
EXACT_VAL_RE = re.compile(r"^  - \[(.*)\]\s*$")
TOP_RE = re.compile(r"^([A-Za-z0-9_]+):\s*(.*)$")
# Legacy (top-level sequence) format: the ExactLogic member is itself a sequence,
# so its first entry opens with "- - - [" and later ones with "  - - [".
OLD_EXACT_SIZE_RE = re.compile(r"^(?:- - - |  - - )\[(.*)\]\s*$")
OLD_EXACT_VAL_RE = re.compile(r"^    - \[(.*)\]\s*$")
OLD_SCALAR_RE = re.compile(r"^- ([A-Za-z][A-Za-z0-9_]*)\s*$")


def policy_of(sol):
    """(TileProcessingStrategy, WorkAssignment) for one solution dict, either spelling.

    Canonical pair wins; TileProcessingStrategy=None forces StaticGrid
    (ExecutionPolicy.py:56). Else the legacy StreamK integer. Neither recorded =>
    '(unrecorded)' rather than silently assuming the generator default, because
    the DefaultSolution refill only reaches keys the file actually lists.
    """
    tps = sol.get("TileProcessingStrategy")
    wa = sol.get("WorkAssignment")
    sk = sol.get("StreamK")
    if tps is not None:
        return (tps, "StaticGrid" if tps == "None" else (wa or "StaticGrid"))
    if sk in LEGACY_STREAMK:
        return LEGACY_STREAMK[sk]
    return ("(unrecorded)", "(unrecorded)")


def policy_label(pol):
    strategy, assign = pol
    if strategy == "(unrecorded)":
        return "(unrecorded)"
    if strategy == "None":
        return "DataParallel/plain"
    return f"{strategy}/{assign}"


def _to_int(val):
    try:
        return int(str(val).strip())
    except (TypeError, ValueError):
        return None


def parse_file(path):
    """Return a dict describing one logic file.

    keys: path, n_solutions, perf_metric, library_type, policies (Counter),
    wqs (Counter over WorkQueueStealing values), solutions (index -> small record),
    entries (list of (sizes, solution_index)), error.
    """
    sols = []

    def emit(sol, _explicit):
        sols.append(sol)

    problem_type = {}
    file_defaults = {}
    perf_metric = None
    library_type = None
    entries = []
    try:
        with open(path, "r", errors="replace") as fh:
            first = fh.readline()
            fh.seek(0)
            if first.startswith("- "):
                lps._parse_old(fh, problem_type, emit)
            else:
                lps._parse_new(fh, problem_type, file_defaults, emit)
        # Second, cheap pass for the file-level tail (PerfMetric / LibraryType /
        # ExactLogic). The solution parsers above ignore it.
        old_format = first.startswith("- ")
        with open(path, "r", errors="replace") as fh:
            in_exact = False
            pending_sizes = None
            old_scalars = []
            for line in fh:
                line = line.rstrip("\n")
                if old_format:
                    # Legacy sequence: ExactLogic is a member sequence and the
                    # trailing PerfMetric / LibraryType are bare scalar members.
                    ms = OLD_EXACT_SIZE_RE.match(line)
                    if ms:
                        pending_sizes = [_to_int(x) for x in ms.group(1).split(",")]
                        continue
                    mv = OLD_EXACT_VAL_RE.match(line)
                    if mv and pending_sizes is not None:
                        idx = _to_int(mv.group(1).split(",")[0])
                        if idx is not None:
                            entries.append((pending_sizes, idx))
                        pending_sizes = None
                        continue
                    msc = OLD_SCALAR_RE.match(line)
                    if msc:
                        old_scalars.append(msc.group(1))
                    continue
                m = TOP_RE.match(line)
                if m:
                    key, rest = m.group(1), m.group(2).strip()
                    if key == "PerfMetric":
                        perf_metric = rest or None
                    elif key == "LibraryType":
                        library_type = rest or None
                    in_exact = key == "ExactLogic" and rest in ("", "|")
                    pending_sizes = None
                    continue
                if not in_exact:
                    continue
                ms = EXACT_SIZE_RE.match(line)
                if ms:
                    pending_sizes = [_to_int(x) for x in ms.group(1).split(",")]
                    continue
                mv = EXACT_VAL_RE.match(line)
                if mv and pending_sizes is not None:
                    idx = _to_int(mv.group(1).split(",")[0])
                    if idx is not None:
                        entries.append((pending_sizes, idx))
                    pending_sizes = None
            if old_format and len(old_scalars) >= 2:
                # ... IndexOrder, ExactLogic, RangeLogic, TileSelectionIndices,
                # PerfMetric, LibraryType -- the last two bare scalars.
                perf_metric, library_type = old_scalars[-2], old_scalars[-1]
    except OSError as exc:  # pragma: no cover
        return {"path": str(path), "error": str(exc)}

    by_index = {}
    policies = Counter()
    wqs = Counter()
    for pos, sol in enumerate(sols):
        idx = _to_int(sol.get("SolutionIndex"))
        if idx is None:
            idx = pos
        pol = policy_of(sol)
        policies[pol] += 1
        wqs[str(sol.get("WorkQueueStealing", sol.get("StreamKWorkStealing", "(absent)")))] += 1
        by_index[idx] = {
            "policy": pol,
            "mt0": _to_int(sol.get("MacroTile0")),
            "mt1": _to_int(sol.get("MacroTile1")),
            "depthu": _to_int(sol.get("DepthU")),
            "gsu": _to_int(sol.get("GlobalSplitU")),
            "wqs": _to_int(sol.get("WorkQueueStealing")),
            "atomic": _to_int(sol.get("StreamKAtomic")),
        }
    return {
        "path": str(path),
        "n_solutions": len(sols),
        "perf_metric": perf_metric,
        "library_type": library_type,
        "policies": policies,
        "wqs": wqs,
        "solutions": by_index,
        "entries": entries,
        "error": None,
    }


def arch_files(logic_root, arch):
    arch_dir = Path(logic_root) / arch
    if not arch_dir.is_dir():
        print(f"[skip] {arch}: {arch_dir} not found", file=sys.stderr)
        return []
    return sorted(str(p) for p in arch_dir.rglob("*.yaml"))


def group_label(path, arch, logic_root):
    """Library-directory label relative to the arch root, e.g. 'gfx942/StreamK'."""
    rel = Path(path).relative_to(Path(logic_root) / arch)
    parts = rel.parts[:-1]
    return "/".join(parts) if parts else "."


def load(arch, logic_root, jobs):
    files = arch_files(logic_root, arch)
    out = []
    if not files:
        return out
    with ProcessPoolExecutor(max_workers=jobs) as pool:
        for rec in pool.map(parse_file, files, chunksize=1):
            if rec.get("error"):
                print(f"[warn] {rec['path']}: {rec['error']}", file=sys.stderr)
                continue
            rec["group"] = group_label(rec["path"], arch, logic_root)
            out.append(rec)
    return out


def default_selectable(perf_metric):
    """Whether ExactLogicLibrary considers this row in a default run.

    ExperimentalStreamK rows are skipped unless TENSILE_SOLUTION_SELECTION_METHOD=2
    (ExactLogicLibrary.hpp:88,114,203,309 + Debug.cpp:250-252); ExperimentalMLP rows
    need method 1 (ContractionProblem.hpp:1250-1262).
    """
    if perf_metric is None:
        return True
    return not perf_metric.startswith("Experimental")


def cmd_reach(args):
    print("# Stream-K reachability of the shipped logic, by library directory\n")
    print("Policy resolved from either spelling (canonical pair, else legacy StreamK int).")
    print("`default?` = the row is considered by ExactLogicLibrary without")
    print("TENSILE_SOLUTION_SELECTION_METHOD (ExactLogicLibrary.hpp:88; Debug.cpp:250).\n")
    for arch in args.arch:
        recs = load(arch, args.logic_root, args.jobs)
        if not recs:
            continue
        groups = defaultdict(lambda: {"files": 0, "sols": 0, "pol": Counter(),
                                      "pm": set(), "lt": set(), "wqs": Counter()})
        for rec in recs:
            g = groups[rec["group"]]
            g["files"] += 1
            g["sols"] += rec["n_solutions"]
            g["pol"].update(rec["policies"])
            g["wqs"].update(rec["wqs"])
            g["pm"].add(rec["perf_metric"])
            g["lt"].add(rec["library_type"])
        total = sum(g["sols"] for g in groups.values())
        print(f"## {arch} (n={total} solutions)\n")
        print("| directory | PerfMetric | LibraryType | default? | files | solutions | Stream-K solutions | Stream-K share |")
        print("|---|---|---|---|---:|---:|---:|---:|")
        reach_sk = reach_tot = 0
        for name in sorted(groups):
            g = groups[name]
            sk = sum(c for pol, c in g["pol"].items() if pol[0] == "StreamK")
            pm = ", ".join(sorted(str(x) for x in g["pm"]))
            lt = ", ".join(sorted(str(x) for x in g["lt"]))
            sel = all(default_selectable(x) for x in g["pm"])
            if sel:
                reach_sk += sk
                reach_tot += g["sols"]
            print(f"| {name} | {pm} | {lt} | {'yes' if sel else 'NO'} | {g['files']} | "
                  f"{g['sols']} | {sk} | {sk / g['sols']:.2%} |")
        print()
        print(f"Default-reachable solutions: {reach_tot}; of those Stream-K: {reach_sk} "
              f"({(reach_sk / reach_tot if reach_tot else 0):.2%}).\n")
        print("Policy breakdown over all directories:\n")
        agg = Counter()
        for g in groups.values():
            agg.update(g["pol"])
        print("| policy | solutions | share |")
        print("|---|---:|---:|")
        for pol, c in agg.most_common():
            print(f"| {policy_label(pol)} | {c} | {c / total:.2%} |")
        print()
        wqs = Counter()
        for g in groups.values():
            wqs.update(g["wqs"])
        print("WorkQueueStealing values recorded: "
              + ", ".join(f"{k}={v}" for k, v in sorted(wqs.items())) + "\n")


def tiles_bucket(tiles_per_cu):
    if tiles_per_cu is None:
        return "unknown"
    if tiles_per_cu < 0.5:
        return "a: <0.5 (grid under-fills the device)"
    if tiles_per_cu < 1.0:
        return "b: 0.5-1 (one partial wave)"
    if tiles_per_cu < 2.0:
        return "c: 1-2 (worst quantization)"
    if tiles_per_cu < 8.0:
        return "d: 2-8"
    return "e: >=8 (quantization amortized)"


def iters_bucket(iters):
    if iters is None:
        return "unknown"
    if iters < 8:
        return "K1: <8 iters (below MIN_ITERS_PER_CU)"
    if iters < 32:
        return "K2: 8-31"
    if iters < 128:
        return "K3: 32-127"
    return "K4: >=128 (long K)"


def cmd_entries(args):
    rows = []
    print("# Stream-K use per tuned size entry (ExactLogic), by shape regime\n")
    print("One row per (size entry -> selected solution) pair. tiles and iters are")
    print("computed with the selected solution's own MacroTile0/1 and DepthU.\n")
    for arch in args.arch:
        cu = args.cu or DEFAULT_CU.get(arch)
        recs = load(arch, args.logic_root, args.jobs)
        if not recs:
            continue
        by_regime = defaultdict(Counter)
        policy_tot = Counter()
        n_entries = 0
        n_files_with_entries = 0
        skipped_unreachable = 0
        for rec in recs:
            if not rec["entries"]:
                continue
            if not default_selectable(rec["perf_metric"]):
                skipped_unreachable += len(rec["entries"])
                if not args.include_experimental:
                    continue
            n_files_with_entries += 1
            for sizes, idx in rec["entries"]:
                sol = rec["solutions"].get(idx)
                if sol is None:
                    continue
                n_entries += 1
                m, n, b, k = (sizes + [None] * 4)[:4]
                tiles = None
                if None not in (m, n, b, k) and sol["mt0"] and sol["mt1"]:
                    tiles = math.ceil(m / sol["mt0"]) * math.ceil(n / sol["mt1"]) * max(b, 1)
                iters = math.ceil(k / sol["depthu"]) if (k and sol["depthu"]) else None
                tpc = (tiles / cu) if (tiles is not None and cu) else None
                lab = policy_label(sol["policy"])
                policy_tot[lab] += 1
                by_regime[(tiles_bucket(tpc), iters_bucket(iters))][lab] += 1
        print(f"## {arch} (CU={cu}; {n_entries} size entries in {n_files_with_entries} files)\n")
        if skipped_unreachable:
            state = "included" if args.include_experimental else "EXCLUDED"
            print(f"{skipped_unreachable} size entries sit in Experimental* rows "
                  f"({state}; see `reach`).\n")
        if not n_entries:
            print("(no ExactLogic entries)\n")
            continue
        print("| policy | size entries | share |")
        print("|---|---:|---:|")
        for lab, c in policy_tot.most_common():
            print(f"| {lab} | {c} | {c / n_entries:.2%} |")
        print()
        print("| tiles/CU | K iters/tile | entries | Stream-K entries | Stream-K share |")
        print("|---|---|---:|---:|---:|")
        for key in sorted(by_regime):
            cnt = by_regime[key]
            tot = sum(cnt.values())
            sk = sum(c for lab, c in cnt.items() if lab.startswith("StreamK"))
            print(f"| {key[0]} | {key[1]} | {tot} | {sk} | {sk / tot:.2%} |")
            rows.append({
                "arch": arch, "cu": cu,
                "tiles_bucket": key[0], "iters_bucket": key[1],
                "entries": tot, "streamk_entries": sk,
                "streamk_share": round(sk / tot, 6),
                "streamk_hybrid_entries": sum(c for lab, c in cnt.items()
                                              if lab == "StreamK/Hybrid"),
                "streamk_static_entries": sum(c for lab, c in cnt.items()
                                              if lab == "StreamK/StaticGrid"),
            })
        print()
    if args.csv and rows:
        out = Path(args.csv)
        out.parent.mkdir(parents=True, exist_ok=True)
        with open(out, "w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
            w.writeheader()
            w.writerows(rows)
        print(f"[wrote] {out} ({len(rows)} rows)", file=sys.stderr)


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=["reach", "entries"])
    ap.add_argument("--arch", action="append", required=True)
    ap.add_argument("--logic-root", default=str(DEFAULT_LOGIC_ROOT))
    ap.add_argument("--jobs", type=int, default=8)
    ap.add_argument("--cu", type=int, default=0, help="CU count for the tiles/CU regime")
    ap.add_argument("--csv", default=None)
    ap.add_argument("--include-experimental", action="store_true",
                    help="count size entries of Experimental* rows too (default: skip)")
    args = ap.parse_args()
    if args.command == "reach":
        cmd_reach(args)
    else:
        cmd_entries(args)


if __name__ == "__main__":
    main()
