#!/usr/bin/env python3
# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT
"""Usage: graph_mag_ident.py [--out graph/eval/graph-mag-identification.json]

Session graph-mag, deliverable 3 (notes/graph-core.md section 11, step 4): before any of
ws_probe_us, launch_us and split_wg_cost is used, check whether the phase-1 evaluation data
identify it; and how well the Stream-K block (t_fixed_us, sk_fixed_us, sk_tile_us) that phase 1
says transfers least is identified.  CPU only, no fitting, no new measurement.

At the phase-1 calibrated constants (graph/constants-v2.json), per arm (anchored, structure),
over the trainable rows of graph/measurements.csv (graph_core_eval.prepare / trainable):
  * support: the rows, problems, sources and families whose price moves when the constant does
    (graph_core_eval.identification);
  * local information: J[i, n] = d pred_i / d theta_n / sqrt(noise_i^2 + tau^2), theta in fit
    space (log for rho0 and I0), by central differences (forward at a bound);
    F = J^T J over all fitted constants; standard error SE_n = sqrt((F^-1)_nn); the largest
    |correlation| of n with another constant (from F^-1); F's condition number;
  * verdict (fixed here, before reading the output): IDENTIFIED iff >= 3 problems, >= 2 sources,
    SE_n below a quarter of the constant's bound width (in fit space) and max |corr| < 0.95;
    otherwise WEAK (support too thin), FLAT (SE too large) or CONFOUNDED (|corr| >= 0.95).
"""
import argparse
import json
import math
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import graph_core as gc  # noqa: E402
import graph_core_eval as ge  # noqa: E402

OUT = os.path.join(gc.GRAPH_DIR, "eval", "graph-mag-identification.json")
MEAS = os.path.join(gc.GRAPH_DIR, "measurements.csv")
FOCUS = ("ws_probe_us", "launch_us", "split_wg_cost", "t_fixed_us", "sk_fixed_us",
         "sk_tile_us", "kappa_camp", "rho0", "I0")


def to_fit(n, v):
    return math.log(v) if n in ge.LOG_PARAMS else v


def from_fit(n, t):
    return math.exp(t) if n in ge.LOG_PARAMS else t


def jacobian(rows, k, arm, names):
    s = np.array([math.sqrt(x.noise ** 2 + ge.TAU ** 2) for x in rows])
    J = np.zeros((len(rows), len(names)))
    for j, n in enumerate(names):
        lo, hi = (to_fit(n, b) for b in ge.BOUNDS[n])
        t = to_fit(n, k[n])
        h = 1e-4 * max(1.0, abs(t))
        tp, tm = min(t + h, hi), max(t - h, lo)
        kp, km = dict(k, **{n: from_fit(n, tp)}), dict(k, **{n: from_fit(n, tm)})
        dp = np.array([ge.predict_row(x, kp, arm) for x in rows])
        dm = np.array([ge.predict_row(x, km, arm) for x in rows])
        J[:, j] = (dp - dm) / (tp - tm) / s
    return J


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=OUT)
    a = ap.parse_args()
    k = gc.load_constants(gc.CONSTANTS_PATH)
    rows, _ = ge.prepare(MEAS)
    tr = [x for x in rows if ge.trainable(x)]
    names = sorted(ge.CASE_CONSTANTS)
    res = {"schema": "polymorphic-tensile/graph-mag-identification/1",
           "constants": {"path": os.path.relpath(gc.CONSTANTS_PATH, gc.PT)},
           "rule": "IDENTIFIED iff >=3 problems, >=2 sources, SE < bound width/4 (fit space), "
                   "max |corr| < 0.95", "n_trainable": len(tr), "arms": {}}
    for arm in ge.ARMS:
        sup = ge.identification(rows, k, arm)
        J = jacobian(tr, k, arm, names)
        F = J.T @ J
        w, _ = np.linalg.eigh(F)
        cov = np.linalg.pinv(F)
        se = np.sqrt(np.clip(np.diag(cov), 0, None))
        d = np.where(se > 0, se, 1.0)
        corr = cov / np.outer(d, d)
        out = {"condition_number": float(w.max() / max(w.min(), 1e-300)), "constants": {}}
        for j, n in enumerate(names):
            lo, hi = (to_fit(n, b) for b in ge.BOUNDS[n])
            others = [(abs(corr[j, i]), names[i]) for i in range(len(names)) if i != j]
            mc, partner = max(others)
            sp = sup[n]
            width = hi - lo
            verdict = ("WEAK" if sp["problems"] < 3 or sp["sources"] < 2 else
                       "FLAT" if se[j] >= width / 4 else
                       "CONFOUNDED" if mc >= 0.95 else "IDENTIFIED")
            out["constants"][n] = {"value": k[n], "fit_space_value": to_fit(n, k[n]),
                                   "bounds": list(ge.BOUNDS[n]), "rows": sp["rows"],
                                   "problems": sp["problems"], "sources": sp["sources"],
                                   "families": sp["families"], "se_fit_space": float(se[j]),
                                   "se_over_width": float(se[j] / width),
                                   "max_abs_corr": float(mc), "corr_partner": partner,
                                   "info_diag": float(F[j, j]), "verdict": verdict}
        res["arms"][arm] = out
        print(f"[{arm}] condition number {out['condition_number']:.3g}")
        print("| constant | value | rows | problems | sources | SE/width | max |corr| (with) "
              "| verdict |")
        print("|---|---:|---:|---:|---:|---:|---|---|")
        for n in FOCUS + tuple(x for x in names if x not in FOCUS):
            c = out["constants"][n]
            print(f"| {n} | {c['value']:.4g} | {c['rows']} | {c['problems']} | {c['sources']} | "
                  f"{c['se_over_width']:.3g} | {c['max_abs_corr']:.3f} ({c['corr_partner']}) | "
                  f"{c['verdict']} |")
    with open(a.out, "w") as fh:
        json.dump(res, fh, indent=1)
        fh.write("\n")
    print(f"wrote {os.path.relpath(a.out, gc.PT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
