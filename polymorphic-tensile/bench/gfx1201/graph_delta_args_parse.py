#!/usr/bin/env python3
# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT
"""Usage: graph_delta_args_parse.py RAW.log --out CSV

Decode the stagger triple each arm of graph_delta_args_probe.sh actually launched with, from the
`TENSILE_DB=0x40` kernel-argument dump in that script's raw log. Offline: no GPU.

The dump prints one line per argument, e.g.

    [4..7] internalArgs: 01 00 20 01 (18874369)

and `calculateInternalArgs()` packs the stagger group into the top half of that word
(ContractionSolution.hpp:899-906, ContractionSolution.cpp:2066-2082):

    bits [23:16] StaggerU      bits [28:24] StaggerUStrideShift      bits [31:29] StaggerUMapping

so 18874369 = 0x01200001 decodes to StaggerU 32, stride shift 1, mapping 0.
"""
import argparse
import csv
import re
import sys

CELL = re.compile(r"^=== (\S+) t=(\d+) (\w+) ===")
ARG = re.compile(r"internalArgs:\s+(?:[0-9a-fA-F]{2}\s+)+\((\d+)\)")
KERN = re.compile(r"(Cijk_\S+)")

USO_OF = {"base": "off", "map0": "off", "map1": "off", "su0": "off", "uso1": "on"}
ENV_OF = {"base": "(none)", "map0": "TENSILE_FIXED_STAGGERU_MAPPING=0",
          "map1": "TENSILE_FIXED_STAGGERU_MAPPING=1", "su0": "TENSILE_FIXED_STAGGERU=0",
          "uso1": "(none)"}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("raw")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()

    rows, cur = [], None
    for line in open(a.raw, errors="replace"):
        m = CELL.match(line)
        if m:
            if cur and cur["internalArg0"] != "":
                rows.append(cur)
            cur = {"shape": m.group(1), "tokens": int(m.group(2)), "arm": m.group(3),
                   "uso_flag": USO_OF.get(m.group(3), "?"), "env": ENV_OF.get(m.group(3), "?"),
                   "internalArg0": "", "StaggerU": "", "strideShift": "", "StaggerUMapping": "",
                   "kernel": ""}
            continue
        if cur is None:
            continue
        m = ARG.search(line)
        if m and cur["internalArg0"] == "":
            v = int(m.group(1))
            cur["internalArg0"] = f"0x{v:08x}"
            cur["StaggerU"] = (v >> 16) & 0xFF
            cur["strideShift"] = (v >> 24) & 0x1F
            cur["StaggerUMapping"] = (v >> 29) & 0x7
            continue
        m = KERN.search(line)
        if m and not cur["kernel"]:
            cur["kernel"] = m.group(1)
    if cur and cur["internalArg0"] != "":
        rows.append(cur)

    if not rows:
        print("no cells parsed", file=sys.stderr)
        return 1
    with open(a.out, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    print(f"wrote {a.out} ({len(rows)} arms)\n")

    print(f"{'shape':<20}{'tok':>6} {'arm':<6}{'uso':>5} {'internalArg0':>12} "
          f"{'SU':>4}{'shift':>6}{'map':>5}")
    for r in rows:
        print(f"{r['shape']:<20}{r['tokens']:>6} {r['arm']:<6}{r['uso_flag']:>5} "
              f"{r['internalArg0']:>12} {r['StaggerU']:>4}{r['strideShift']:>6}"
              f"{r['StaggerUMapping']:>5}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
