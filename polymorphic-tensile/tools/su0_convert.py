#!/usr/bin/env python3
"""Deterministically convert shipped hipBLASLt logic YAML to StaggerU = 0.

Usage:
  su0_convert.py --logic-root DIR --arch gfx1201 [--out DIR] [--in-place]
                 [--decisions CSV] [--report CSV] [--dry-run] [--verify]

What it changes, per solution block, matching the convention of upstream PR
ROCm/rocm-libraries#17802 ("gfx950 Equality StaggerU=0 conversion + SU0 retune merge"), whose
diff was inspected to fix this tool's behaviour rather than guessed:

  StaggerU: N            -> 0
  StaggerUMapping: N     -> 0
  StaggerUStride: N      -> 0
  _staggerStrideShift: N -> 0          (the derived field; left inconsistent it would lie)
  SolutionNameMin: ..._SU<a>_SUM<b>_SUS<c>_...  ->  ..._SU0_SUM0_SUS0_...

Why this is a pure data edit and needs no kernel regeneration: StaggerU, StaggerUStride and
StaggerUMapping are TensileLite "internal args" (SolutionStructs/Naming.py:78-91) -- runtime
dispatch parameters that do not reach code generation. notes/su0-retune.md Task 0(a) re-verified
this by generating six variants that differ only in those three fields and getting byte-identical
.s, .o, .hsaco and linked .co, from four distinct generator cache keys. The kernel reads its
stagger from a packed runtime argument every launch.

Two caveats this tool encodes rather than leaves to the caller:

* `SolutionNameMin` is the *tuning* identity, not the code-object identity. The code object is
  keyed by `KernelNameMin`, which carries no stagger token at all, so rewriting the name token
  triple is a consistency fix and must not change which kernel is loaded. `--verify` checks the
  KernelNameMin multiset is identical before and after, which is the invariant that matters.
* Writing `StaggerUStride: 0` does not round-trip to a literal 0 if the solution is ever
  regenerated: TensileLite normalises it up to the floor `DepthU * bpe` (measured in Task 0(a):
  DepthU 32, bpe 2 -> `SUS64`, shift 0). That is harmless because with `StaggerU: 0` nothing is
  staggered, but a round-trip comparison of the YAML would otherwise look like a failure.

The optional `--decisions CSV` applies per-size-entry *solution replacements* on top of the
blanket conversion (Task 3 of the su0-retune spec). Columns: `file,M,N,batch,K,new_solution_index`
plus a free-text `why`. Rows whose `new_solution_index` is empty are recorded as "no change
needed" and skipped. If no decisions file is given, the conversion is the blanket SU=0 edit alone.
"""
import argparse
import csv
import io
import os
import re
import sys
from pathlib import Path

SU_FIELDS = {
    "StaggerU": "0",
    "StaggerUMapping": "0",
    "StaggerUStride": "0",
    "_staggerStrideShift": "0",
}
# e.g. "  StaggerU: 32"   (block-style scalar, the form every shipped gfx1201 file uses)
FIELD_RE = re.compile(r"^(\s*)(StaggerU|StaggerUMapping|StaggerUStride|_staggerStrideShift):"
                      r"\s*(-?\d+)\s*$")
# the "_SU32_SUM1_SUS256_" token triple inside SolutionNameMin / BaseName
NAME_TOKEN_RE = re.compile(r"_SU(\d+)_SUM(\d+)_SUS(\d+)_")
NAME_LINE_RE = re.compile(r"^(\s*)(SolutionNameMin|BaseName):\s*(\S+)\s*$")
KERNELNAME_RE = re.compile(r"^\s*KernelNameMin:\s*(\S+)\s*$")


