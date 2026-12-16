#!/usr/bin/env python3
# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT
"""Usage: graph_core_ablate.py [--meas graph/measurements.csv] [--out graph/eval/cap_ablation.json]

Diagnose the cap/occupancy path with the committed data instead of absorbing it by refitting.

  1. Pin kappa_reuse (SHARED_OPERAND_REUSE) at fixed values and refit every other constant on
     all usable rows (anchored arm): the robust loss and the median |log ratio| per case family
     show which families pull kappa_reuse up and which pull it down.
  2. The cap/column rows (C/A, F/A, E1/OFF, COL/OFF) are listed with their prediction under
     each pin, so a sign or magnitude a single constant cannot reach is visible.
  3. The same fit under the legacy rectangle concurrency (graph_core.CONCURRENCY) shows what
     the resident-window change did.
No GPU.  In-sample diagnostics only (not a held-out score).
"""
import argparse
import collections
import json
import math
import os
import sys

import numpy as np
from scipy.optimize import least_squares

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import graph_core as gc  # noqa: E402
import graph_core_eval as ge  # noqa: E402

CAP_IDS = ("ccp_CA", "ccp_band_FA", "ucp_COL", "ucp_E1", "ucp_ON", "uso_col_col")


def fit_pinned(rows, pinned, arm="anchored"):
    k = ge.untrained()
    k.update(pinned)
    tr = [x for x in rows if x.ok and x.case not in ge.NO_TRAIN]
    fams = {x.fam for x in tr}
    names = [c for c, cs in ge.CASE_CONSTANTS.items() if fams & cs and c not in pinned]
    s = np.array([math.sqrt(x.noise ** 2 + ge.TAU ** 2) for x in tr])
    y = np.array([x.y for x in tr])

    def unpack(v):
        kk = dict(k)
        for n, val in zip(names, v):
            kk[n] = math.exp(val) if n in ge.LOG_PARAMS else float(val)
        return kk

    def resid(v):
        return (np.array([ge.predict_row(x, unpack(v), arm) for x in tr]) - y) / s
    x0, lo, hi = [], [], []
    for n in names:
        b = ge.BOUNDS[n]
        if n in ge.LOG_PARAMS:
            x0.append(math.log(min(max(k[n], b[0] * 1.01), b[1] * 0.99)))
            lo.append(math.log(b[0]))
            hi.append(math.log(b[1]))
        else:
            x0.append(min(max(k[n], b[0] + 1e-6), b[1] - 1e-6))
            lo.append(b[0])
            hi.append(b[1])
    best = None
    for start in (x0, [ge.ALT_START.get(n, v) for n, v in zip(names, x0)]):
        r = least_squares(resid, start, bounds=(lo, hi), loss="soft_l1", f_scale=1.0,
                          max_nfev=200)
        if best is None or r.cost < best.cost:
            best = r
    kk = unpack(best.x)
    per = collections.defaultdict(list)
    for x in tr:
        p = ge.predict_row(x, kk, arm)
        per[x.fam].append((abs(p - x.y), (p - x.y) / math.sqrt(x.noise ** 2 + ge.TAU ** 2)))
    fam = {f: {"n": len(v), "med_abs_log": float(np.median([a for a, _ in v])),
               "soft_l1_loss": float(sum(2 * (math.sqrt(1 + z * z) - 1) for _, z in v))}
           for f, v in sorted(per.items())}
    cap = [{"mid": x.r["mid"], "edit_id": x.r["edit_id"], "shape": x.r["shape"],
            "N": x.r["N"], "dtype": x.r["dtype"], "meas_pct": round(100 * math.expm1(x.y), 3),
            "noise_pct": round(100 * x.noise, 3),
            "pred_pct": round(100 * math.expm1(ge.predict_row(x, kk, arm)), 3)}
           for x in rows if x.ok and x.r["edit_id"] in CAP_IDS[:5]]
    return {"pinned": pinned, "fitted": {n: kk[n] for n in names},
            "total_soft_l1_loss": float(2 * best.cost), "families": fam, "cap_rows": cap}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--meas", default=os.path.join(gc.GRAPH_DIR, "measurements.csv"))
    ap.add_argument("--out", default=os.path.join(gc.GRAPH_DIR, "eval", "cap_ablation.json"))
    a = ap.parse_args()
    out = {"note": "in-sample diagnostics (anchored arm), not a held-out score",
           "window": [], "rectangle": None}
    rows, _ = ge.prepare(a.meas)
    for v in (0.0, 0.05, 0.1, 0.3, 0.6):
        r = fit_pinned(rows, {"kappa_reuse": v})
        out["window"].append(r)
        print(f"window kappa_reuse={v:<5} loss={r['total_soft_l1_loss']:.1f} " +
              " ".join(f"{f}={d['soft_l1_loss']:.1f}" for f, d in r["families"].items()),
              flush=True)
    free = fit_pinned(rows, {})
    out["window_free"] = free
    print(f"window free kappa_reuse={free['fitted'].get('kappa_reuse'):.4f} "
          f"loss={free['total_soft_l1_loss']:.1f}", flush=True)
    gc.CONCURRENCY = "rectangle"
    rows_r, _ = ge.prepare(a.meas)
    out["rectangle"] = fit_pinned(rows_r, {})
    gc.CONCURRENCY = "window"
    print(f"rectangle free kappa_reuse={out['rectangle']['fitted'].get('kappa_reuse'):.4f} "
          f"loss={out['rectangle']['total_soft_l1_loss']:.1f}", flush=True)
    with open(a.out, "w") as f:
        json.dump(ge._clean(out), f, indent=1)
        f.write("\n")
    print(f"wrote {os.path.relpath(a.out, gc.PT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
