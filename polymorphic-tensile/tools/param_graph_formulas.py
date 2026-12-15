#!/usr/bin/env python3
# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT
"""Usage: param_graph_formulas.py [--graph F] [--arch A ...] [--files-per-arch N] [--md OUT]

Check the parameter graph's extracted derivation formulas against the shipped library
logic, and report which of them actually reproduce the shipped values.

`param_graph_build.py` records, for each derived solution field, the symbolic
right-hand side of its assignment in Solution.py (`pure_formula` where the expression
is arithmetic over other solution fields). That makes the graph *executable*: a
formula can be re-evaluated from a solution dict and compared with the value the
generator actually wrote into the logic YAML.

A formula that reproduces the shipped value on every solution is a verified
derivation edge -- the graph can compute that field rather than merely point at it.
One that disagrees is a field whose single recorded site is not the whole story
(several guarded sites, a later overwrite, or a helper that rewrites it), and the
report names it so the notes do not overstate what the graph knows.

This reads the logic YAMLs with a real YAML parser rather than the line reader in
logic_param_stats.py, because it needs complete per-solution dicts; that is slower,
so it samples --files-per-arch files per architecture (smallest first, for speed).

Formulas are `ast.unparse` output from the in-repo generator source and are evaluated
with builtins stripped and only the solution dict plus a few arithmetic builtins in
scope. They are not external input.

Examples:
  ./param_graph_formulas.py                       # default sample, all six archs
  ./param_graph_formulas.py --arch gfx1201 --files-per-arch 40
  ./param_graph_formulas.py --md ../notes/param-formulas.md
"""

import argparse
import json
import os
import sys
from collections import defaultdict
from pathlib import Path

import yaml

try:
    LOADER = yaml.CSafeLoader
except AttributeError:  # pragma: no cover - PyYAML without libyaml
    LOADER = yaml.SafeLoader

REPO = Path(__file__).resolve().parents[2]
DEFAULT_GRAPH = REPO / "polymorphic-tensile/graph/param-graph.json"
DEFAULT_LOGIC_ROOT = (
    REPO / "projects/hipblaslt/library/src/amd_detail/rocblaslt/src/Tensile/Logic/asm_full"
)
DEFAULT_ARCHS = ["gfx1200", "gfx1201", "gfx1250", "gfx1151", "aquavanjaram", "gfx950"]

SAFE_BUILTINS = {"min": min, "max": max, "abs": abs, "int": int, "len": len,
                 "round": round}


def load_solutions(path):
    """Full per-solution dicts from one logic YAML, defaults refilled.

    Mirrors LibraryIO.fillSolutionDefaults (tensilelite/LibraryIO.py:550): the
    current format drops every key equal to the file's DefaultSolution.
    """
    with open(path) as fh:
        doc = yaml.load(fh, Loader=LOADER)
    if isinstance(doc, dict):
        sols = doc.get("Solutions") or []
        defaults = doc.get("DefaultSolution") or {}
        return [{**defaults, **s} for s in sols if isinstance(s, dict)]
    if isinstance(doc, list) and len(doc) > 5 and isinstance(doc[5], list):
        return [s for s in doc[5] if isinstance(s, dict)]
    return []


def evaluate(expr, solution):
    """Value of `expr` against `solution`, or None if it cannot be evaluated."""
    try:
        return eval(  # noqa: S307 - in-repo generator source, builtins stripped
            expr, {"__builtins__": {}}, {"state": solution, **SAFE_BUILTINS}
        )
    except Exception:
        return None


