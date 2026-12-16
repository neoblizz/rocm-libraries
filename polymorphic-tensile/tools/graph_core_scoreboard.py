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
When the evidence-gated arms are present (graph_core_eval.py, `<prefix>_gated_<arm>_pct`), their
median |log| is printed too; the last column lists every graph arm whose error is below zero's
(no arm is selected after the fact).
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

    gated = bool(rows) and f"{a.prefix}_gated_structure_pct" in rows[0]
    arms = ["structure", "anchored"] + (["gated_structure", "gated_anchored"] if gated else [])

    def line(name, rs):
        m = [float(r["meas_pct"]) for r in rs]
        pr = {arm: [float(r[f"{a.prefix}_{arm}_pct"]) for r in rs] for arm in arms}
        err = {arm: st.median(mlog(p, y) for p, y in zip(pr[arm], m)) for arm in arms}
        ez = st.median(mlog(0.0, y) for y in m)
        beat = [arm for arm in arms if err[arm] < ez]
        return (f"| {name} | {len(rs)} | "
                + " | ".join(fmt(rho(pr[arm], m), 3) for arm in arms) + " | "
                + " | ".join(fmt(err[arm]) for arm in arms)
                + f" | {fmt(ez)} | {', '.join(beat) if beat else 'none (zero wins)'} |")
    print(f"| family ({a.prefix.upper()}) | n | "
          + " | ".join(f"rho {arm.replace('_', ' ')}" for arm in arms) + " | "
          + " | ".join(f"med abs log {arm.replace('_', ' ')}" for arm in arms)
          + " | med abs log zero | graph arms below zero |")
    print("|---|---:|" + "---:|" * (2 * len(arms)) + "---:|---|")
    for fam in sorted(by):
        print(line(fam, by[fam]))
    print(line("**pooled (rows)**", rows))
    # problem-weighted: the median over problems of each problem's median error
    prob = collections.defaultdict(list)
    for r in rows:
        x = meas[r["mid"]]
        prob[(x["arch"], x["M"], x["N"], x["K"], x["batch"])].append(r)
    agg = {}
    for key in arms + ["zero"]:
        per = []
        for rs in prob.values():
            col = None if key == "zero" else f"{a.prefix}_{key}_pct"
            per.append(st.median(mlog(0.0 if col is None else float(r[col]),
                                      float(r["meas_pct"])) for r in rs))
        agg[key] = float(np.median(per))
    beat = [arm for arm in arms if agg[arm] < agg["zero"]]
    print(f"| **pooled (problems, n={len(prob)})** | {len(rows)} | " + "| " * len(arms)
          + " | ".join(fmt(agg[arm]) for arm in arms)
          + f" | {fmt(agg['zero'])} | {', '.join(beat) if beat else 'none (zero wins)'} |")
    return 0


if __name__ == "__main__":
    sys.exit(main())