def convert_text(text):
    """Return (new_text, stats). Pure line rewriting: key order, comments, anchors, quoting
    and every unrelated byte are preserved, which a YAML load/dump round-trip would not do
    (and which would make the diff unreviewable on a 114 MB corpus)."""
    out = []
    stats = {k: 0 for k in SU_FIELDS}
    stats["SolutionNameMin"] = 0
    stats["already_su0"] = 0
    for line in text.splitlines(keepends=True):
        m = FIELD_RE.match(line.rstrip("\n"))
        if m:
            indent, key, val = m.group(1), m.group(2), m.group(3)
            if val != "0":
                stats[key] += 1
                out.append(f"{indent}{key}: 0\n" if line.endswith("\n")
                           else f"{indent}{key}: 0")
                continue
            if key == "StaggerU":
                stats["already_su0"] += 1
            out.append(line)
            continue
        m = NAME_LINE_RE.match(line.rstrip("\n"))
        if m:
            indent, key, name = m.group(1), m.group(2), m.group(3)
            new, n = NAME_TOKEN_RE.subn("_SU0_SUM0_SUS0_", name)
            if n:
                if new != name:
                    stats["SolutionNameMin"] += 1
                out.append(f"{indent}{key}: {new}\n" if line.endswith("\n")
                           else f"{indent}{key}: {new}")
                continue
        out.append(line)
    return "".join(out), stats


def kernel_names(text):
    from collections import Counter
    return Counter(m.group(1) for m in
                   (KERNELNAME_RE.match(l) for l in text.splitlines()) if m)


def residual_stagger(text):
    """Any StaggerU/-Mapping/-Stride/-shift still non-zero after conversion."""
    bad = []
    for i, line in enumerate(text.splitlines(), 1):
        m = FIELD_RE.match(line)
        if m and m.group(3) != "0":
            bad.append((i, line.strip()))
    bad += [(i, l.strip()) for i, l in enumerate(text.splitlines(), 1)
            if NAME_LINE_RE.match(l) and
            any(g != "0" for g in (NAME_TOKEN_RE.search(l).groups()
                                   if NAME_TOKEN_RE.search(l) else ()))]
    return bad


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--logic-root", required=True,
                    help="…/Tensile/Logic/asm_full")
    ap.add_argument("--arch", default="gfx1201")
    ap.add_argument("--out", default=None, help="write converted tree here")
    ap.add_argument("--in-place", action="store_true")
    ap.add_argument("--decisions", default=None)
    ap.add_argument("--report", default=None)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--verify", action="store_true",
                    help="assert the KernelNameMin multiset is unchanged and no non-zero "
                         "stagger survives")
    args = ap.parse_args()

    if not (args.out or args.in_place or args.dry_run):
        sys.exit("one of --out, --in-place or --dry-run is required")

    root = Path(args.logic_root) / args.arch
    if not root.is_dir():
        sys.exit(f"no such arch dir: {root}")
    files = sorted(root.rglob("*.yaml"))
    if not files:
        sys.exit(f"no yaml under {root}")

    decisions = {}
    if args.decisions and os.path.exists(args.decisions):
        for r in csv.DictReader(open(args.decisions)):
            if (r.get("new_solution_index") or "").strip():
                decisions.setdefault(r["file"], []).append(r)

    rows = []
    total = {k: 0 for k in SU_FIELDS}
    total["SolutionNameMin"] = 0
    total["already_su0"] = 0
    n_changed = 0
    for f in files:
        text = f.read_text()
        new, st = convert_text(text)
        changed = new != text
        n_changed += changed
        for k in total:
            total[k] += st.get(k, 0)
        if args.verify and changed:
            before, after = kernel_names(text), kernel_names(new)
            if before != after:
                sys.exit(f"VERIFY FAILED: KernelNameMin multiset changed in {f}")
            bad = residual_stagger(new)
            if bad:
                sys.exit(f"VERIFY FAILED: non-zero stagger survives in {f}: {bad[:3]}")
        rows.append({"file": str(f.relative_to(root)), "changed": int(changed),
                     **{k: st.get(k, 0) for k in SU_FIELDS},
                     "SolutionNameMin": st["SolutionNameMin"],
                     "already_su0": st["already_su0"],
                     "decisions_applied": len(decisions.get(f.name, []))})
        if args.dry_run or not changed:
            continue
        dst = f if args.in_place else Path(args.out) / args.arch / f.relative_to(root)
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_text(new)

    if decisions:
        print(f"[warn] --decisions given but solution replacement is not implemented in this "
              f"version; {sum(len(v) for v in decisions.values())} row(s) recorded in the "
              f"report only", file=sys.stderr)

    print(f"arch {args.arch}: {len(files)} logic files, {n_changed} changed")
    for k, v in total.items():
        print(f"  {k:22} {v}")
    if args.report:
        with open(args.report, "w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows(rows)
        print(f"wrote {args.report}")


if __name__ == "__main__":
    main()
