#!/usr/bin/env python3
# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT
"""Usage: graph_core_eval.py [--meas graph/measurements.csv] [--out-dir graph/eval] [--quick]

Calibrate the graph-v2 delta model's few constants and evaluate it held-out.

  1. Structure first: every row's base and edited configuration is built by the edit algebra
     (graph_core.apply_edit, forced closure included) and its mechanism states are computed
     once.  Constants only enter at the end, so a fit is a few hundred cheap evaluations.
  2. Calibration: robust least squares on log time ratios, residual / sqrt(noise^2 + tau^2).
     A constant is fitted only when the training rows exercise its mechanism; otherwise it
     stays at its prior (graph_core.PRIOR_CONSTANTS) and the fold says so.
  3. Held-out folds: leave-one-case-study-out (LOCO) and leave-one-stratum-out (LOSO) over
     token band, rho band and K band.  Metrics per fold: Spearman, median |log ratio|,
     fraction within max(1 pp, 3 x noise), sign accuracy on resolved rows; baselines: zero
     model and the legacy predictor (graph-delta token-band rule / frozen phase predictions).
  4. Success criterion: per held-out case the graph PROPOSES the recovery pattern on its own
     (graph_core.compensate + pattern_lookup with that fold's constants), compared with the
     measured best compensation.
Writes graph/constants-v2.json, graph/eval/folds.csv, graph/eval/predictions.csv,
graph/eval/success.json, graph/eval/summary.md.  No GPU.
"""
import argparse
import collections
import copy
import csv
import json
import math
import os
import statistics as st
import sys

import numpy as np
from scipy.optimize import least_squares
from scipy.stats import spearmanr

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import graph_core as gc  # noqa: E402
import graph_core_ingest as gi  # noqa: E402

TAU = 0.01            # model error floor in the residual scale (1%), not fitted
CASE_CONSTANTS = {    # which cases inform which constants (identifiability)
    "kappa_camp": {"su_removal", "column_mode", "layout_remap", "option_b", "stride_shift"},
    "rho0": {"su_removal", "column_mode", "layout_remap", "option_b"},
    "I0": {"su_removal", "column_mode", "layout_remap", "option_b"},
    "kappa_local": {"layout_remap"},
    "launch_us": {"option_b"},
    "split_wg_cost": {"option_b"},
    "sk_fixed_us": {"streamk"},
    "t_fixed_us": {"streamk"},
    "ws_atomic": {"work_stealing"},
    "pow2_alias": {"su_removal", "stride_shift"},
}
BOUNDS = {"kappa_camp": (0.0, 5.0), "rho0": (0.05, 50.0), "I0": (1.0, 8192.0),
          "kappa_local": (0.0, 2.0), "launch_us": (0.0, 200.0), "split_wg_cost": (0.0, 2.0),
          "sk_fixed_us": (-2.0, 10.0), "t_fixed_us": (0.0, 9.0), "ws_atomic": (-0.2, 0.3),
          "pow2_alias": (-0.3, 0.6)}
LOG_PARAMS = {"rho0", "I0"}
NO_TRAIN_CASES = {"kernel_substitution", "codegen_kring"}   # unpriced codegen mechanisms


# ---------------------------------------------------------------------------
# Row preparation
# ---------------------------------------------------------------------------
class Row:
    __slots__ = ("r", "y", "noise", "kind", "cb", "ce", "sb", "se", "sk", "wqs", "legacy",
                 "case", "ok", "base_us")


def prepare(meas_path):
    rows = []
    k0 = gc.load_constants(None)
    for r in csv.DictReader(open(meas_path)):
        x = Row()
        x.r = r
        x.case = r["case"]
        m = gi.fnum(r["meas_pct"])
        if m is None:
            continue
        x.y = math.log1p(m / 100.0)
        nz = gi.fnum(r["noise_pct"])
        x.noise = (nz if nz is not None else 1.0) / 100.0
        x.ok = r["valid"] != "FAIL"
        cell = gi.row_cell(r)
        base, _, _ = gc.apply_edit(cell, gc.parse_edit(r["base_edit"]))
        edit, _, refusals = gc.apply_edit(base, gc.parse_edit(r["edit"]))
        x.cb, x.ce = base, edit
        x.base_us = cell.get("base_us")
        x.sk = None
        x.wqs = False
        x.sb = x.se = None
        if edit.get("TPS") == "SK" and base.get("TPS", "DP") != "SK":
            x.kind = "sk"
            x.sk = gc.streamk_structure(edit)
            x.wqs = bool(edit.get("WQS"))
            if x.sk is None:
                continue
        elif edit.get("WQS") and base.get("TPS") == "SK" and not base.get("WQS"):
            x.kind = "ws"
        elif edit.get("kring") and not base.get("kring"):
            x.kind = "kring"
            x.sb = gc.mechanism_state(base, k0)
            x.se = gc.mechanism_state(edit, k0)
        else:
            x.kind = "camp"
            x.sb = gc.mechanism_state(base, k0)
            x.se = gc.mechanism_state(edit, k0)
        x.legacy = legacy_pred(x)
        rows.append(x)
    return rows


