#!/usr/bin/env python3
# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT
"""Usage: logic_param_stats.py [--logic-root DIR] [--arch NAME ...] [--out DIR] [--jobs N] [--top-pairs N]

Extract per-solution tuning-parameter values from the shipped hipBLASLt library-logic
YAMLs (Logic/asm_full/<arch>/**/*.yaml) and emit per-arch value distributions plus
pairwise co-occurrence / normalized mutual information for the highest-entropy
parameters.

The logic YAMLs are large (the gfx942 tree alone is ~2.7 GB), so this does NOT run a
real YAML parser over them. The shipped format is stable and fully line-oriented:

    - {MinimumRequiredVersion: 5.0.0}      <- doc[0]
    - <arch>                               <- doc[1]
    - <arch>                               <- doc[2]
    - [Device ....]                        <- doc[3]
    - Activation: false                    <- doc[4]  ProblemType, keys at indent 2
      ...
    - - 1LDSBuffer: 0                      <- doc[5]  solutions, keys at indent 4
        BufferLoad: true
        ...
      - 1LDSBuffer: 0                      <- next solution
        ...
    - [2, 3, 0, 1]                         <- doc[6+] index order, selection table, ...

so solutions are the top-level sequence item that opens with "- - ", each solution
starts at "  - " (or that "- - "), and its scalar keys are exactly the lines matching
`^    <Key>: <value>$`. Keys of nested mappings are indented deeper and are skipped;
inline-flow values (e.g. `ISA: [12, 0, 1]`) are kept verbatim as the category label.

Outputs (JSON + CSV) go to --out (default ~/pt-data/param-graph). Per-arch full
distributions can be tens of MB; commit only the generated summary.json /
summary.md, not the per-arch files.

Examples:
  # all six archs named in the param-graph spec, 8 workers
  ./logic_param_stats.py --jobs 8
  # one arch, custom output
  ./logic_param_stats.py --arch gfx1201 --out /tmp/pg
"""

import argparse
import csv
import json
import math
import os
import re
import sys
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

# Default arch directories under Logic/asm_full. "aquavanjaram" is the gfx942 tree.
DEFAULT_ARCHS = ["gfx1200", "gfx1201", "gfx1250", "gfx1151", "aquavanjaram", "gfx950"]

DEFAULT_LOGIC_ROOT = (
    Path(__file__).resolve().parents[2]
    / "projects/hipblaslt/library/src/amd_detail/rocblaslt/src/Tensile/Logic/asm_full"
)

# A scalar key of a solution mapping: exactly 4 spaces of indent, no deeper.
SOLUTION_KEY_RE = re.compile(r"^    ([A-Za-z0-9_]+): (.*)$")
# A scalar key of the ProblemType mapping: exactly 2 spaces of indent.
PROBLEM_KEY_RE = re.compile(r"^  ([A-Za-z0-9_]+): (.*)$")
# "- - " / "  - " only opens a solution when what follows is a mapping key. The
# selection table later in the file also uses "- - " and "  - ", but for nested
# sequences ("- - - [64, 64, ...]"), so this guard is what separates the two.
SEQ_ITEM_KEY_RE = re.compile(r"^([A-Za-z0-9_]+): (.*)$")

# Keys that are per-kernel identifiers or bookkeeping rather than tuning knobs.
# Their cardinality equals the solution count, so they would swamp the stats.
EXCLUDED_KEYS = {
    "BaseName",
    "KernelNameMin",
    "SolutionNameMin",
    "SolutionIndex",
    "SolutionNameMinSKFixup",
    "CustomKernelName",
    "AssignedDerivedParameters",
    "AssignedProblemIndependentDerivedParameters",
    "Kernel",
    "Valid",
    "ISA",  # constant per arch
}

