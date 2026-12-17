#!/usr/bin/env python3
# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT
"""Usage: python3 tools/graph_reuse/closure_fields.py [--set graph/eval/graph-mag2-split.csv]

Structure only (no measured value is printed or used): for every row of an evaluation manifest,
the cell fields that the graph's forced closure changes between the closed reference
(tools/graph_core.py:apply_edit of base_edit) and the edited cell, counted by (case, arch,
changed fields). A row whose changed fields are all invisible to a backend (for stock Origami:
SU, mapping, shift, uso, kring) is a projected tie for that backend by construction.
"""
import argparse
import collections
import csv
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import graph_core_eval as ge  # noqa: E402

IGNORED = ("base_us", "note", "features", "_req")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--set", default="graph/eval/graph-mag2-split.csv")
    ap.add_argument("--measurements", default="graph/measurements.csv")
    a = ap.parse_args()
    want = [r["mid"] for r in csv.DictReader(open(a.set))]
    rows, _ = ge.prepare(a.measurements)
    by_mid = {x.r["mid"]: x for x in rows}
    missing = [m for m in want if m not in by_mid]
    count = collections.Counter()
    for m in want:
        if m in by_mid:
            x = by_mid[m]
            diff = sorted(k for k in set(x.cb) | set(x.ce)
                          if k not in IGNORED and str(x.cb.get(k)) != str(x.ce.get(k)))
            count[(x.r["case"], x.r["arch"], ",".join(diff) or "(none)")] += 1
    print("rows\tcase\tarch\tchanged_fields")
    for (case, arch, diff), n in sorted(count.items()):
        print(f"{n}\t{case}\t{arch}\t{diff}")
    print(f"total {sum(count.values())} of {len(want)} manifest rows; not prepared: {len(missing)}")


if __name__ == "__main__":
    main()