def legacy_pred(x):
    """The predictor that existed before graph v2, in log units.

    camp/kring rows: graph-delta.json's rule -- the token-band spread value is lost when the
    spread collapses to 1 and gained when it appears (tools/graph_delta.py:435-449).
    sk/ws rows: the frozen pre-registered phase predictions recorded with the measurement."""
    r = x.r
    if x.kind in ("camp", "kring"):
        v = gc_spread_value(int(float(r["N"]))) / 100.0
        lost = (x.sb["S_stagger"] >= 2) and (x.se["S_stagger"] < 2)
        gained = (x.sb["S_stagger"] < 2) and (x.se["S_stagger"] >= 2)
        return math.log1p(v) * (1 if lost else (-1 if gained else 0))
    if x.kind == "sk":
        note = r["note"]
        if "frozen prediction" in note:
            try:
                p = float(note.split("frozen prediction")[1].split("%")[0])
                return math.log1p(max(-99.0, p) / 100.0)
            except ValueError:
                return 0.0
    for t in r["tags"].split(";"):
        if t.startswith("frozen_pred="):
            return math.log1p(float(t.split("=")[1]) / 100.0)
    return 0.0


def gc_spread_value(tokens):
    bands = [(0, 64, 14.8), (64, 256, 14.2), (256, 1024, 8.5), (1024, 4096, 0.0),
             (4096, 1 << 62, 0.6)]          # graph/graph-delta.json constants.spread_value_pct
    for lo, hi, v in bands:
        if lo <= tokens < hi:
            return v
    return 0.0


def predict_row(x, k):
    if x.kind == "sk":
        d = gc.streamk_from_structure(x.sk, k, x.wqs, x.base_us)
        return math.log1p(max(-0.99, d))
    if x.kind == "ws":
        return math.log1p(k["ws_atomic"])
    cb, _ = gc.log_cost(x.cb, k, x.base_us, x.sb)
    ce, _ = gc.log_cost(x.ce, k, x.base_us, x.se)
    return sum(ce.values()) - sum(cb.values())


# ---------------------------------------------------------------------------
# Calibration
# ---------------------------------------------------------------------------
def active_constants(train):
    cases = {x.case for x in train}
    return [c for c, cs in CASE_CONSTANTS.items() if cases & cs]


def fit(train, k_prior=None):
    k = dict(k_prior or gc.load_constants(None))
    names = active_constants(train)
    if not names:
        return k, names, None
    tr = [x for x in train if x.ok and x.case not in NO_TRAIN_CASES]
    s = np.array([math.sqrt(x.noise ** 2 + TAU ** 2) for x in tr])
    y = np.array([x.y for x in tr])

    def unpack(v):
        kk = dict(k)
        for n, val in zip(names, v):
            kk[n] = math.exp(val) if n in LOG_PARAMS else val
        return kk

    def resid(v):
        kk = unpack(v)
        p = np.array([predict_row(x, kk) for x in tr])
        return (p - y) / s

    x0, lo, hi = [], [], []
    for n in names:
        b = BOUNDS[n]
        if n in LOG_PARAMS:
            x0.append(math.log(min(max(k[n], b[0] * 1.01), b[1] * 0.99)))
            lo.append(math.log(b[0]))
            hi.append(math.log(b[1]))
        else:
            x0.append(min(max(k[n], b[0] + 1e-6), b[1] - 1e-6))
            lo.append(b[0])
            hi.append(b[1])
    best = None
    starts = [x0]
    # a second start for the camping block guards against the flat rho0/I0 valley
    alt = list(x0)
    for i, n in enumerate(names):
        if n == "kappa_camp":
            alt[i] = 0.3
        if n == "rho0":
            alt[i] = math.log(1.0)
        if n == "I0":
            alt[i] = math.log(16.0)
    starts.append(alt)
    for x_start in starts:
        res = least_squares(resid, x_start, bounds=(lo, hi), loss="soft_l1", f_scale=1.0,
                            max_nfev=400)
        if best is None or res.cost < best.cost:
            best = res
    return unpack(best.x), names, best


