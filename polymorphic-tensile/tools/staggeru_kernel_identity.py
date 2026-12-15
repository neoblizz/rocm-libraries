#!/usr/bin/env python3
# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT
"""
Usage: staggeru_kernel_identity.py [--logic-root DIR] [--arch ARCH ...] [--out FILE]

Empirical check, on the shipped logic corpus, of the claim that StaggerU is a
runtime "internal arg" and therefore does not change the generated code object.

TensileLite emits two names per solution:
  KernelNameMin   - identity of the generated code object (StaggerU excluded; see
                    SolutionStructs/Naming.py _INTERNAL_ARGS)
  SolutionNameMin - identity of the tuning record (StaggerU included, as "_SU<n>")

If the claim holds, then within one logic file there exist solutions that share a
KernelNameMin while carrying different StaggerU / StaggerUStride / StaggerUMapping
values: the same compiled kernel, selected with a different runtime stagger. This
script counts those groups. It proves nothing about a kernel nobody shipped, but a
single such group is a counterexample to "StaggerU changes the assembly".

Reads the same logic YAMLs as staggeru_stats.py and reuses its parser.
"""

import argparse
import importlib.util
import os
import sys
from collections import Counter, defaultdict
from pathlib import Path

_here = Path(__file__).resolve()
_spec = importlib.util.spec_from_file_location("staggeru_stats", _here.parent / "staggeru_stats.py")
_stats = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_stats)

# The shared parser only keeps the parameters in its WANTED list.
for _k in ("KernelNameMin", "SolutionNameMin", "SolutionUID"):
    if _k not in _stats.WANTED:
        _stats.WANTED.append(_k)
_stats.WANTED_SET = set(_stats.WANTED)


def main():
    repo = _here.parents[2]
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument(
        "--logic-root",
        type=Path,
        default=repo / "projects/hipblaslt/library/src/amd_detail/rocblaslt/src/Tensile/Logic/asm_full",
    )
    ap.add_argument("--arch", action="append", default=["gfx1200", "gfx1201"])
    ap.add_argument("--out", type=Path,
                    default=Path(os.path.expanduser("~/pt-data/staggeru/kernel_identity.md")))
    args = ap.parse_args()

    lines = ["# Does StaggerU change the generated kernel? (shipped-corpus evidence)", ""]
    for arch in args.arch:
        adir = args.logic_root / arch
        if not adir.is_dir():
            print(f"warn: no such arch dir: {adir}", file=sys.stderr)
            continue
        groups_total = 0
        groups_multi_su = 0
        examples = []
        su_pairs = Counter()
        for fp in sorted(adir.rglob("*.yaml")):
            sols, _, note = _stats.parse_logic_file(fp)
            if note:
                continue
            by_kernel = defaultdict(list)
            for s in sols:
                kn = s.get("KernelNameMin")
                if kn:
                    by_kernel[kn].append(s)
            for kn, group in by_kernel.items():
                groups_total += 1
                triples = {
                    (s.get("StaggerU"), s.get("StaggerUStride"), s.get("StaggerUMapping"))
                    for s in group
                }
                if len(triples) > 1:
                    groups_multi_su += 1
                    for t in sorted(triples, key=lambda x: tuple(str(v) for v in x)):
                        su_pairs[str(t)] += 1
                    if len(examples) < 5:
                        examples.append((fp.name, kn, sorted(triples, key=str)))
        lines += [
            f"## {arch}",
            "",
            f"- distinct KernelNameMin groups: {groups_total}",
            f"- groups holding more than one (StaggerU, StaggerUStride, StaggerUMapping): "
            f"{groups_multi_su} ({_stats.pct(groups_multi_su, groups_total)})",
            "",
        ]
        if su_pairs:
            lines.append("(StaggerU, StaggerUStride, StaggerUMapping) triples seen inside such groups:")
            lines.append("")
            for t, n in su_pairs.most_common(12):
                lines.append(f"- `{t}` x{n}")
            lines.append("")
        for fname, kn, triples in examples:
            lines += [f"Example in `{fname}`:", "", f"- KernelNameMin `{kn[:110]}...`",
                      f"- triples: {triples}", ""]
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text("\n".join(lines))
    print("\n".join(lines))


if __name__ == "__main__":
    main()
