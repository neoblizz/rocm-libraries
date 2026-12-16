#!/usr/bin/env python3
# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT
"""Usage: make_uso_entries.py [--out entries.csv]

Build the entry set that tools/graph_edit.py `decide` runs over for the uso:mandatory /
StaggerU-off edit on gfx1201. Two sources, both already produced by earlier phases:

  1. the 10 LLM shapes that have a recorded candidate enumeration (so `decide` can emit a real
     shortlist and a guard decision for them), and
  2. one representative per populated Class 2/3 stratum from staggeru_classify.py's benchset
     (so every stratum the library actually populates gets a predicted delta).

Class 0 and Class 1 entries are covered at the population level instead -- see
`graph_edit.py scan`, whose output becomes the POPULATION rows of the same table.
"""
import argparse
import csv
import os

FIELDS = ["group", "M", "N", "K", "batch", "dtype", "solution_name", "MT", "effective_su"]
POOL = os.path.expanduser("~/pt-data/su0-retune/task3/candidates.csv")
BENCHSET = os.path.expanduser("~/pt-data/staggeru/classify_p3/benchset_gfx1201.csv")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pool", default=POOL)
    ap.add_argument("--benchset", default=BENCHSET)
    ap.add_argument("--out", default="entries_uso_gfx1201.csv")
    a = ap.parse_args()

    out, seen = [], set()
    for r in csv.DictReader(open(a.pool)):
        if r["group"] in seen:
            continue
        seen.add(r["group"])
        out.append({"group": r["group"], "M": r["M"], "N": r["N"], "K": r["K"],
                    "batch": r["batch"], "dtype": r["dtype"],
                    "solution_name": r["solution_name"], "MT": "", "effective_su": ""})
    per = set()
    for r in csv.DictReader(open(a.benchset)):
        if r["stratum"] in per:
            continue
        per.add(r["stratum"])
        out.append({"group": "stratum:" + r["stratum"], "M": r["M"], "N": r["N"], "K": r["K"],
                    "batch": r["batch"], "dtype": r["dtype"], "solution_name": "",
                    "MT": r["MT"], "effective_su": r["effective_SU"]})
    with open(a.out, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(out)
    print(f"{a.out}: {len(out)} entries "
          f"({len(seen)} measured LLM shapes + {len(per)} stratum representatives)")


if __name__ == "__main__":
    main()