# ---------------------------------------------------------------------------
# Metrics
# ---------------------------------------------------------------------------
def metrics(test, preds, legacy=False):
    pts = [(x, p) for x, p in zip(test, preds) if x.ok]
    if not pts:
        return {}
    m = np.array([100 * math.expm1(x.y) for x, _ in pts])
    p = np.array([100 * math.expm1(pp) for _, pp in pts])
    nz = np.array([100 * x.noise for x, _ in pts])
    band = np.maximum(1.0, 3 * nz)
    out = {"n": len(pts)}
    if len(pts) >= 5 and np.std(m) > 0 and np.std(p) > 0:
        out["spearman"] = float(spearmanr(p, m).correlation)
    else:
        out["spearman"] = float("nan")
    out["med_abs_log"] = float(np.median(np.abs(np.log1p(p / 100) - np.log1p(m / 100))))
    out["within_noise"] = float(np.mean(np.abs(p - m) <= band))
    res = np.abs(m) > band
    if res.sum():
        out["sign_acc"] = float(np.mean(np.sign(p[res]) == np.sign(m[res])))
        out["n_resolved"] = int(res.sum())
    else:
        out["sign_acc"] = float("nan")
        out["n_resolved"] = 0
    return out


def fold_eval(rows, train_idx, test_idx, label, k_prior):
    train = [rows[i] for i in train_idx]
    test = [rows[i] for i in test_idx]
    k, names, res = fit(train, k_prior)
    preds = [predict_row(x, k) for x in test]
    mm = metrics(test, preds)
    z = metrics(test, [0.0] * len(test))
    lg = metrics(test, [x.legacy for x in test])
    return {"fold": label, "n_train": len(train), "fitted": names, "constants": k,
            "model": mm, "zero": z, "legacy": lg}, preds, k


# ---------------------------------------------------------------------------
# Success criterion: does the graph propose the right recovery pattern held out?
# ---------------------------------------------------------------------------
SUCCESS_CELLS = {
    # held-out case -> list of (label, cell-selector, requirement, measured candidate map)
    "layout_remap": "two-sided requirement on the four remap problems",
    "column_mode": "column-only requirement on the pinned mapping-1 problems",
    "option_b": "two-sided requirement on the option B problems",
    "su_removal": "column-only requirement on the fp8/f16 column-mode run cells",
    "streamk": "enable decision on the gfx942/gfx950 cells",
    "work_stealing": "enable decision for stealing on the four WS cells",
    "kernel_substitution": "inadmissible: never proposed; ranking of picks reported",
}


def measured_by_cell(rows, edit_ids):
    out = collections.defaultdict(dict)
    for x in rows:
        if x.r["edit_id"] in edit_ids and x.ok:
            out[(x.r["shape"], x.r["N"], x.r["dtype"], x.r["solution"])][x.r["edit_id"]] = \
                (100 * math.expm1(x.y), 100 * x.noise, x)
    return out


def success_layout(rows, k):
    """q128/down128/gate128/gate512: two-sided; candidates measured = off, panel, strip (+ B)."""
    cells = measured_by_cell(rows, {"remap_strip_off", "remap_strip_panel", "remap_strip_strip",
                                    "optb_b4", "optb_b8", "optb_b16"})
    out = []
    for key, arms in sorted(cells.items()):
        if "remap_strip_strip" not in arms:
            continue
        x = arms["remap_strip_strip"][2]
        base = gi.row_cell(x.r)
        comp = gc.compensate(base, "add_node(USO,mode=1)", "both", k)
        ranked = [(c["edit"], c["pred_delta_vs_base_pct"]) for c in comp["ranked"]]
        meas = {"none(USO only)": arms.get("remap_strip_off", (None,))[0],
                "add_node(PanelPitchA)": arms.get("remap_strip_panel", (None,))[0],
                "add_node(StripA)": arms["remap_strip_strip"][0]}
        for g in (4, 8, 16):
            if f"optb_b{g}" in arms:
                meas[f"add_node(SummationSplit,g={g},GSUC=0,GA=2)"] = arms[f"optb_b{g}"][0]
        best_meas = min((v, e) for e, v in meas.items() if v is not None)[1]
        top = ranked[0][0] if ranked else None
        pats = gc.pattern_lookup(base, "add_node(USO,mode=1)", "both", k)
        out.append({"cell": "/".join(map(str, key[:2])), "requirement": "both",
                    "trigger_pred": comp["trigger_pred_pct"], "ranked": ranked[:6],
                    "measured": meas, "measured_best": best_meas, "graph_top": top,
                    "top_is_measured_best": _same_family(top, best_meas),
                    "top2_contains_best": any(_same_family(e, best_meas) for e, _ in ranked[:2]),
                    "pred_best": dict(ranked).get(best_meas) if best_meas in dict(ranked) else
                    _family_pred(ranked, best_meas),
                    "meas_best_value": meas[best_meas],
                    "pattern_top": pats[0]["pattern"] if pats else None})
    return out