# Parameters always reported in the summary, regardless of entropy ranking,
# because the two case studies (StaggerU removal, Stream-K / work stealing)
# turn on them. Kept in sync with polymorphic-tensile/notes/param-graph.md.
FOCUS_PARAMS = [
    "StaggerU",
    "StaggerUStride",
    "StaggerUMapping",
    "WorkGroupMapping",
    "WorkGroupMappingXCC",
    "WorkGroupMappingXCCGroup",
    "GlobalSplitU",
    "GlobalSplitUAlgorithm",
    "GlobalSplitUCoalesced",
    "GlobalSplitUWorkGroupMappingRoundRobin",
    "StreamK",
    "StreamKAtomic",
    "StreamKXCCMapping",
    "StreamKFixupTreeReduction",
    "WorkQueueStealing",
    "StreamKWorkStealing",
    "TileProcessingStrategy",
    "WorkAssignment",
    "PersistentXCCMapping",
    "PrefetchAcrossPersistent",
    "DepthU",
    "MacroTile0",
    "MacroTile1",
    "LocalSplitU",
    "BufferLoad",
    "PrefetchGlobalRead",
    "PrefetchLocalRead",
    "ScheduleIterAlg",
    "MIWaveGroup",
    "MIWaveTile",
    "MatrixInstruction",
    "EnableMatrixInstruction",
    "VectorWidthA",
    "VectorWidthB",
    "GlobalReadVectorWidthA",
    "GlobalReadVectorWidthB",
    "LocalReadVectorWidth",
    "TransposeLDS",
    "LdsPadA",
    "LdsPadB",
    "LdsBlockSizePerPadA",
    "LdsBlockSizePerPadB",
    "1LDSBuffer",
    "DirectToLds",
    "DirectToVgprA",
    "DirectToVgprB",
    "StoreRemapVectorWidth",
    "SourceSwap",
    "WorkGroup",
    "WavefrontSize",
    "AssertSummationElementMultiple",
    "AssertFree0ElementMultiple",
    "AssertFree1ElementMultiple",
]

# Cap per-parameter cardinality so one free-form key cannot blow up the JSON.
MAX_VALUES_PER_PARAM = 200


def _project(row):
    """Project a solution onto FOCUS_PARAMS as a hashable tuple (None = key absent)."""
    return tuple(row.get(k) for k in FOCUS_PARAMS)


def _balanced(text):
    """True when a flow value's braces/brackets are closed (crude but enough:
    the generator never emits a brace inside a scalar in these files)."""
    return text.count("{") == text.count("}") and text.count("[") == text.count("]")


class _MappingScanner:
    """Accumulate `key: value` lines of one mapping, joining multi-line flow values."""

    def __init__(self, key_re):
        self.key_re = key_re
        self.out = {}
        self._key = None
        self._val = None

    def feed(self, line):
        """Return True if the line belonged to this mapping."""
        m = self.key_re.match(line)
        if m:
            self.flush()
            key, val = m.group(1), m.group(2)
            if _balanced(val):
                self.out[key] = val
            else:
                self._key, self._val = key, val
            return True
        if self._key is not None and line.strip():
            self._val += " " + line.strip()
            if _balanced(self._val):
                self.flush()
            return True
        return False

    def flush(self):
        if self._key is not None:
            self.out[self._key] = self._val
            self._key = self._val = None

    def take(self):
        self.flush()
        out = self.out
        self.out = {}
        return out


# Old format (a top-level sequence): solution keys sit at indent 4.
OLD_SOL_KEY_RE = re.compile(r"^    ([A-Za-z0-9_]+): (.*)$")
# New format (a top-level mapping): ProblemType / DefaultSolution / Solutions
# member keys sit at indent 2.
NEW_KEY_RE = re.compile(r"^  ([A-Za-z0-9_]+): (.*)$")
TOP_KEY_RE = re.compile(r"^([A-Za-z0-9_]+):\s*(.*)$")