def same(a, b):
    if isinstance(a, bool) or isinstance(b, bool):
        return bool(a) == bool(b)
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return a == b
    if isinstance(a, (list, tuple)) and isinstance(b, (list, tuple)):
        return list(a) == list(b)
    return a == b


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--graph", type=Path, default=DEFAULT_GRAPH)
    ap.add_argument("--logic-root", type=Path, default=DEFAULT_LOGIC_ROOT)
    ap.add_argument("--arch", action="append", dest="archs")
    ap.add_argument("--files-per-arch", type=int, default=25)
    ap.add_argument("--max-file-mb", type=int, default=12,
                    help="skip logic files larger than this (real YAML parse is slow)")
    ap.add_argument("--max-solutions", type=int, default=400,
                    help="cap solutions sampled per file (0 = no cap)")
    ap.add_argument("--md", type=Path, default=None)
    args = ap.parse_args()

    with open(args.graph) as fh:
        graph = json.load(fh)

    formulas = {
        name: node["pure_formula"]
        for name, node in graph["nodes"].items()
        if node.get("pure_formula")
    }
    print(f"{len(formulas)} pure formulas in the graph", file=sys.stderr)

    agree = defaultdict(int)
    disagree = defaultdict(int)
    examples = {}
    n_solutions = 0

    for arch in (args.archs or DEFAULT_ARCHS):
        arch_dir = args.logic_root / arch
        if not arch_dir.is_dir():
            continue
        # Stratify across the file-size distribution rather than taking the
        # smallest: the small files are nearly all one tuning family, so a
        # smallest-first sample checks far fewer distinct solution shapes.
        # Files above --max-file-mb are excluded first: the largest shipped
        # logic YAML is hundreds of MB and a real YAML parse of it costs minutes
        # for no extra coverage, since --max-solutions caps what we read anyway.
        limit = args.max_file_mb * 1024 * 1024
        ordered = sorted((p for p in arch_dir.rglob("*.yaml")
                          if p.stat().st_size <= limit),
                         key=lambda p: p.stat().st_size)
        if len(ordered) > args.files_per_arch:
            step = len(ordered) / args.files_per_arch
            files = [ordered[int(i * step)] for i in range(args.files_per_arch)]
        else:
            files = ordered
        for path in files:
            try:
                sols = load_solutions(path)
            except Exception as exc:  # pragma: no cover
                print(f"[warn] {path}: {exc}", file=sys.stderr)
                continue
            if args.max_solutions and len(sols) > args.max_solutions:
                # Cap per file; a 2 400-solution file would otherwise dominate.
                stride = len(sols) // args.max_solutions
                sols = sols[::max(stride, 1)][:args.max_solutions]
            for sol in sols:
                n_solutions += 1
                for name, info in formulas.items():
                    if name not in sol:
                        continue
                    got = evaluate(info["expr"], sol)
                    if got is None:
                        continue
                    if same(got, sol[name]):
                        agree[name] += 1
                    else:
                        disagree[name] += 1
                        examples.setdefault(
                            name, (sol[name], got, os.path.basename(str(path))))
        print(f"[{arch}] {len(files)} files sampled", file=sys.stderr)

    rows = []
    for name in sorted(formulas):
        a, d = agree[name], disagree[name]
        if a + d == 0:
            continue
        rows.append((name, a, d, a / (a + d), formulas[name]))
    rows.sort(key=lambda r: (r[3], -(r[1] + r[2])))

    exact = [r for r in rows if r[3] == 1.0]
    partial = [r for r in rows if r[3] < 1.0]

    print(f"\nsolutions checked: {n_solutions}")
    n_ident = sum(1 for r in exact if "state[" in r[4]["expr"])
    print(f"formulas exercised: {len(rows)} ({len(exact)} reproduce the shipped value "
          f"exactly -- {n_ident} of them structural identities, {len(exact) - n_ident} "
          f"constants -- and {len(partial)} partially)")

    out = []
    out.append("# Derivation formulas checked against the shipped logic\n")
    out.append("Generated by `polymorphic-tensile/tools/param_graph_formulas.py`. "
               "Regenerate rather than edit.\n")
    out.append(
        f"Each formula is the symbolic right-hand side `param_graph_build.py` extracted "
        f"from the assignment in `SolutionStructs/Solution.py`, re-evaluated against real "
        f"shipped solutions and compared with the value the generator wrote. "
        f"**{n_solutions} solutions** checked over a sample of logic files; "
        f"**{len(rows)}** formulas were exercised, of which **{len(exact)} reproduce the "
        f"shipped value on every solution**.\n")
    out.append(
        f"Sample: up to {args.files_per_arch} logic files per architecture, stratified by "
        f"file size and capped at {args.max_file_mb} MB and {args.max_solutions} solutions "
        f"per file, so the largest files are not represented.\n")
    out.append(
        "A formula below 100% is not necessarily wrong: it means the one site the graph "
        "recorded is not the only thing that sets the field (several guarded sites, a "
        "later overwrite, or a helper). Those are listed so the graph is not read as "
        "computing a field it cannot.\n")

    # A formula that names other fields is a structural identity; a formula that is
    # just a literal only says the sampled corpus never took another branch. Both
    # agree with the shipped value, but they are not equally strong claims.
    def references_state(info):
        return "state[" in info["expr"]

    identities = [r for r in exact if references_state(r[4])]
    constants = [r for r in exact if not references_state(r[4])]

    out.append(f"\n## Verified structural identities ({len(identities)})\n")
    out.append("The formula computes the field from other solution fields, and reproduces "
               "the shipped value on every solution where both were available. These are "
               "the derivations the graph can actually evaluate.\n")
    out.append("| field | formula | solutions |")
    out.append("|---|---|---:|")
    for name, a, _d, _r, info in sorted(identities, key=lambda r: -r[1]):
        expr = info["expr"].replace("|", "\\|")
        out.append(f"| `{name}` | `{expr}` | {a} |")

    out.append(f"\n## Verified constants ({len(constants)})\n")
    out.append("The recorded site assigns a literal. Agreement here is a weaker claim: it "
               "says the sampled corpus never exercised a branch that sets the field "
               "otherwise, not that the field is always this value.\n")
    out.append("| field | value | solutions |")
    out.append("|---|---|---:|")
    for name, a, _d, _r, info in sorted(constants, key=lambda r: -r[1]):
        expr = info["expr"].replace("|", "\\|")
        out.append(f"| `{name}` | `{expr}` | {a} |")

    out.append(f"\n## Partial: the recorded site is not the whole rule ({len(partial)})\n")
    out.append("| field | formula | agree | disagree | example (shipped vs formula) |")
    out.append("|---|---|---:|---:|---|")
    for name, a, d, _r, info in sorted(partial, key=lambda r: -r[2]):
        expr = info["expr"].replace("|", "\\|")
        shipped, got, _f = examples.get(name, ("?", "?", ""))
        out.append(f"| `{name}` | `{expr}` | {a} | {d} | `{shipped}` vs `{got}` |")

    text = "\n".join(out) + "\n"
    if args.md:
        args.md.parent.mkdir(parents=True, exist_ok=True)
        args.md.write_text(text)
        print(f"wrote {args.md}", file=sys.stderr)
    else:
        print("\n" + text)


if __name__ == "__main__":
    main()