def _same_family(a, b):
    if a is None or b is None:
        return False
    fam = lambda e: ("strip" if "StripA" in e else "panel" if "PanelPitchA" in e else
                     "split" if "SummationSplit" in e else "rewire" if "mode=2" in e or
                     "StaggerUMapping" in e else e)
    return fam(a) == fam(b)


def _family_pred(ranked, best):
    for e, v in ranked:
        if _same_family(e, best):
            return v
    return None


def success_column(rows, k):
    """Column-only requirement: measured candidates = USO1 (no comp) and column mode (rewire)."""
    cells = measured_by_cell(rows, {"uso_col_col", "uso_col_uso1", "uso2_col", "uso1",
                                    "ccp_CA"})
    out = []
    for key, arms in sorted(cells.items()):
        col = arms.get("uso_col_col") or arms.get("uso2_col") or arms.get("ccp_CA")
        u1 = arms.get("uso_col_uso1") or arms.get("uso1")
        if not col or not u1:
            continue
        x = col[2]
        base = gi.row_cell(x.r)
        comp = gc.compensate(base, "add_node(USO,mode=1)", "col", k)
        ranked = [(c["edit"], c["pred_delta_vs_base_pct"]) for c in comp["ranked"]]
        meas = {"none(USO only)": u1[0], "add_node(USO,mode=2)": col[0]}
        best_meas = min((v, e) for e, v in meas.items())[1]
        resolved = abs(col[0] - u1[0]) > max(1.0, 3 * max(col[1], u1[1]))
        top = ranked[0][0] if ranked else None
        out.append({"cell": "/".join(map(str, key)), "requirement": "col",
                    "trigger_pred": comp["trigger_pred_pct"], "ranked": ranked[:4],
                    "measured": meas, "measured_best": best_meas, "resolved": resolved,
                    "graph_top": top, "top_is_measured_best": _same_family(top, best_meas)
                    if best_meas != "none(USO only)" else (top is None or
                                                           _pred_of(ranked, top) >= comp["trigger_pred_pct"] - 1.0),
                    "pred_rewire": _family_pred(ranked, "add_node(USO,mode=2)"),
                    "meas_rewire": col[0]})
    return out


def _pred_of(ranked, e):
    return dict(ranked).get(e, 0.0)


def success_optb(rows, k):
    cells = measured_by_cell(rows, {"optb_run_uso1", "optb_b4", "optb_b8", "optb_b16"})
    out = []
    for key, arms in sorted(cells.items()):
        if "optb_b4" not in arms:
            continue
        x = arms["optb_b4"][2]
        base = gi.row_cell(x.r)
        preds = {}
        for g in (4, 8, 16):
            p = gc.predict(base, gc.parse_edit(
                f"add_node(USO,mode=1);add_node(SummationSplit,g={g},GSUC=0,GA=2)"), k)
            preds[g] = p["delta_pct"]
        pu = gc.predict(base, gc.parse_edit("add_node(USO,mode=1)"), k)["delta_pct"]
        meas = {g: arms[f"optb_b{g}"][0] for g in (4, 8, 16) if f"optb_b{g}" in arms}
        mu = arms.get("optb_run_uso1", (None,))[0]
        out.append({"cell": "/".join(map(str, key[:2])), "pred_uso1": pu, "meas_uso1": mu,
                    "pred_g": preds, "meas_g": meas,
                    "graph_best_g": min(preds, key=preds.get),
                    "meas_best_g": min(meas, key=meas.get) if meas else None,
                    "graph_says_b4_recovers": preds[4] < pu,
                    "meas_b4_recovers": (meas.get(4) is not None and mu is not None and
                                         meas[4] < mu)})
    return out


