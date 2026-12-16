#!/usr/bin/env python3
# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT
"""Usage: graph_mag_lopo_supp.py [--out graph/eval/graph-mag-lopo-supplement.json]

Session graph-mag, codex-review-3 R14: a SUPPLEMENT to graph/graph-mag-constants.json, not a
replacement freeze and not a refit with new choices.  It re-runs exactly the committed fit
(tools/graph_mag_id.py fit3 / lopo on load_rows, both windows) and publishes, unrounded:
  * every leave-one-problem-out (LOPO) fold: the left-out problem, its fitted kappa_camp, rho0,
    I0, bound flags and cost;
  * every row's in-sample and LOPO prediction (log and percent, full float precision);
  * the per-band LOPO Spearman from the unrounded predictions next to the value recomputed from
    the 4-decimal percentages published in the constants file (the R14 compute-band tie);
  * the one-vote-per-problem LOPO view (per-problem mean |log|, median over problems), as a
    difference of medians (the frame of the row-level scores) and as a median paired gap.
Fails closed: it refuses to write unless the full-data constants, every published rounded
fit/LOPO percentage and every published summary statistic reproduce exactly.
"""
import argparse
import collections
import json
import math
import os
import sys

import numpy as np
from scipy.stats import spearmanr

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import graph_mag_id as gm  # noqa: E402

PT = gm.PT
CONST = gm.CONST_OUT
CONST_SHA = "bc4df1a6"            # prefix of the committed graph/graph-mag-constants.json


def lopo_folds(rows):
    preds, folds = {}, []
    for prob in sorted({x.prob for x in rows}):
        tr = [x for x in rows if x.prob != prob]
        k, cost, at = gm.fit3(tr)
        folds.append({"left_out": {"M": int(prob[0]), "N": int(prob[1]), "K": int(prob[2])},
                      "n_train_rows": len(tr),
                      "constants": {n: k[n] for n in gm.CAMP3},
                      "at_bound": at, "cost": cost,
                      "cells": sorted(x.cid for x in rows if x.prob == prob)})
        for x in rows:
            if x.prob == prob:
                preds[x.cid] = gm.pred(x, k)
    return [preds[x.cid] for x in rows], folds