def parse_logic_file(path):
    """Parse one shipped logic YAML without a YAML parser.

    Two shipped formats are handled.

    1. Legacy: a top-level *sequence*. doc[4] is ProblemType (keys at indent 2)
       and doc[5] is the solution list, opened by "- - " with each further
       solution at "  - " and its keys at indent 4. Every solution spells out
       every parameter.

    2. Current: a top-level *mapping* with ProblemType:, DefaultSolution: and
       Solutions: blocks. LibraryIO._removeDefaultVals
       (tensilelite/LibraryIO.py:1318) drops from each solution every key whose
       value equals the file's DefaultSolution, so a solution read back is only
       its *deviations* from that default plus its derived keys. We refill from
       the file's DefaultSolution (mirroring LibraryIO.fillSolutionDefaults,
       tensilelite/LibraryIO.py:550) so both formats yield comparable
       distributions.

    Returns ``(path, n_solutions, counts, focus_rows, problem_type, error)``
    where ``counts`` maps param -> {value: count} over refilled solutions, and
    ``focus_rows`` maps a FOCUS_PARAMS value tuple to its solution count.
    """
    counts = defaultdict(Counter)
    explicit = Counter()
    focus_rows = Counter()
    n_solutions = 0
    problem_type = {}
    file_defaults = {}

    def emit(sol, explicit_keys):
        nonlocal n_solutions
        n_solutions += 1
        for key in explicit_keys:
            if key not in EXCLUDED_KEYS:
                explicit[key] += 1
        for key, val in sol.items():
            if key not in EXCLUDED_KEYS:
                counts[key][val] += 1
        focus_rows[_project(sol)] += 1

    try:
        with open(path, "r", errors="replace") as fh:
            first = fh.readline()
            fh.seek(0)
            if first.startswith("- "):
                _parse_old(fh, problem_type, emit)
            else:
                _parse_new(fh, problem_type, file_defaults, emit)
    except OSError as exc:  # pragma: no cover - surfaced in the worker result
        return (str(path), 0, {}, {}, {}, str(exc))

    return (
        str(path),
        n_solutions,
        {k: dict(v) for k, v in counts.items()},
        dict(focus_rows),
        {"__explicit__": dict(explicit), **problem_type},
        None,
    )


def _parse_old(fh, problem_type, emit):
    scanner = _MappingScanner(OLD_SOL_KEY_RE)
    problem_scanner = _MappingScanner(NEW_KEY_RE)
    in_solutions = False
    in_problem = False
    open_sol = False

    def close():
        nonlocal open_sol
        if open_sol:
            sol = scanner.take()
            emit(sol, sol.keys())
            open_sol = False

    for line in fh:
        line = line.rstrip("\n")

        if line.startswith("- - ") and SEQ_ITEM_KEY_RE.match(line[4:]):
            close()
            if in_problem:
                problem_type.update(problem_scanner.take())
                in_problem = False
            in_solutions = True
            open_sol = True
            scanner.feed("    " + line[4:])
            continue

        if in_solutions:
            if line.startswith("  - "):
                if not SEQ_ITEM_KEY_RE.match(line[4:]):
                    close()
                    in_solutions = False
                    continue
                close()
                open_sol = True
                scanner.feed("    " + line[4:])
                continue
            if line and not line.startswith(" "):
                close()
                in_solutions = False
                continue
            scanner.feed(line)
            continue

        if line.startswith("- ") and ": " in line and not line.startswith("- {"):
            in_problem = True
            problem_scanner.feed("  " + line[2:])
            continue
        if in_problem:
            if line and not line.startswith(" "):
                problem_type.update(problem_scanner.take())
                in_problem = False
            else:
                problem_scanner.feed(line)

    close()
    if in_problem:
        problem_type.update(problem_scanner.take())


