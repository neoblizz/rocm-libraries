#!/usr/bin/env python3
# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT
"""Usage: graph_core_scoreboard.py [--pred graph/eval/predictions.csv] [--prefix loco]

Held-out scoreboard for STATUS.md (orchestrator 09:52: report held-out rho AND magnitude error
against the zero predictor, per family and pooled, at every checkpoint).  Reads the per-row
held-out predictions written by graph_core_eval.py and prints a markdown table: for each case
family and pooled over all usable rows, Spearman of prediction vs measurement and the median
|log((100+p)/(100+m))| of the structure-only arm, the anchored arm and the zero predictor.
Pooled rows weight every row once; a second pooled line weights every problem once.  No fitting.
"""
import argparse
import collections
import csv
import math
import os
import statistics as st
import sys

import numpy as np
from scipy.stats import spearmanr

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import graph_core as gc  # noqa: E402


def mlog(p, m):
    return abs(math.log((100.0 + p) / (100.0 + m)))


def rho(ps, ms):
    if len(ps) < 3 or len(set(ps)) < 2 or len(set(ms)) < 2:
        return None
    return float(spearmanr(ps, ms).correlation)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--pred", default=os.path.join(gc.GRAPH_DIR, "eval", "predictions.csv"))
    ap.add_argument("--prefix", default="loco")
    a = ap.parse_args()
    meas = {r["mid"]: r for r in csv.DictReader(open(os.path.join(gc.GRAPH_DIR,
                                                                  "measurements.csv")))}
    rows = [r for r in csv.DictReader(open(a.pred))
            if r["usable"] == "1" and r.get(f"{a.prefix}_structure_pct")]
    by = collections.defaultdict(list)
    for r in rows:
        by[r["family"]].append(r)
    fmt = lambda v, nd=4: "—" if v is None else f"{v:.{nd}f}"

    def line(name, rs):
        m = [float(r["meas_pct"]) for r in rs]
        s = [float(r[f"{a.prefix}_structure_pct"]) for r in rs]
        an = [float(r[f"{a.prefix}_anchored_pct"]) for r in rs]
        es = st.median(mlog(p, y) for p, y in zip(s, m))
        ea = st.median(mlog(p, y) for p, y in zip(an, m))
        ez = st.median(mlog(0.0, y) for y in m)
        win = "graph" if min(es, ea) < ez else ("tie" if min(es, ea) == ez else "zero")
        return (f"| {name} | {len(rs)} | {fmt(rho(s, m), 3)} | {fmt(es)} | {fmt(rho(an, m), 3)} | "
                f"{fmt(ea)} | {fmt(ez)} | {win} |")
    print(f"| family ({a.prefix.upper()}) | n | rho structure | med abs log structure | "
          f"rho anchored | med abs log anchored | med abs log zero | magnitude winner |")
    print("|---|---:|---:|---:|---:|---:|---:|---|")
    for fam in sorted(by):
        print(line(fam, by[fam]))
    print(line("**pooled (rows)**", rows))
    # problem-weighted: the median over problems of each problem's median error
    prob = collections.defaultdict(list)
    for r in rows:
        x = meas[r["mid"]]
        prob[(x["arch"], x["M"], x["N"], x["K"], x["batch"])].append(r)
    agg = {}
    for key in ("structure", "anchored", "zero"):
        per = []
        for rs in prob.values():
            col = None if key == "zero" else f"{a.prefix}_{key}_pct"
            per.append(st.median(mlog(0.0 if col is None else float(r[col]),
                                      float(r["meas_pct"])) for r in rs))
        agg[key] = float(np.median(per))
    print(f"| **pooled (problems, n={len(prob)})** | {len(rows)} | | {fmt(agg['structure'])} | | "
          f"{fmt(agg['anchored'])} | {fmt(agg['zero'])} | "
          f"{'graph' if min(agg['structure'], agg['anchored']) < agg['zero'] else 'zero'} |")
    return 0


if __name__ == "__main__":
    sys.exit(main())