def success_streamk(rows, k):
    out = []
    for x in rows:
        if x.case != "streamk" or not x.ok:
            continue
        p = 100 * math.expm1(predict_row(x, k))
        m = 100 * math.expm1(x.y)
        band = max(1.0, 3 * 100 * x.noise)
        out.append({"cell": x.r["shape"], "edit": x.r["edit_id"], "pred": p, "meas": m,
                    "graph_enables": p < -band, "measured_gain": m < -band,
                    "measured_loss": m > band})
    tp = sum(1 for o in out if o["graph_enables"] and o["measured_gain"])
    fp = sum(1 for o in out if o["graph_enables"] and not o["measured_gain"])
    fn = sum(1 for o in out if not o["graph_enables"] and o["measured_gain"])
    harm = sum(1 for o in out if o["graph_enables"] and o["measured_loss"])
    return {"cells": out, "enable_tp": tp, "enable_fp": fp, "missed_gains": fn,
            "enabled_but_slower": harm}


def success_ws(rows, k):
    out = []
    for x in rows:
        if x.r["edit_id"] != "ws_SQ":
            continue
        p = 100 * math.expm1(predict_row(x, k))
        out.append({"cell": x.r["shape"], "pred": p, "meas": 100 * math.expm1(x.y),
                    "graph_proposes_stealing": p < -1.0, "result_tag": x.r["tags"]})
    return out


def success_kernel(rows, k):
    by = collections.defaultdict(list)
    for x in rows:
        if x.case == "kernel_substitution":
            by[(x.r["shape"], x.r["N"], x.r["dtype"])].append(
                (100 * math.expm1(predict_row(x, k)), 100 * math.expm1(x.y), x.r["edit_id"]))
    out = []
    for key, v in sorted(by.items()):
        best_pred = min(v)[2]
        best_meas = min(v, key=lambda t: t[1])[2]
        out.append({"cell": "/".join(map(str, key)), "picks": v, "graph_best": best_pred,
                    "meas_best": best_meas, "agree": best_pred == best_meas,
                    "admissible": False})
    return out


def success_for(case, rows, k):
    if case == "layout_remap":
        return success_layout(rows, k)
    if case in ("column_mode", "su_removal"):
        return success_column(rows, k)
    if case == "option_b":
        return success_optb(rows, k)
    if case == "streamk":
        return success_streamk(rows, k)
    if case == "work_stealing":
        return success_ws(rows, k)
    if case == "kernel_substitution":
        return success_kernel(rows, k)
    return None