def _parse_new(fh, problem_type, file_defaults, emit):
    section = None
    scanner = _MappingScanner(NEW_KEY_RE)
    pending = []  # solutions held until DefaultSolution is known (it precedes Solutions)
    open_sol = False

    def close():
        nonlocal open_sol
        if open_sol:
            pending.append(scanner.take())
            open_sol = False

    for line in fh:
        line = line.rstrip("\n")
        if not line:
            continue

        if line.startswith("- ") and section == "Solutions":
            close()
            open_sol = True
            scanner.feed("  " + line[2:])
            continue

        if line.startswith(" ") or line.startswith("\t"):
            if section in ("ProblemType", "DefaultSolution") or open_sol:
                scanner.feed(line)
            continue

        m = TOP_KEY_RE.match(line)
        if not m:
            continue
        close()
        if section == "ProblemType":
            problem_type.update(scanner.take())
        elif section == "DefaultSolution":
            file_defaults.update(scanner.take())
        else:
            scanner.take()
        section = m.group(1)
        if m.group(2):
            # A scalar/flow top-level key (ScheduleName, DeviceNames, ...).
            section = None

    close()
    if section == "DefaultSolution":
        file_defaults.update(scanner.take())
    elif section == "ProblemType":
        problem_type.update(scanner.take())

    for sol in pending:
        explicit_keys = list(sol.keys())
        for key, val in file_defaults.items():
            sol.setdefault(key, val)
        emit(sol, explicit_keys)


FOCUS_SET = set(FOCUS_PARAMS)
FOCUS_INDEX = {k: i for i, k in enumerate(FOCUS_PARAMS)}


def entropy(counter):
    total = sum(counter.values())
    if total == 0:
        return 0.0
    h = 0.0
    for c in counter.values():
        p = c / total
        if p > 0:
            h -= p * math.log2(p)
    return h


def mutual_information(rows, a, b):
    """Normalized MI in [0,1] (symmetric uncertainty) over solutions that set both keys.

    ``rows`` maps a FOCUS_PARAMS value tuple to how many solutions carry it.
    """
    ia, ib = FOCUS_INDEX[a], FOCUS_INDEX[b]
    joint = Counter()
    ca = Counter()
    cb = Counter()
    n = 0
    for row, w in rows.items():
        va = row[ia]
        vb = row[ib]
        if va is None or vb is None:
            continue
        joint[(va, vb)] += w
        ca[va] += w
        cb[vb] += w
        n += w
    if n == 0:
        return None
    ha, hb = entropy(ca), entropy(cb)
    if ha == 0.0 or hb == 0.0:
        return {"n": n, "mi": 0.0, "nmi": 0.0, "h_src": ha, "h_dst": hb}
    mi = 0.0
    for (va, vb), c in joint.items():
        pxy = c / n
        px = ca[va] / n
        py = cb[vb] / n
        mi += pxy * math.log2(pxy / (px * py))
    nmi = 2.0 * mi / (ha + hb)
    return {"n": n, "mi": round(mi, 6), "nmi": round(min(max(nmi, 0.0), 1.0), 6),
            "h_src": round(ha, 4), "h_dst": round(hb, 4)}


