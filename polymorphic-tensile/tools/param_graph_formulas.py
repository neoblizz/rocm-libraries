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


AUG_OPS = {
    "+=": lambda a, b: a + b, "-=": lambda a, b: a - b,
    "*=": lambda a, b: a * b, "/=": lambda a, b: a / b,
    "//=": lambda a, b: a // b, "%=": lambda a, b: a % b,
    "**=": lambda a, b: a ** b, "|=": lambda a, b: a | b,
    "&=": lambda a, b: a & b, "^=": lambda a, b: a ^ b,
    "<<=": lambda a, b: a << b, ">>=": lambda a, b: a >> b,
}


class Unresolved(Exception):
    """A site could not be replayed, so the composed value is unknown."""


def compose(sites, solution):
    """Replay a field's assignment sites in source order and return the value.

    This is what makes a multi-site field computable. A field is rarely set by one
    expression: `LoopIters` is assigned at Solution.py:8802 and then divided at
    :8804 or :8807 depending on the instruction path. Evaluating only the first
    site, or evaluating every site regardless of its guard, both give the wrong
    answer -- the latter is why most fields looked like they disagreed.

    Each site applies only when its guard evaluates true. A guard we cannot
    evaluate, or an expression we cannot evaluate, makes the whole composition
    unresolved rather than silently wrong.
    """
    value = None
    applied = 0
    for site in sites:
        guard = site.get("guard")
        if guard:
            if not site.get("guard_pure"):
                raise Unresolved("guard not evaluable")
            g = evaluate(guard, solution)
            if g is None:
                raise Unresolved("guard failed to evaluate")
            if not g:
                continue
        if not site.get("expr"):
            raise Unresolved("no expression")
        got = evaluate(site["expr"], solution)
        if got is None:
            raise Unresolved("expression failed to evaluate")
        op = site.get("op", "=")
        if op == "=":
            value = got
        else:
            if value is None:
                raise Unresolved("mutation before any definition")
            fn = AUG_OPS.get(op)
            if fn is None:
                raise Unresolved(f"unsupported operator {op}")
            try:
                value = fn(value, got)
            except Exception as exc:
                raise Unresolved(str(exc))
        applied += 1
    if applied == 0:
        raise Unresolved("no site applies")
    return value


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

    # Every field with at least one recorded assignment site is a candidate now:
    # composition can resolve a field whose individual sites are each conditional.
    fields = {
        name: node["derivation_sites"]
        for name, node in graph["nodes"].items()
        if node.get("derivation_sites")
    }
    truncated = {name for name, node in graph["nodes"].items()
                 if node.get("n_derivation_sites", 0) > len(node.get("derivation_sites", []))}
    print(f"{len(fields)} fields with recorded assignment sites "
          f"({len(truncated)} truncated, excluded)", file=sys.stderr)
    for name in truncated:
        fields.pop(name, None)

    agree = defaultdict(int)
    disagree = defaultdict(int)
    unresolved = defaultdict(int)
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
                for name, sites in fields.items():
                    if name not in sol:
                        continue
                    try:
                        got = compose(sites, sol)
                    except Unresolved:
                        unresolved[name] += 1
                        continue
                    if same(got, sol[name]):
                        agree[name] += 1
                    else:
                        disagree[name] += 1
                        examples.setdefault(
                            name, (sol[name], got, os.path.basename(str(path))))
        print(f"[{arch}] {len(files)} files sampled", file=sys.stderr)

    rows = []
    for name in sorted(fields):
        a, d = agree[name], disagree[name]
        if a + d == 0:
            continue
        rows.append((name, a, d, a / (a + d), fields[name], unresolved[name]))
    rows.sort(key=lambda r: (r[3], -(r[1] + r[2])))

    exact = [r for r in rows if r[3] == 1.0]
    partial = [r for r in rows if r[3] < 1.0]

    def render(sites):
        """One-line rendering of a field's composed rule."""
        parts = []
        for st in sites:
            piece = f"{st.get('op', '=')} {st['expr']}"
            if st.get("guard"):
                piece += f" if ({st['guard']})"
            parts.append(piece)
        return "; ".join(parts)

    def is_identity(sites):
        return any("state[" in (st.get("expr") or "") for st in sites)

    identities = [r for r in exact if is_identity(r[4])]
    constants = [r for r in exact if not is_identity(r[4])]
    multi = [r for r in exact if len(r[4]) > 1]

    print(f"\nsolutions checked: {n_solutions}")
    print(f"fields resolved at least once: {len(rows)}")
    print(f"  composed rule reproduces the shipped value on every solution: {len(exact)} "
          f"({len(identities)} reference other fields, {len(constants)} are constants; "
          f"{len(multi)} needed more than one site composed)")
    print(f"  partially: {len(partial)}")

    out = []
    out.append("# Derivation rules checked against the shipped logic\n")
    out.append("Generated by `polymorphic-tensile/tools/param_graph_formulas.py`. "
               "Regenerate rather than edit.\n")
    out.append(
        "For each derived field, `param_graph_build.py` records every assignment site in "
        "`SolutionStructs/Solution.py`: the symbolic right-hand side, the operator, and the "
        "guard. This tool replays those sites in source order against real shipped "
        "solutions -- applying a site only when its guard evaluates true, and applying `//=` "
        "and friends as mutations of the running value -- then compares the result with "
        "what the generator actually wrote.\n")
    out.append(
        f"**{n_solutions} solutions** checked. **{len(rows)}** fields were resolved at least "
        f"once; for **{len(exact)}** of them the composed rule reproduces the shipped value "
        f"on every solution ({len(identities)} computing from other fields, {len(constants)} "
        f"constants, {len(multi)} requiring more than one site).\n")
    out.append(
        f"Sample: up to {args.files_per_arch} logic files per architecture, stratified by "
        f"file size and capped at {args.max_file_mb} MB and {args.max_solutions} solutions "
        f"per file, so the largest files are not represented. Fields whose site list was "
        f"truncated in the graph are excluded, since a partial replay would be misleading. "
        f"'Unresolved' counts solutions where a guard or expression could not be evaluated; "
        f"those are skipped rather than scored.\n")

    out.append(f"\n## Verified: composed rule matches on every solution ({len(exact)})\n")
    out.append("`;` separates sites applied in source order.\n")
    out.append("| field | composed rule | sites | solutions | unresolved |")
    out.append("|---|---|---:|---:|---:|")
    for name, a, _d, _r, sites, unres in sorted(exact, key=lambda r: -r[1]):
        rule = render(sites).replace("|", "\\|")
        out.append(f"| `{name}` | `{rule}` | {len(sites)} | {a} | {unres} |")

    out.append(f"\n## Partial: the recorded sites are not the whole rule ({len(partial)})\n")
    out.append("Not necessarily a wrong rule -- it means something outside the recorded "
               "sites also sets the field (a helper, a site in another module, or control "
               "flow this replay does not model).\n")
    out.append("| field | composed rule | agree | disagree | example (shipped vs composed) |")
    out.append("|---|---|---:|---:|---|")
    for name, a, d, _r, sites, _u in sorted(partial, key=lambda r: -r[2]):
        rule = render(sites).replace("|", "\\|")
        if len(rule) > 160:
            rule = rule[:157] + "..."
        shipped, got, _f = examples.get(name, ("?", "?", ""))
        out.append(f"| `{name}` | `{rule}` | {a} | {d} | `{shipped}` vs `{got}` |")

    text = "\n".join(out) + "\n"
    if args.md:
        args.md.parent.mkdir(parents=True, exist_ok=True)
        args.md.write_text(text)
        print(f"wrote {args.md}", file=sys.stderr)
    else:
        print("\n" + text)


if __name__ == "__main__":
    main()