# ---------------------------------------------------------------------------
def fmt(v, nd=3):
    if v is None or (isinstance(v, float) and math.isnan(v)):
        return "n/a"
    return f"{v:.{nd}f}" if isinstance(v, float) else str(v)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--meas", default=os.path.join(gc.GRAPH_DIR, "measurements.csv"))
    ap.add_argument("--out-dir", default=os.path.join(gc.GRAPH_DIR, "eval"))
    ap.add_argument("--constants-out", default=gc.CONSTANTS_PATH)
    ap.add_argument("--quick", action="store_true", help="all-data fit only")
    a = ap.parse_args()
    os.makedirs(a.out_dir, exist_ok=True)
    rows = prepare(a.meas)
    print(f"prepared {len(rows)} rows "
          f"({collections.Counter(x.kind for x in rows)}, FAIL excluded: "
          f"{sum(not x.ok for x in rows)})")
    prior = gc.load_constants(None)
    allidx = list(range(len(rows)))
    full, preds_full, k_full = fold_eval(rows, allidx, allidx, "in-sample (all rows)", prior)
    print("in-sample:", {n: round(k_full[n], 4) for n in full["fitted"]}, full["model"])
    folds = [full]
    pred_table = {i: {"in_sample": p} for i, p in zip(allidx, preds_full)}
    success = {}
    if not a.quick:
        cases = sorted({x.case for x in rows})
        for c in cases:
            tr = [i for i in allidx if rows[i].case != c]
            te = [i for i in allidx if rows[i].case == c]
            f, ps, k = fold_eval(rows, tr, te, f"LOCO:{c}", prior)
            folds.append(f)
            for i, p in zip(te, ps):
                pred_table[i]["loco"] = p
            s = success_for(c, rows, k)
            if s is not None:
                success[c] = {"constants": {n: k[n] for n in f["fitted"]}, "result": s}
            print(f"LOCO {c:<20} n={f['model'].get('n')} model={_short(f['model'])} "
                  f"zero={_short(f['zero'])} legacy={_short(f['legacy'])}")
        for key in ("token_band", "rho_band", "k_band"):
            vals = sorted({x.r[key] for x in rows if x.r[key]})
            for v in vals:
                tr = [i for i in allidx if rows[i].r[key] != v]
                te = [i for i in allidx if rows[i].r[key] == v]
                if len(te) < 3:
                    continue
                f, ps, k = fold_eval(rows, tr, te, f"LOSO:{key}={v}", prior)
                folds.append(f)
                for i, p in zip(te, ps):
                    pred_table[i][f"loso_{key}"] = p
                print(f"LOSO {key}={v:<12} n={f['model'].get('n')} model={_short(f['model'])} "
                      f"zero={_short(f['zero'])} legacy={_short(f['legacy'])}")
    # outputs
    with open(os.path.join(a.out_dir, "folds.csv"), "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["fold", "n_test", "n_train", "fitted", "spearman", "med_abs_log",
                    "within_noise", "sign_acc", "n_resolved", "zero_spearman", "zero_med_abs_log",
                    "zero_within", "legacy_spearman", "legacy_med_abs_log", "legacy_within",
                    "legacy_sign_acc"])
        for f in folds:
            m, z, l = f["model"], f["zero"], f["legacy"]
            w.writerow([f["fold"], m.get("n"), f["n_train"], " ".join(f["fitted"]),
                        fmt(m.get("spearman")), fmt(m.get("med_abs_log"), 4),
                        fmt(m.get("within_noise")), fmt(m.get("sign_acc")), m.get("n_resolved"),
                        fmt(z.get("spearman")), fmt(z.get("med_abs_log"), 4),
                        fmt(z.get("within_noise")), fmt(l.get("spearman")),
                        fmt(l.get("med_abs_log"), 4), fmt(l.get("within_noise")),
                        fmt(l.get("sign_acc"))])
    with open(os.path.join(a.out_dir, "predictions.csv"), "w", newline="") as fh:
        w = csv.writer(fh)
        cols = ["in_sample", "loco", "loso_token_band", "loso_rho_band", "loso_k_band"]
        w.writerow(["mid", "case", "edit_id", "shape", "N", "dtype", "meas_pct", "noise_pct",
                    "legacy_pct"] + [c + "_pct" for c in cols] + ["source"])
        for i, x in enumerate(rows):
            w.writerow([x.r["mid"], x.case, x.r["edit_id"], x.r["shape"], x.r["N"], x.r["dtype"],
                        x.r["meas_pct"], x.r["noise_pct"], f"{100 * math.expm1(x.legacy):.3f}"]
                       + [f"{100 * math.expm1(pred_table[i][c]):.3f}" if c in pred_table[i]
                          else "" for c in cols] + [x.r["source"]])
    cal = {"schema": "polymorphic-tensile/graph-v2-constants/1",
           "generated_by": "tools/graph_core_eval.py (all-data fit)",
           "tau": TAU, "loss": "soft_l1 on (pred-meas)/sqrt(noise^2+tau^2), log time ratio",
           "n_rows": full["model"].get("n"),
           "constants": {n: {"value": k_full[n], "fitted": n in full["fitted"],
                             "informed_by_cases": sorted(CASE_CONSTANTS.get(n, [])),
                             "bounds": BOUNDS.get(n), **{kk: vv for kk, vv in
                                                         gc.PRIOR_CONSTANTS[n].items()
                                                         if kk != "value"}}
                         for n in gc.PRIOR_CONSTANTS}}
    with open(a.constants_out, "w") as fh:
        json.dump(cal, fh, indent=1)
        fh.write("\n")
    with open(os.path.join(a.out_dir, "success.json"), "w") as fh:
        json.dump(success, fh, indent=1, default=_jsonable)
        fh.write("\n")
    with open(os.path.join(a.out_dir, "folds.json"), "w") as fh:
        json.dump(folds, fh, indent=1, default=_jsonable)
        fh.write("\n")
    print(f"wrote {os.path.relpath(a.constants_out, gc.PT)} and {os.path.relpath(a.out_dir, gc.PT)}/")
    return 0


def _short(m):
    if not m:
        return "{}"
    return (f"rho_s={fmt(m.get('spearman'), 2)} |log|={fmt(m.get('med_abs_log'), 4)} "
            f"in={fmt(m.get('within_noise'), 2)} sign={fmt(m.get('sign_acc'), 2)}"
            f"/{m.get('n_resolved')}")


def _jsonable(o):
    if isinstance(o, (np.floating,)):
        return float(o)
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, set):
        return sorted(o)
    return str(o)


if __name__ == "__main__":
    sys.exit(main())