def rho(p, m):
    if len(p) < 5 or np.std(p) == 0 or np.std(m) == 0:
        return None
    return float(spearmanr(p, m).correlation)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join(PT, "graph", "eval",
                                                  "graph-mag-lopo-supplement.json"))
    a = ap.parse_args()
    pub = json.load(open(CONST))
    if not gm.sha256(CONST).startswith(CONST_SHA):
        raise gm.Refused("graph/graph-mag-constants.json is not the committed fit")
    for f, path in (("cells", gm.CELLS_CSV), ("probe", gm.PROBE_CSV)):
        if gm.sha256(path) != pub[f]["sha256"]:
            raise gm.Refused(f"{f} input differs from the one the constants were fitted on")
    out = {"schema": "polymorphic-tensile/graph-mag-lopo-supplement/1",
           "supplements": {"path": os.path.relpath(CONST, PT), "sha256": gm.sha256(CONST)},
           "code_commit": gm.git_head(),
           "note": "codex-review-3 R14: unrounded LOPO folds and predictions of the committed "
                   "fit; not a replacement freeze; every published value reproduced first",
           "windows": {}}
    for win in ("primary", "probe"):
        p = pub["windows"][win]
        rows = gm.load_rows(win)
        k, cost, at = gm.fit3(rows)
        if {n: k[n] for n in gm.CAMP3} != p["constants"] or cost != p["cost"]:
            raise gm.Refused(f"[{win}] full-data fit does not reproduce the published constants")
        p_fit = [gm.pred(x, k) for x in rows]
        p_lopo, folds = lopo_folds(rows)
        pubrows = {r["cell_id"]: r for r in p["rows"]}
        if [x.cid for x in rows] != [r["cell_id"] for r in p["rows"]]:
            raise gm.Refused(f"[{win}] row set or order differs from the published rows")
        for x, pf, pl in zip(rows, p_fit, p_lopo):
            r = pubrows[x.cid]
            if (round(100 * math.expm1(pf), 4), round(100 * math.expm1(pl), 4)) != (
                    r["fit_pct"], r["lopo_pct"]):
                raise gm.Refused(f"[{win}] {x.cid}: published fit/LOPO percentage not reproduced")
        if gm.score(rows, p_lopo) != p["lopo"] or gm.score(rows, p_fit) != p["in_sample"]:
            raise gm.Refused(f"[{win}] published summary statistics not reproduced")
        if gm.by(rows, p_lopo, lambda x: x.band) != p["lopo_rho_band"]:
            raise gm.Refused(f"[{win}] published per-band LOPO statistics not reproduced")
        bands = {}
        for b in ("memory", "transition", "compute"):
            sel = [i for i, x in enumerate(rows) if x.band == b]
            m = np.array([rows[i].meas for i in sel])
            pu = np.array([100 * math.expm1(p_lopo[i]) for i in sel])
            pr = np.array([pubrows[rows[i].cid]["lopo_pct"] for i in sel])
            bands[b] = {"n": len(sel), "spearman_unrounded": rho(pu, m),
                        "spearman_from_published_4dp": rho(pr, m),
                        "min_gap_between_lopo_pct": float(np.min(np.diff(np.sort(pu))))
                        if len(sel) > 1 else None}
        per_prob = collections.defaultdict(lambda: [[], []])
        for x, pl in zip(rows, p_lopo):
            per_prob[x.prob][0].append(gm.mlog(100 * math.expm1(pl), x.meas))
            per_prob[x.prob][1].append(gm.mlog(0.0, x.meas))
        g = np.array([np.mean(v[0]) for v in per_prob.values()])
        z = np.array([np.mean(v[1]) for v in per_prob.values()])
        out["windows"][win] = {
            "full_fit": {"constants": {n: k[n] for n in gm.CAMP3}, "at_bound": at, "cost": cost},
            "folds": folds,
            "fold_constant_range": {n: [min(f["constants"][n] for f in folds),
                                        max(f["constants"][n] for f in folds)]
                                    for n in gm.CAMP3},
            "folds_at_I0_upper": sum(f["at_bound"]["I0"] == "upper" for f in folds),
            "band_spearman": bands,
            "per_problem": {"problems": len(g), "median_lopo_abs_log": float(np.median(g)),
                            "median_zero_abs_log": float(np.median(z)),
                            "difference_of_medians_lopo_minus_zero":
                                float(np.median(g)) - float(np.median(z)),
                            "median_of_paired_gaps_lopo_minus_zero": float(np.median(g - z)),
                            "rows_view_gap_lopo_minus_zero":
                                p["lopo"]["med_abs_log"] - p["lopo"]["zero_med_abs_log"]},
            "rows": [{"cell_id": x.cid, "problem": list(map(int, x.prob)), "band": x.band,
                      "meas_pct": x.meas, "floor_pct": 100 * x.noise,
                      "fit_log": pf, "lopo_log": pl,
                      "fit_pct": 100 * math.expm1(pf), "lopo_pct": 100 * math.expm1(pl)}
                     for x, pf, pl in zip(rows, p_fit, p_lopo)]}
        w = out["windows"][win]
        print(f"[{win}] {len(folds)} folds reproduced; I0 at upper in "
              f"{w['folds_at_I0_upper']}/{len(folds)}; fold ranges "
              f"{ {n: [round(v, 4) for v in r] for n, r in w['fold_constant_range'].items()} }")
        for b, v in bands.items():
            print(f"   {b:<10} rho unrounded {v['spearman_unrounded']}  from 4dp "
                  f"{v['spearman_from_published_4dp']}  min gap {v['min_gap_between_lopo_pct']}")
        pp = w["per_problem"]
        print(f"   per problem: LOPO {pp['median_lopo_abs_log']:.6f} zero "
              f"{pp['median_zero_abs_log']:.6f} difference of medians "
              f"{pp['difference_of_medians_lopo_minus_zero']:+.6f}, median paired gap "
              f"{pp['median_of_paired_gaps_lopo_minus_zero']:+.6f}"
              f" (rows view {pp['rows_view_gap_lopo_minus_zero']:+.6f})")
    with open(a.out, "w") as fh:
        json.dump(out, fh, indent=1)
        fh.write("\n")
    print(f"wrote {a.out} sha256 {gm.sha256(a.out)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