def analyze_arch(arch, logic_root, out_dir, jobs, top_pairs):
    arch_dir = logic_root / arch
    if not arch_dir.is_dir():
        print(f"[skip] {arch}: {arch_dir} not found", file=sys.stderr)
        return None

    files = sorted(str(p) for p in arch_dir.rglob("*.yaml"))
    print(f"[{arch}] {len(files)} logic files", file=sys.stderr, flush=True)

    totals = defaultdict(Counter)
    explicit_totals = Counter()
    focus_rows = Counter()
    n_solutions = 0
    per_file = []
    errors = []

    with ProcessPoolExecutor(max_workers=jobs) as pool:
        for path, nsol, counts, rows, ptype, err in pool.map(
            parse_logic_file, files, chunksize=1
        ):
            if err:
                errors.append({"file": path, "error": err})
                continue
            n_solutions += nsol
            for k, d in counts.items():
                totals[k].update(d)
            focus_rows.update(rows)
            explicit_totals.update(ptype.pop("__explicit__", {}))
            per_file.append(
                {
                    "file": os.path.relpath(path, str(arch_dir)),
                    "solutions": nsol,
                    "problem_type": {
                        k: ptype.get(k)
                        for k in ("OperationType", "DataType", "DataTypeA", "DataTypeB",
                                  "DestDataType", "ComputeDataType", "TransposeA",
                                  "TransposeB", "Batched", "Sparse", "GroupedGemm")
                        if k in ptype
                    },
                }
            )

    print(f"[{arch}] {n_solutions} solutions, {len(totals)} distinct keys",
          file=sys.stderr, flush=True)

    # Per-parameter distribution + entropy.
    params = {}
    for key, counter in sorted(totals.items()):
        items = counter.most_common()
        truncated = len(items) > MAX_VALUES_PER_PARAM
        kept = items[:MAX_VALUES_PER_PARAM]
        other = sum(c for _, c in items[MAX_VALUES_PER_PARAM:])
        values = {v: c for v, c in kept}
        if other:
            values["__other__"] = other
        params[key] = {
            "n": sum(counter.values()),
            "distinct": len(items),
            "entropy_bits": round(entropy(counter), 4),
            "mode": items[0][0] if items else None,
            "mode_frac": round(items[0][1] / sum(counter.values()), 4) if items else None,
            "truncated": truncated,
            # How often a tuner actually wrote this key rather than inheriting it.
            # In the current logic format a key equal to the file DefaultSolution is
            # dropped on write (LibraryIO.py:1318), so "explicit" is a direct read of
            # which knobs the tuning run moved. Legacy-format files spell out every
            # key, so there every param is explicit and this number is not comparable.
            "explicit": explicit_totals.get(key, 0),
            "explicit_frac": round(explicit_totals.get(key, 0) / n_solutions, 4)
            if n_solutions
            else None,
            "values": values,
        }

    # Pairwise NMI over the highest-entropy focus parameters present here.
    ranked = sorted(
        (k for k in FOCUS_PARAMS if k in params and params[k]["distinct"] > 1),
        key=lambda k: params[k]["entropy_bits"],
        reverse=True,
    )[:top_pairs]
    pairs = {}
    for i, a in enumerate(ranked):
        for b in ranked[i + 1:]:
            res = mutual_information(focus_rows, a, b)
            if res and res["nmi"] > 0.0:
                pairs[f"{a}|{b}"] = res

    out_dir.mkdir(parents=True, exist_ok=True)
    arch_json = out_dir / f"{arch}_params.json"
    with open(arch_json, "w") as fh:
        json.dump(
            {
                "arch": arch,
                "logic_root": str(logic_root),
                "files": len(files),
                "solutions": n_solutions,
                "errors": errors,
                "params": params,
                "pair_nmi": pairs,
                "per_file": per_file,
            },
            fh,
            indent=1,
            sort_keys=True,
        )

    arch_csv = out_dir / f"{arch}_params.csv"
    with open(arch_csv, "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["param", "value", "count", "frac_of_param"])
        for key, info in sorted(params.items()):
            for val, c in sorted(info["values"].items(), key=lambda kv: -kv[1]):
                w.writerow([key, val, c, round(c / info["n"], 6)])

    pair_csv = out_dir / f"{arch}_pair_nmi.csv"
    with open(pair_csv, "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["src", "dst", "n", "mi_bits", "nmi", "h_src", "h_dst"])
        for name, res in sorted(pairs.items(), key=lambda kv: -kv[1]["nmi"]):
            a, b = name.split("|", 1)
            w.writerow([a, b, res["n"], res["mi"], res["nmi"], res["h_src"], res["h_dst"]])

    print(f"[{arch}] wrote {arch_json.name}, {arch_csv.name}, {pair_csv.name}",
          file=sys.stderr, flush=True)

    return {
        "arch": arch,
        "files": len(files),
        "solutions": n_solutions,
        "distinct_keys": len(params),
        "focus": {
            k: {
                "distinct": params[k]["distinct"],
                "entropy_bits": params[k]["entropy_bits"],
                "mode": params[k]["mode"],
                "mode_frac": params[k]["mode_frac"],
                "n": params[k]["n"],
                "top": dict(sorted(params[k]["values"].items(), key=lambda kv: -kv[1])[:10]),
            }
            for k in FOCUS_PARAMS
            if k in params
        },
        "top_pairs": dict(sorted(pairs.items(), key=lambda kv: -kv[1]["nmi"])[:40]),
    }


def write_summary(summaries, out_dir, repo_summary):
    with open(out_dir / "summary.json", "w") as fh:
        json.dump(summaries, fh, indent=1, sort_keys=True)

    lines = ["# Shipped-logic parameter statistics (generated by tools/logic_param_stats.py)", ""]
    lines.append("| arch | logic files | solutions | distinct solution keys |")
    lines.append("|---|---:|---:|---:|")
    for s in summaries:
        lines.append(f"| {s['arch']} | {s['files']} | {s['solutions']} | {s['distinct_keys']} |")
    lines.append("")

    for key in FOCUS_PARAMS:
        rows = [(s["arch"], s["focus"][key]) for s in summaries if key in s["focus"]]
        if not rows:
            continue
        if all(r[1]["distinct"] == 1 for r in rows):
            lines.append(f"### {key}")
            lines.append("")
            lines.append("Constant in every shipped solution of every arch below:")
            lines.append("")
            lines.append("| arch | value | solutions |")
            lines.append("|---|---|---:|")
            for arch, info in rows:
                lines.append(f"| {arch} | `{info['mode']}` | {info['n']} |")
            lines.append("")
            continue
        lines.append(f"### {key}")
        lines.append("")
        lines.append("| arch | distinct | entropy (bits) | top values (count) |")
        lines.append("|---|---:|---:|---|")
        for arch, info in rows:
            top = ", ".join(f"`{v}`={c}" for v, c in list(info["top"].items())[:6])
            lines.append(f"| {arch} | {info['distinct']} | {info['entropy_bits']} | {top} |")
        lines.append("")

    lines.append("## Strongest pairwise couplings (normalized mutual information)")
    lines.append("")
    for s in summaries:
        lines.append(f"### {s['arch']}")
        lines.append("")
        lines.append("| src | dst | NMI | n |")
        lines.append("|---|---|---:|---:|")
        for name, res in list(s["top_pairs"].items())[:20]:
            a, b = name.split("|", 1)
            lines.append(f"| {a} | {b} | {res['nmi']:.3f} | {res['n']} |")
        lines.append("")

    text = "\n".join(lines) + "\n"
    (out_dir / "summary.md").write_text(text)
    if repo_summary:
        repo_summary.parent.mkdir(parents=True, exist_ok=True)
        repo_summary.write_text(text)
        print(f"[summary] wrote {repo_summary}", file=sys.stderr)


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--logic-root", type=Path, default=DEFAULT_LOGIC_ROOT)
    ap.add_argument("--arch", action="append", dest="archs")
    ap.add_argument("--out", type=Path,
                    default=Path.home() / "pt-data" / "param-graph")
    ap.add_argument("--jobs", type=int, default=min(8, (os.cpu_count() or 4)))
    ap.add_argument("--top-pairs", type=int, default=24,
                    help="number of highest-entropy focus params to cross")
    ap.add_argument("--repo-summary", type=Path, default=None,
                    help="also write summary.md here (small, intended to be committed)")
    args = ap.parse_args()

    archs = args.archs or DEFAULT_ARCHS
    summaries = []
    for arch in archs:
        s = analyze_arch(arch, args.logic_root, args.out, args.jobs, args.top_pairs)
        if s:
            summaries.append(s)
    if summaries:
        write_summary(summaries, args.out, args.repo_summary)
    print(f"done: {len(summaries)} archs -> {args.out}", file=sys.stderr)


if __name__ == "__main__":
    main()
