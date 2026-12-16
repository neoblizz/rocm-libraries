#!/usr/bin/env python3
# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT
"""Usage: graph_core_eval.py [--meas graph/measurements.csv] [--out-dir graph/eval]
                            [--folds all|loco|insample]

Calibrate the graph-v2 delta model's few constants and evaluate it held out.

Rows.  A row is fitted or scored only if valid == "yes" and its `exclude` field is empty.
  Unvalidated and FAIL rows, dispatch mismatches, replicates, ledger-only paths and the held-out
  P3 rows are written to graph/eval/ledger.csv instead.  kernel_substitution and codegen_kring
  rows are scored but never train.
Arms.  "anchored": the model may use each row's measured incumbent time (base_us; the A time for
  work-stealing rows) wherever it needs an absolute time.  "structure": base_us is removed from
  the cell and from the argument, train and test alike, and the roofline estimate stands in.
  Each arm is fitted and reported separately.
S/Q.  Stealing on top of a queue arm is priced by composition from the incumbent,
  (1 + S/A)/(1 + Q/A) - 1, never from an observed Q time.
Folds.  LOCO over case FAMILIES.  Stream-K and work stealing are held out together because they
  share the same triads.  LOSO runs over token band, rho band, K band and grid fill (workgroups
  per CU).  Before fitting, every fold PURGES each training row that shares a problem
  (arch, M, N, K, batch) or any cited source line, span or key with a test row.  Purge counts
  and actual fit counts are reported.
Metrics, per fold and arm:
  - Spearman and median |log((100+p)/(100+m))|;
  - within ONE recorded floor, on rows whose noise is a measured null/A-A floor only;
  - within max(1 pp, 3 x noise) (lenient, all rows), with proxy-noise rows reported separately;
  - sign accuracy on resolved rows.
  Baselines: zero, the legacy predictors (frozen phase predictions or the graph-delta token
  rule), and the UNTRAINED model (prior constants).
Success.  Closed menus of admissible candidates measured in the SAME run on the same problem and
  pin, with the trigger ("keep") as a candidate.
  - Decision rule: the graph picks its lowest prediction, but only displaces keep when it
    predicts a gain larger than 1 pp. The threshold is fixed before testing.
  - Scoring: strict (the pick is the unique measured best), near (within one floor of the
    measured best) or miss. Graph ties are reported as ties.
  - Pricing: the rank of the measured best in the graph's order is reported. So is whether the
    measured best's prediction lies within the fold's stated band of the top prediction. The
    band is the 80th percentile of the fold's training |pred - meas| in pp.
  - Open menu: the recovery pattern the graph proposes on its own (graph_core.pattern_lookup
    with the fold's constants) is reported for the same problem.
Writes graph/constants-v2.json and graph/eval/{folds.csv,folds.json,predictions.csv,
  predictions.csv.sha256,success.json,ledger.csv}. No GPU.  predictions.csv.sha256 binds the
  generated predictions (graph_core_scoreboard.py refuses a file that does not match it).
"""
import argparse
import collections
import csv
import hashlib
import json
import math
import os
import re
import sys
import time

import numpy as np
from scipy.optimize import least_squares
from scipy.stats import spearmanr

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import graph_core as gc  # noqa: E402
import graph_core_ingest as gi  # noqa: E402

TAU = 0.01            # model error floor in the residual scale (1%), not fitted
DECIDE_PP = 1.0       # pre-action decision threshold (same rule as the P3 freeze)
FAMILY = {"streamk": "streamk+ws", "work_stealing": "streamk+ws"}
CAMP = {"su_removal", "column_mode", "col_stagger_cap", "layout_remap", "option_b",
        "stride_shift"}
CASE_CONSTANTS = {    # which case families inform which constants (identifiability)
    "kappa_camp": CAMP, "rho0": CAMP - {"stride_shift"}, "I0": CAMP - {"stride_shift"},
    "kappa_reuse": {"su_removal", "column_mode", "col_stagger_cap"},
    "kappa_local": {"layout_remap"},
    "launch_us": {"option_b"}, "split_wg_cost": {"option_b"},
    "sk_fixed_us": {"streamk+ws"}, "t_fixed_us": {"streamk+ws"},
    "sk_tile_us": {"streamk+ws"}, "ws_probe_us": {"streamk+ws"},
    "pow2_alias": {"su_removal", "stride_shift"},
}
BOUNDS = {"kappa_camp": (0.0, 5.0), "rho0": (0.05, 50.0), "I0": (1.0, 8192.0),
          "kappa_reuse": (0.0, 2.0), "kappa_local": (0.0, 2.0), "launch_us": (0.0, 200.0),
          "split_wg_cost": (0.0, 2.0), "sk_fixed_us": (-2.0, 10.0), "t_fixed_us": (0.0, 9.0),
          "sk_tile_us": (-1.0, 5.0), "ws_probe_us": (-5.0, 20.0), "pow2_alias": (-0.3, 0.6)}
LOG_PARAMS = {"rho0", "I0"}
ALT_START = {"kappa_camp": 0.3, "rho0": math.log(1.0), "I0": math.log(16.0),
             "kappa_reuse": 0.2, "t_fixed_us": 3.0, "sk_tile_us": 0.5, "ws_probe_us": 0.5}
NO_TRAIN = {"kernel_substitution", "codegen_kring"}       # unpriced codegen mechanisms


def trainable(x):
    """A row may enter a fit or a band: valid, priced family, and not from a run whose null arm
    failed parity (null_failed: scored as a test row, never trained on; codex-review-2 09:15)."""
    return x.ok and x.case not in NO_TRAIN and "null_failed" not in str(x.r.get("tags", ""))
ARMS = ("anchored", "structure")
FLOOR_PREFIX = ("measured", "median |null", "cost-window null", "source SD of N/A")
SPAN_RE = re.compile(r"([A-Za-z0-9_.\-/]+\.(?:csv|json|md|py))(?::([0-9][0-9,\-]*)|#([\w\[\]]+))?")


def family(case):
    return FAMILY.get(case, case)


def spans(src):
    """Cited source tokens: (file, line) for every line of a cited range, (file, '#key')."""
    out = set()
    for m in SPAN_RE.finditer(src or ""):
        f = m.group(1)
        if m.group(2):
            for part in m.group(2).split(","):
                if "-" in part:
                    a, b = (part.split("-") + [""])[:2]
                    if a.isdigit() and b.isdigit():
                        out.update((f, i) for i in range(int(a), int(b) + 1))
                elif part.isdigit():
                    out.add((f, int(part)))
        elif m.group(3):
            out.add((f, "#" + m.group(3)))
        else:
            out.add((f, "*"))
    return out


def fill_band(wg_per_cu):
    for hi, name in ((1.0, "fill<1"), (4.0, "fill1-4"), (16.0, "fill4-16")):
        if wg_per_cu < hi:
            return name
    return "fill>=16"


def tag(r, name):
    for t in r["tags"].split(";"):
        if t.startswith(name + "="):
            return t.split("=", 1)[1]
    return None


# ---------------------------------------------------------------------------
# Row preparation
# ---------------------------------------------------------------------------
class Row:
    __slots__ = ("i", "r", "y", "noise", "floor", "kind", "cb", "ce", "sb", "se", "sk", "wqs",
                 "legacy", "case", "fam", "ok", "why", "base_us", "prob", "spans", "fill")


def _strip(cell):
    return {k: v for k, v in cell.items() if k != "base_us"}


def prepare(meas_path):
    rows, ledger = [], []
    for r in csv.DictReader(open(meas_path)):
        m = gi.fnum(r["meas_pct"])
        if m is None:
            ledger.append((r, "no numeric delta"))
            continue
        x = Row()
        x.r, x.case, x.fam = r, r["case"], family(r["case"])
        x.y = math.log1p(m / 100.0)
        nz = gi.fnum(r["noise_pct"])
        x.noise = (nz if nz is not None else 1.0) / 100.0
        x.floor = nz is not None and r["noise_kind"].startswith(FLOOR_PREFIX)
        x.why = ("" if r["valid"] == "yes" else f"valid={r['valid']}") or r["exclude"]
        x.ok = not x.why
        x.prob = "|".join(str(r[c]) for c in ("arch", "M", "N", "K", "batch"))
        x.spans = spans(r["source"])
        try:
            cell = gi.row_cell(r)
            base, _, _ = gc.apply_edit(cell, gc.parse_edit(r["base_edit"]))
            edit, _, _ = gc.apply_edit(base, gc.parse_edit(r["edit"]))
        except Exception as ex:                        # fail closed: ledger, never price
            ledger.append((r, f"edit algebra refused: {ex}"))
            continue
        x.base_us = cell.get("base_us")
        x.cb, x.ce = _strip(base), _strip(edit)
        x.sk, x.wqs, x.sb, x.se = None, False, None, None
        try:
            rg = gc.regime(x.cb)
            x.fill = fill_band(rg["wg"] / gc.arch_of(x.cb)["cu"])
            if edit.get("TPS") == "SK" and base.get("TPS", "DP") != "SK":
                x.kind = "sk"
                x.sk = gc.streamk_structure(x.ce)
                x.wqs = bool(edit.get("WQS"))
            elif edit.get("WQS") and base.get("TPS") == "SK" and not base.get("WQS"):
                x.kind = "ws"                          # S/Q, composed from the incumbent A
                x.sk = gc.streamk_structure(x.cb)
                a = gi.fnum(tag(r, "anchor_A_us") or "")
                x.base_us = a                          # the A anchor, never the observed Q
            else:
                x.kind = "kring" if edit.get("kring") and not base.get("kring") else "camp"
                x.sb = gc.mechanism_state(x.cb)
                x.se = gc.mechanism_state(x.ce)
            if x.kind in ("sk", "ws") and x.sk is None:
                raise ValueError("Stream-K structure undefined")
        except Exception as ex:
            ledger.append((r, f"unpriced: {type(ex).__name__}: {ex}"))
            continue
        x.legacy = legacy_pred(x)
        x.i = len(rows)
        rows.append(x)
        if not x.ok:
            ledger.append((r, x.why))
    return rows, ledger


def legacy_pred(x):
    """The predictor that existed before graph v2, in log units: a frozen pre-registered
    prediction when the row carries one (any kind, K-ring included), else graph-delta.json's
    token-band rule for stagger edits (tools/graph_delta.py:435-449), else 0."""
    r = x.r
    fp = tag(r, "frozen_pred")
    if fp not in (None, ""):
        try:
            return math.log1p(float(fp) / 100.0)
        except ValueError:
            pass
    if "frozen prediction" in r["note"]:
        try:
            p = float(r["note"].split("frozen prediction")[1].split("%")[0])
            return math.log1p(max(-99.0, p) / 100.0)
        except ValueError:
            return 0.0
    if x.kind in ("camp", "kring"):
        v = gc_spread_value(int(float(r["N"]))) / 100.0
        lost = (x.sb["S_stagger"] >= 2) and (x.se["S_stagger"] < 2)
        gained = (x.sb["S_stagger"] < 2) and (x.se["S_stagger"] >= 2)
        return math.log1p(v) * (1 if lost else (-1 if gained else 0))
    return 0.0


def gc_spread_value(tokens):
    bands = [(0, 64, 14.8), (64, 256, 14.2), (256, 1024, 8.5), (1024, 4096, 0.0),
             (4096, 1 << 62, 0.6)]          # graph/graph-delta.json constants.spread_value_pct
    for lo, hi, v in bands:
        if lo <= tokens < hi:
            return v
    return 0.0


def predict_row(x, k, arm):
    bu = x.base_us if arm == "anchored" else None
    if x.kind == "sk":
        return math.log1p(max(-0.99, gc.streamk_from_structure(x.sk, k, x.wqs, bu)))
    if x.kind == "ws":
        ds = gc.streamk_from_structure(x.sk, k, True, bu)
        dq = gc.streamk_from_structure(x.sk, k, False, bu)
        return math.log1p(max(-0.99, ds)) - math.log1p(max(-0.99, dq))
    cb, _ = gc.log_cost(x.cb, k, bu, x.sb)
    ce, _ = gc.log_cost(x.ce, k, bu, x.se)
    return sum(ce.values()) - sum(cb.values())


# ---------------------------------------------------------------------------
# Calibration
# ---------------------------------------------------------------------------
def untrained():
    return {n: v["value"] for n, v in gc.PRIOR_CONSTANTS.items()}


def fit(train, arm):
    k = untrained()
    tr = [x for x in train if trainable(x)]
    fams = {x.fam for x in tr}
    names = [c for c, cs in CASE_CONSTANTS.items() if fams & cs]
    if not names or not tr:
        return k, [], len(tr)
    s = np.array([math.sqrt(x.noise ** 2 + TAU ** 2) for x in tr])
    y = np.array([x.y for x in tr])

    def unpack(v):
        kk = dict(k)
        for n, val in zip(names, v):
            kk[n] = math.exp(val) if n in LOG_PARAMS else float(val)
        return kk

    def resid(v):
        kk = unpack(v)
        return (np.array([predict_row(x, kk, arm) for x in tr]) - y) / s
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
    alt = [ALT_START.get(n, v) for n, v in zip(names, x0)]
    best = None
    for start in (x0, alt):
        res = least_squares(resid, start, bounds=(lo, hi), loss="soft_l1", f_scale=1.0,
                            max_nfev=200)
        if best is None or res.cost < best.cost:
            best = res
    return unpack(best.x), names, len(tr)


# ---------------------------------------------------------------------------
# Metrics
# ---------------------------------------------------------------------------
def metrics(test, preds):
    pts = [(x, p) for x, p in zip(test, preds) if x.ok]
    if not pts:
        return {"n": 0}
    m = np.array([100 * math.expm1(x.y) for x, _ in pts])
    p = np.array([100 * math.expm1(pp) for _, pp in pts])
    nz = np.array([100 * x.noise for x, _ in pts])
    fl = np.array([x.floor for x, _ in pts])
    lenient = np.maximum(1.0, 3 * nz)
    out = {"n": len(pts)}
    out["spearman"] = (float(spearmanr(p, m).correlation)
                       if len(pts) >= 5 and np.std(m) > 0 and np.std(p) > 0 else None)
    out["med_abs_log"] = float(np.median(np.abs(np.log((100 + p) / (100 + m)))))
    out["n_floor"] = int(fl.sum())
    out["within_one_floor"] = (float(np.mean(np.abs(p - m)[fl] <= nz[fl])) if fl.any()
                               else None)
    out["within_lenient"] = float(np.mean(np.abs(p - m) <= lenient))
    out["n_proxy"] = int((~fl).sum())
    out["within_lenient_proxy"] = (float(np.mean(np.abs(p - m)[~fl] <= lenient[~fl]))
                                   if (~fl).any() else None)
    res = np.abs(m) > lenient
    out["n_resolved"] = int(res.sum())
    out["sign_acc"] = float(np.mean(np.sign(p[res]) == np.sign(m[res]))) if res.sum() else None
    return out


def band_pp(train, k, arm):
    """Pre-action band: 80th percentile of |pred - meas| (pp) on the fold's training rows."""
    tr = [x for x in train if trainable(x)]
    if not tr:
        return None
    e = [abs(100 * math.expm1(predict_row(x, k, arm)) - 100 * math.expm1(x.y)) for x in tr]
    return float(np.percentile(e, 80))


def purge(rows, train_idx, test_idx):
    probs = {rows[i].prob for i in test_idx}
    sp = set()
    for i in test_idx:
        sp |= rows[i].spans
    sp_files = {f for f, ln in sp if ln == "*"}
    keep, n_prob, n_src = [], 0, 0
    for i in train_idx:
        x = rows[i]
        if x.prob in probs:
            n_prob += 1
        elif (x.spans & sp) or any(f in sp_files for f, _ in x.spans) or \
                any(ln == "*" and any(f == g for g, _ in sp) for f, ln in x.spans):
            n_src += 1
        else:
            keep.append(i)
    return keep, n_prob, n_src


GATE_MIN = 5            # active training rows a (term, regime) needs before it may be priced
ACTIVE_DLOG = 1e-6      # a term is active on a row when its |log delta| exceeds this
SK_TERM = "STREAMK"     # a Stream-K / stealing price is gated as one term


def term_deltas(x, k, arm):
    """Per-term log deltas of a row (their sum is predict_row)."""
    if x.kind in ("sk", "ws"):
        return {SK_TERM: predict_row(x, k, arm)}
    bu = x.base_us if arm == "anchored" else None
    cb, _ = gc.log_cost(x.cb, k, bu, x.sb)
    ce, _ = gc.log_cost(x.ce, k, bu, x.se)
    return {m: ce.get(m, 0.0) - cb.get(m, 0.0) for m in set(cb) | set(ce)}


def learn_gates(train, k, arm):
    """Evidence-gated edge regimes, learned from TRAINING rows only (orchestrator 09:52: improve
    magnitude through graph structure, not by refitting).  For every priced term (the perf edge
    `perf:<term>->TIME`) and roofline band, the term stays priced in that band only if, on the
    training rows where it is active, the median |log error| WITH it is below the median WITHOUT
    it; with fewer than GATE_MIN active rows the term abstains there.  Constants are untouched:
    a gate only switches an edge off in a regime, exactly like a term-level cut."""
    acc = collections.defaultdict(lambda: ([], [], set()))
    for x in train:
        if not trainable(x):
            continue
        td = term_deltas(x, k, arm)
        tot = sum(td.values())
        for m, d in td.items():
            if abs(d) <= ACTIVE_DLOG:
                continue
            w, wo, probs = acc[(m, x.r["rho_band"])]
            w.append(abs(tot - x.y))
            wo.append(abs(tot - d - x.y))
            probs.add(x.prob)
    keep, report = set(), {}
    for (m, b), (w, wo, probs) in sorted(acc.items()):
        ok = len(w) >= GATE_MIN and float(np.median(w)) < float(np.median(wo))
        if ok:
            keep.add((m, b))
        # n_problems is reported, not used: GATE_MIN counts rows (fixed before the first run),
        # and 5 rows can come from fewer than 5 problems (Codex 10:25)
        report[f"{m}@{b}"] = {"n_active": len(w), "n_problems": len(probs),
                              "med_err_with": round(float(np.median(w)), 5),
                              "med_err_without": round(float(np.median(wo)), 5), "priced": ok}
    return keep, report


def predict_gated(x, k, arm, keep):
    """(gated log delta, active): active is True when at least one RETAINED term has
    |dlog| > ACTIVE_DLOG on the row, the same threshold learn_gates uses (Codex 10:25)."""
    on = [d for m, d in term_deltas(x, k, arm).items() if (m, x.r["rho_band"]) in keep]
    return sum(on), any(abs(d) > ACTIVE_DLOG for d in on)


def fold_eval(rows, train_idx, test_idx, label, do_purge=True):
    if do_purge:
        train_idx, n_prob, n_src = purge(rows, train_idx, test_idx)
    else:
        n_prob = n_src = 0
    train = [rows[i] for i in train_idx]
    test = [rows[i] for i in test_idx]
    out = {"fold": label, "n_test": sum(1 for x in test if x.ok),
           "n_train_usable": sum(1 for x in train if trainable(x)),
           "purged_same_problem": n_prob, "purged_shared_source": n_src, "arms": {}}
    preds, ks = {}, {}
    k_u = untrained()
    for arm in ARMS:
        k, names, n_fit = fit(train, arm)
        p = [predict_row(x, k, arm) for x in test]
        preds[arm], ks[arm] = p, k
        keep, gates = learn_gates(train, k, arm)
        gp = [predict_gated(x, k, arm, keep) for x in test]
        pg = [g for g, _ in gp]
        preds[f"gated_{arm}"] = pg
        preds[f"gatedactive_{arm}"] = [act for _, act in gp]
        out["arms"][arm] = {"n_fit": n_fit, "fitted": names,
                            "constants": {n: k[n] for n in names},
                            "band_pp": band_pp(train, k, arm),
                            "model": metrics(test, p),
                            "gated": metrics(test, pg), "gates": gates,
                            "untrained": metrics(test, [predict_row(x, k_u, arm)
                                                        for x in test])}
    out["zero"] = metrics(test, [0.0] * len(test))
    out["legacy"] = metrics(test, [x.legacy for x in test])
    return out, preds, ks, set(train_idx)


# ---------------------------------------------------------------------------
# Success: closed menus measured in one run, plus the open-menu pattern proposal
# ---------------------------------------------------------------------------
def _file(src):
    m = SPAN_RE.search(src or "")
    return m.group(1) if m else src


MENU_SPEC = [  # (family, requirement, trigger edit_id, candidate edit_ids, label)
    ("layout_remap", "both", "remap_strip_off", ("remap_strip_panel", "remap_strip_strip"),
     "remap strip round"),
    ("layout_remap", "both", "remap_r2_off", ("remap_r2_panel", "remap_r2_pitch"),
     "remap r2 round"),
    ("layout_remap", "both", "remap_r1_off", ("remap_r1_panel",), "remap r1 primary sample"),
    ("column_mode", "col", "uso_col_uso1", ("uso_col_col", "uso_col_map0"),
     "uso-column-mode run"),
    ("column_mode", "col", "uso1", ("uso2_col",), "uso-fp8-r2 column-mode run"),
    ("col_stagger_cap", "col", "ucp_ON", ("ucp_COL", "ucp_E1"), "uso-col-parity run"),
    ("option_b", "both", "optb_run_uso1", ("optb_b4", "optb_b8", "optb_b16", "optb_b8rt",
                                            "optb_b4c"), "option-B run"),
    ("streamk+ws", "none", None, ("ws_QA", "ws_SA"), "codex-ws triad (A, Q, S)"),
]
MATCHING = {"layout_remap": {"graph-core-uso1-panelpitch", "graph-core-uso1-strip"},
            "column_mode": {"graph-core-uso1-col-rewire"},
            "col_stagger_cap": {"graph-core-col-band-cap", "graph-core-uso2-keep-start-count"},
            "option_b": {"graph-core-uso1-split"},
            "streamk+ws": {"graph-core-streamk-enable"},
            "ws": {"graph-core-streamk-ws"}}


def build_menus(rows):
    """Menus of candidates measured in the SAME run (same source file) on the same problem and
    pin; one Stream-K enable decision per P2 cell (keep = the incumbent at 0)."""
    by = collections.defaultdict(list)
    for x in rows:
        if x.ok:
            by[(x.r["edit_id"], x.prob, x.r["solution"], _file(x.r["source"]))].append(x)
    menus = []
    for fam, req, trig, cands, label in MENU_SPEC:
        keys = sorted({(p, s, f) for (e, p, s, f) in by if e in cands})
        for (p, s, f) in keys:
            t = by.get((trig, p, s, f), []) if trig else []
            cs = {e: by[(e, p, s, f)][0] for e in cands if by.get((e, p, s, f))}
            if trig and not t:
                continue
            if len(cs) + (1 if trig else 1) < 2:
                continue
            fam_m = fam
            if fam == "col_stagger_cap" and "ucp_E1" not in cs:
                fam_m = "column_mode"                   # E1 did not fire: COL vs ON only
            menus.append({"family": fam_m, "requirement": req, "label": label, "problem": p,
                          "solution": s, "file": f, "trigger": t[0] if t else None,
                          "cands": cs})
    for x in rows:
        if x.ok and x.r["edit_id"] == "sk_sk3":
            menus.append({"family": "streamk+ws", "requirement": "none",
                          "label": "Stream-K enable (P2, host grid)", "problem": x.prob,
                          "solution": x.r["solution"], "file": _file(x.r["source"]),
                          "trigger": None, "cands": {"sk_sk3": x}})
    return menus


INCREMENT_BASE = {"col_stagger_cap": "ucp_COL"}   # the open-menu trigger inside a closed menu


def _decide(opts, band):
    """Graph pick vs measured best over opts = [(id, row, pred %, meas %, floor %)], opts[0] the
    keep.  The rank gap (pred(measured best) - pred(graph top)) is a RANKING statistic; the
    price error |pred - meas| of the measured-best and picked options is reported separately
    (Codex 08:59: a small gap with a large price error is a lucky order, not a forecast)."""
    keep = opts[0]
    order = sorted(opts, key=lambda o: o[2])
    best_other = min(opts[1:], key=lambda o: o[2])
    pick = best_other if best_other[2] < keep[2] - DECIDE_PP else keep
    tie = [o[0] for o in opts if abs(o[2] - pick[2]) < 0.05 and o[0] != pick[0]]
    mb = min(opts, key=lambda o: o[3])
    floor = lambda a, b: max(a[4], b[4], 1e-9)
    near = abs(pick[3] - mb[3]) <= floor(pick, mb)
    strict = pick[0] == mb[0] and not tie and \
        all(o[3] - mb[3] > floor(o, mb) for o in opts if o[0] != mb[0])
    gap = mb[2] - order[0][2]
    spread = order[-1][2] - order[0][2]

    def price(o):
        err = abs(o[2] - o[3])
        return (round(err, 3), None if band is None else bool(err <= band),
                bool(err <= max(o[4], 1e-9)))
    be, bb, bf = price(mb)
    pe, pb, pf = price(pick)
    inc = None
    if pick[0] != keep[0] and keep[1] is not None:
        ip, im = gc.ratio_pct(pick[2], keep[2]), gc.ratio_pct(pick[3], keep[3])
        inc = {"pred_pct": round(ip, 3), "meas_pct": round(im, 3),
               "err_pp": round(abs(ip - im), 3),
               "within_floor": bool(abs(ip - im) <= floor(pick, keep))}
    return {"graph_pick": pick[0], "graph_ties_with_pick": tie, "measured_best": mb[0],
            "outcome": "strict" if strict else ("near" if near else "miss"),
            "measured_best_rank_in_graph_order": [o[0] for o in order].index(mb[0]) + 1,
            "measured_best_rank_gap_pp": round(gap, 3),
            "band_pp": None if band is None else round(band, 3),
            "measured_best_rank_gap_within_band": bool(band is not None and gap <= band),
            "all_options_within_band_of_top": bool(band is not None and spread <= band),
            "top_tied_within_0p05": sum(1 for o in opts if o[2] - order[0][2] < 0.05) > 1,
            "best_price_err_pp": be, "best_price_within_band": bb, "best_price_within_floor": bf,
            "pick_price_err_pp": pe, "pick_price_within_band": pb, "pick_price_within_floor": pf,
            "pick_increment_vs_keep": inc,
            "pick_measured_recovery_vs_keep_pct": round(gc.ratio_pct(pick[3], keep[3]), 3)}


CONTROL_CLASSES = ("identity", "safe_flip")     # column controls, not shipped live-axis repairs


def _col_class(x):
    """The row's column class (axis_repair, identity, safe_flip) or None (Codex 09:50)."""
    if x is None:
        return None
    for t in str(x.r.get("tags", "")).split(";"):
        if t.startswith("col_class="):
            return t.split("=", 1)[1]
    return None


def score_menu(menu, k, arm, band):
    """The graph's pick among the admissible measured candidates (keep included).  A menu whose
    rows carry a null_failed tag (the run's null arm failed parity) is scored but marked, and
    summarize_success gives it no credit (Codex 08:59).  Where the open-menu trigger is itself
    a menu option (the cap run: keep = ON, trigger = COL), the decision is ALSO scored relative
    to that trigger, so the arm price and the incremental recovery stay separate (Codex 08:59,
    codex-review-2 09:10)."""
    t = menu["trigger"]
    opts = []
    if t is not None:
        opts.append(("keep", t, 100 * math.expm1(predict_row(t, k, arm)),
                     100 * math.expm1(t.y), 100 * t.noise))
    else:
        opts.append(("keep", None, 0.0, 0.0, 0.0))       # the incumbent itself
    inadmissible = []
    for e, x in menu["cands"].items():
        if x.kind == "kring" or (menu["requirement"] != "none" and
                                 not gc.requirement_ok(x.ce, menu["requirement"])):
            inadmissible.append(e)
            continue
        opts.append((e, x, 100 * math.expm1(predict_row(x, k, arm)), 100 * math.expm1(x.y),
                     100 * x.noise))
    if len(opts) < 2:
        return None
    rows_m = [o[1] for o in opts if o[1] is not None]
    out = {"label": menu["label"], "family": menu["family"], "problem": menu["problem"],
           "solution": menu["solution"], "file": menu["file"],
           "requirement": menu["requirement"], "inadmissible": inadmissible,
           "keep_edit_id": t.r["edit_id"] if t is not None else "incumbent",
           "null_failed": any("null_failed" in str(x.r.get("tags", "")) for x in rows_m),
           "options": [{"id": o[0], "mid": o[1].r["mid"] if o[1] else None,
                        "pred_pct": round(o[2], 3), "meas_pct": round(o[3], 3),
                        "floor_pct": round(o[4], 3)} for o in opts]}
    out.update(_decide(opts, band))
    cls = {o[0]: _col_class(o[1]) for o in opts}
    out["pick_col_class"], out["best_col_class"] = cls[out["graph_pick"]], cls[out["measured_best"]]
    base_id = INCREMENT_BASE.get(menu["family"])
    base = next((o for o in opts if o[0] == base_id), None)
    if base is not None and len(opts) > 2:
        sub = [("keep", base[1], 0.0, 0.0, base[4])] + \
            [(o[0], o[1], gc.ratio_pct(o[2], base[2]), gc.ratio_pct(o[3], base[3]),
              max(o[4], base[4])) for o in opts[1:] if o[0] != base_id]
        d = _decide(sub, band)
        d["trigger"] = base_id
        d["options"] = [{"id": o[0] if o[0] != "keep" else base_id, "pred_pct": round(o[2], 3),
                         "meas_pct": round(o[3], 3), "floor_pct": round(o[4], 3)}
                        for o in sub]
        out["vs_trigger"] = d
    return out


NO_PREPACK = ("WORKSPACE",)            # the contracts offered when weights are not prepacked


def propose(menu, k, arm, available=("PREPACKED_WEIGHTS", "WORKSPACE")):
    """Open menu: what the graph proposes on its own for this problem (pattern_lookup with the
    fold's constants; measured recoveries stored in the patterns are never read).  A proposal
    that matches the family's patterns is a FAMILY TAG, not evidence that the measured best
    action was proposed (Codex 08:59): the exact compensation and its price are reported."""
    fam = menu["family"]
    x = menu["trigger"] or next(iter(menu["cands"].values()))
    base = dict(gi.row_cell(x.r))
    base.pop("base_us", None)
    bu = x.base_us if arm == "anchored" else None
    if fam in ("layout_remap", "option_b"):
        trig, req, key = "add_node(USO,mode=1)", "both", fam
    elif fam == "column_mode":
        trig, req, key = "add_node(USO,mode=1)", "col", fam
    elif fam == "col_stagger_cap":
        trig, req, key = "add_node(USO,mode=2)", "col", fam
    elif "ws_QA" in menu["cands"]:
        trig, req, key = menu["cands"]["ws_QA"].r["edit"], "none", "ws"
    else:
        trig, req, key = "", "none", "streamk+ws"
    try:
        pats = gc.pattern_lookup(base, trig, req, k, base_us=bu, threshold_pp=DECIDE_PP,
                                 available=available)
    except Exception as ex:
        return {"trigger": trig, "error": f"{type(ex).__name__}: {ex}"}
    prop = [p for p in pats if p["proposable"]]
    match = MATCHING.get(key, set())
    return {"trigger": trig, "requirement": req, "available": list(available),
            "proposed": prop[0]["pattern"] if prop else None,
            "proposed_compensation": prop[0]["compensation"] if prop else None,
            "pred_recovery_pp": (round(prop[0]["pred_recovery_pp"], 3) if prop else None),
            "matching_patterns": sorted(match),
            "matching_proposed": bool(prop and prop[0]["pattern"] in match),
            "matching_proposable": any(p["proposable"] for p in pats if p["pattern"] in match),
            "considered": [{"pattern": p["pattern"], "compensation": p["compensation"],
                            "proposable": p["proposable"],
                            "not_applicable": p.get("not_applicable"),
                            "handoff_guard_shape_match": p.get("handoff_guard_shape_match"),
                            "same_final_action_as": p.get("same_final_action_as"),
                            "pred_recovery_pp": (None if p["pred_recovery_pp"] is None
                                                 else round(p["pred_recovery_pp"], 3))}
                           for p in pats]}


def summarize_success(scored):
    """Counts per family.  Menus tagged null_failed are counted but get NO credit: their
    outcomes are reported under null_failed_* (Codex 08:59).  Ranking (rank gap within band)
    and pricing (price error within band / floor) are separate counters."""
    out = collections.defaultdict(collections.Counter)
    for s in scored:
        c = out[s["family"]]
        c["menus"] += 1
        if s.get("null_failed"):
            c["null_failed_menus"] += 1
            c[f"null_failed_{s['outcome']}"] += 1
            continue
        c["credited_menus"] += 1
        c[s["outcome"]] += 1
        c["graph_tie_at_pick"] += int(bool(s["graph_ties_with_pick"]))
        c["best_ranked_first"] += int(s["measured_best_rank_in_graph_order"] == 1)
        c["best_rank_gap_within_band"] += int(s["measured_best_rank_gap_within_band"])
        c["all_options_within_band_of_top"] += int(s["all_options_within_band_of_top"])
        c["best_ranked_first_but_top_tied"] += int(
            s["measured_best_rank_in_graph_order"] == 1 and s["top_tied_within_0p05"])
        c["best_price_within_band"] += int(bool(s["best_price_within_band"]))
        c["best_price_within_floor"] += int(bool(s["best_price_within_floor"]))
        c["pick_price_within_band"] += int(bool(s["pick_price_within_band"]))
        c["pick_price_within_floor"] += int(bool(s["pick_price_within_floor"]))
        c["pick_is_keep"] += int(s["graph_pick"] == "keep")
        c["measured_best_is_keep"] += int(s["measured_best"] == "keep")
        if s["outcome"] == "strict":
            c["strict_keep"] += int(s["graph_pick"] == "keep")
            c["strict_action"] += int(s["graph_pick"] != "keep")
        action = s["graph_pick"] != "keep"
        control = s.get("pick_col_class") in CONTROL_CLASSES
        c["pick_action_price_within_floor"] += int(action and bool(s["pick_price_within_floor"]))
        c["strict_action_control"] += int(s["outcome"] == "strict" and action and control)
        inc = s.get("pick_increment_vs_keep")
        if inc:
            both = inc["within_floor"] and bool(s["pick_price_within_floor"])
            c["pick_action_measured"] += 1
            c["pick_increment_within_floor"] += int(inc["within_floor"])
            c["pick_arm_and_increment_within_floor"] += int(both)
            c["pick_arm_and_increment_within_floor_active"] += int(both and not control)
        vt = s.get("vs_trigger")
        if vt:
            c["vs_trigger_menus"] += 1
            c[f"vs_trigger_{vt['outcome']}"] += 1
            c["vs_trigger_best_price_within_floor"] += int(bool(vt["best_price_within_floor"]))
            c["vs_trigger_best_price_within_band"] += int(bool(vt["best_price_within_band"]))
        for key in ("proposal", "proposal_no_prepack"):
            pr = s.get(key)
            if pr is None:
                continue
            tag = "open_menu" if key == "proposal" else "open_menu_no_prepack"
            c[f"{tag}_proposed_any"] += int(bool(pr.get("proposed")))
            c[f"{tag}_matching_proposed"] += int(bool(pr.get("matching_proposed")))
            c[f"{tag}_matching_proposable"] += int(bool(pr.get("matching_proposable")))
        c["contaminated"] += int(bool(s.get("contaminated")))
    return {f: dict(c) for f, c in out.items()}


# ---------------------------------------------------------------------------
def fmt(v, nd=3):
    if v is None or (isinstance(v, float) and math.isnan(v)):
        return ""
    return f"{v:.{nd}f}" if isinstance(v, float) else str(v)


def _clean(o):
    if isinstance(o, dict):
        return {str(k): _clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple, set)):
        return [_clean(v) for v in (sorted(o) if isinstance(o, set) else o)]
    if isinstance(o, np.floating):
        o = float(o)
    if isinstance(o, np.integer):
        return int(o)
    if isinstance(o, float) and (math.isnan(o) or math.isinf(o)):
        return None                                   # portable JSON: no NaN tokens
    return o


def _short(m):
    if not m or not m.get("n"):
        return "{}"
    return (f"rho_s={fmt(m.get('spearman'), 2)} |log|={fmt(m.get('med_abs_log'), 4)} "
            f"in1={fmt(m.get('within_one_floor'), 2)} sign={fmt(m.get('sign_acc'), 2)}"
            f"/{m.get('n_resolved')}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--meas", default=os.path.join(gc.GRAPH_DIR, "measurements.csv"))
    ap.add_argument("--out-dir", default=os.path.join(gc.GRAPH_DIR, "eval"))
    ap.add_argument("--constants-out", default=gc.CONSTANTS_PATH)
    ap.add_argument("--folds", default="all", choices=("all", "loco", "insample"))
    a = ap.parse_args()
    os.makedirs(a.out_dir, exist_ok=True)
    t0 = time.time()
    rows, ledger = prepare(a.meas)
    print(f"prepared {len(rows)} rows {dict(collections.Counter(x.kind for x in rows))}; "
          f"usable {sum(x.ok for x in rows)}; ledgered {len(ledger)} ({time.time() - t0:.0f}s)",
          flush=True)
    allidx = list(range(len(rows)))
    folds, pred_table = [], collections.defaultdict(dict)
    flag_table = collections.defaultdict(dict)       # 0/1 columns written as they are
    full, pf, _, _ = fold_eval(rows, allidx, allidx, "in-sample (all usable rows)",
                               do_purge=False)
    folds.append(full)
    for arm in ARMS:
        for i, p in zip(allidx, pf[arm]):
            pred_table[i][f"in_sample_{arm}"] = p
        for i, p, act in zip(allidx, pf[f"gated_{arm}"], pf[f"gatedactive_{arm}"]):
            pred_table[i][f"in_sample_gated_{arm}"] = p
            flag_table[i][f"in_sample_gated_{arm}_active"] = int(act)
        print(f"in-sample {arm}: n_fit={full['arms'][arm]['n_fit']} "
              f"{ {n: round(v, 4) for n, v in full['arms'][arm]['constants'].items()} } "
              f"{_short(full['arms'][arm]['model'])} ({time.time() - t0:.0f}s)", flush=True)
    success = {"decision_threshold_pp": DECIDE_PP, "menus": [], "by_family": {}}
    if a.folds != "insample":
        menus = build_menus(rows)
        fold_k = {}
        for fam in sorted({x.fam for x in rows}):
            tr = [i for i in allidx if rows[i].fam != fam]
            te = [i for i in allidx if rows[i].fam == fam]
            f, ps, ks, train_set = fold_eval(rows, tr, te, f"LOCO:{fam}")
            folds.append(f)
            fold_k[fam] = (ks, f, train_set)
            for arm in ARMS:
                for i, p in zip(te, ps[arm]):
                    pred_table[i][f"loco_{arm}"] = p
                for i, p, act in zip(te, ps[f"gated_{arm}"], ps[f"gatedactive_{arm}"]):
                    pred_table[i][f"loco_gated_{arm}"] = p
                    flag_table[i][f"loco_gated_{arm}_active"] = int(act)
            print(f"LOCO {fam:<20} test={f['n_test']} purged={f['purged_same_problem']}+"
                  f"{f['purged_shared_source']} anch={_short(f['arms']['anchored']['model'])} "
                  f"struct={_short(f['arms']['structure']['model'])} zero={_short(f['zero'])} "
                  f"gated anch={_short(f['arms']['anchored']['gated'])} "
                  f"struct={_short(f['arms']['structure']['gated'])} "
                  f"({time.time() - t0:.0f}s)", flush=True)
        for menu in menus:
            if menu["family"] not in fold_k:
                continue
            ks, f, train_set = fold_k[menu["family"]]
            mrows = [menu["trigger"]] + list(menu["cands"].values())
            leak = [x.r["mid"] for x in mrows if x is not None and x.i in train_set]
            for arm in ARMS:
                s = score_menu(menu, ks[arm], arm, f["arms"][arm]["band_pp"])
                if s is None:
                    continue
                s["arm"], s["fold"] = arm, f["fold"]
                s["contaminated"] = leak
                s["proposal"] = propose(menu, ks[arm], arm)
                if menu["family"] in ("column_mode", "option_b", "col_stagger_cap"):
                    s["proposal_no_prepack"] = propose(menu, ks[arm], arm, NO_PREPACK)
                success["menus"].append(s)
        for arm in ARMS:
            success["by_family"][arm] = summarize_success(
                [s for s in success["menus"] if s["arm"] == arm and not s["contaminated"]])
        if a.folds == "all":
            for key, fn in (("token_band", lambda x: x.r["token_band"]),
                            ("rho_band", lambda x: x.r["rho_band"]),
                            ("k_band", lambda x: x.r["k_band"]),
                            ("fill_band", lambda x: x.fill)):
                for v in sorted({fn(x) for x in rows if fn(x)}):
                    te = [i for i in allidx if fn(rows[i]) == v]
                    tr = [i for i in allidx if fn(rows[i]) != v]
                    if sum(rows[i].ok for i in te) < 3:
                        continue
                    f, ps, _, _ = fold_eval(rows, tr, te, f"LOSO:{key}={v}")
                    folds.append(f)
                    for arm in ARMS:
                        for i, p in zip(te, ps[arm]):
                            pred_table[i][f"loso_{key}_{arm}"] = p
                        for i, p, act in zip(te, ps[f"gated_{arm}"],
                                             ps[f"gatedactive_{arm}"]):
                            pred_table[i][f"loso_{key}_gated_{arm}"] = p
                            flag_table[i][f"loso_{key}_gated_{arm}_active"] = int(act)
                    print(f"LOSO {key}={v:<11} test={f['n_test']} purged="
                          f"{f['purged_same_problem']}+{f['purged_shared_source']} "
                          f"anch={_short(f['arms']['anchored']['model'])} "
                          f"zero={_short(f['zero'])} ({time.time() - t0:.0f}s)", flush=True)
    write_outputs(a, rows, ledger, folds, pred_table, success, full, flag_table)
    return 0


def identification(rows, k, arm):
    """Which training rows and problems expose each fitted constant (local sensitivity)."""
    tr = [x for x in rows if trainable(x)]
    base = [predict_row(x, k, arm) for x in tr]
    out = {}
    for n in sorted({c for c in CASE_CONSTANTS}):
        v = k[n]
        h = 1e-3 * abs(v) if abs(v) > 1e-6 else 1e-4
        kp = dict(k, **{n: v + h})
        hit = [x for x, b in zip(tr, base) if abs(predict_row(x, kp, arm) - b) > 1e-7]
        probs = {(x.r["arch"], x.r["M"], x.r["N"], x.r["K"], x.r["batch"]) for x in hit}
        out[n] = {"rows": len(hit), "problems": len(probs),
                  "sources": len({x.r["source"].split(":")[0] for x in hit}),
                  "families": sorted({x.fam for x in hit}),
                  "weakly_identified": len(probs) < 3 or
                  len({x.r["source"].split(":")[0] for x in hit}) < 2}
    return out


def write_outputs(a, rows, ledger, folds, pred_table, success, full, flag_table):
    with open(os.path.join(a.out_dir, "folds.csv"), "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["fold", "arm", "n_test", "n_fit", "purged_same_problem",
                    "purged_shared_source", "fitted", "spearman", "med_abs_log",
                    "within_one_floor", "n_floor", "within_lenient", "within_lenient_proxy",
                    "n_proxy", "sign_acc", "n_resolved", "untrained_spearman",
                    "untrained_med_abs_log", "untrained_within_one_floor", "zero_med_abs_log",
                    "zero_within_one_floor", "zero_within_lenient", "legacy_spearman",
                    "legacy_med_abs_log", "legacy_within_one_floor", "band_pp",
                    "gated_spearman", "gated_med_abs_log", "gated_within_one_floor",
                    "gated_priced_terms"])
        for f in folds:
            for arm in ARMS:
                m, u = f["arms"][arm]["model"], f["arms"][arm]["untrained"]
                z, lg = f["zero"], f["legacy"]
                w.writerow([f["fold"], arm, f["n_test"], f["arms"][arm]["n_fit"],
                            f["purged_same_problem"], f["purged_shared_source"],
                            " ".join(f["arms"][arm]["fitted"]), fmt(m.get("spearman")),
                            fmt(m.get("med_abs_log"), 4), fmt(m.get("within_one_floor")),
                            m.get("n_floor"), fmt(m.get("within_lenient")),
                            fmt(m.get("within_lenient_proxy")), m.get("n_proxy"),
                            fmt(m.get("sign_acc")), m.get("n_resolved"),
                            fmt(u.get("spearman")), fmt(u.get("med_abs_log"), 4),
                            fmt(u.get("within_one_floor")), fmt(z.get("med_abs_log"), 4),
                            fmt(z.get("within_one_floor")), fmt(z.get("within_lenient")),
                            fmt(lg.get("spearman")), fmt(lg.get("med_abs_log"), 4),
                            fmt(lg.get("within_one_floor")), fmt(f["arms"][arm]["band_pp"]),
                            fmt(f["arms"][arm]["gated"].get("spearman")),
                            fmt(f["arms"][arm]["gated"].get("med_abs_log"), 4),
                            fmt(f["arms"][arm]["gated"].get("within_one_floor")),
                            " ".join(sorted(g for g, v in f["arms"][arm]["gates"].items()
                                            if v["priced"]))])
    cols = sorted({c for d in pred_table.values() for c in d})
    fcols = sorted({c for d in flag_table.values() for c in d})
    with open(os.path.join(a.out_dir, "predictions.csv"), "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["mid", "case", "family", "edit_id", "shape", "N", "dtype", "kind", "meas_pct",
                    "noise_pct", "noise_is_floor", "usable", "legacy_pct"] +
                   [c + "_pct" for c in cols] + fcols + ["source"])
        for i, x in enumerate(rows):
            w.writerow([x.r["mid"], x.case, x.fam, x.r["edit_id"], x.r["shape"], x.r["N"],
                        x.r["dtype"], x.kind, x.r["meas_pct"], x.r["noise_pct"], int(x.floor),
                        int(x.ok), f"{100 * math.expm1(x.legacy):.3f}"] +
                       [f"{100 * math.expm1(pred_table[i][c]):.6f}" if c in pred_table[i]
                        else "" for c in cols] +
                       [flag_table[i].get(c, "") for c in fcols] + [x.r["source"]])
    # bind the generated artifact (codex-review-2 10:49): the activity flags cannot be
    # recomputed from the stored prices, so the scoreboard trusts only this exact file
    with open(os.path.join(a.out_dir, "predictions.csv"), "rb") as fh:
        digest = hashlib.sha256(fh.read()).hexdigest()
    with open(os.path.join(a.out_dir, "predictions.csv.sha256"), "w") as fh:
        fh.write(f"{digest}  predictions.csv\n")
    with open(os.path.join(a.out_dir, "ledger.csv"), "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["mid", "case", "edit_id", "reason", "source"])
        for r, why in ledger:
            w.writerow([r["mid"], r["case"], r["edit_id"], why, r["source"]])
    arm = "anchored"
    kf = full["arms"][arm]["constants"]
    ident = identification(rows, dict(untrained(), **kf), arm)
    cal = {"schema": "polymorphic-tensile/graph-v2-constants/2",
           "generated_by": "tools/graph_core_eval.py (in-sample fit on every usable row, "
                           "anchored arm; held-out folds refit without their test rows)",
           "tau": TAU, "loss": "soft_l1 on (pred-meas)/sqrt(noise^2+tau^2), log time ratio",
           "n_fit": full["arms"][arm]["n_fit"],
           "structure_only_constants": full["arms"]["structure"]["constants"],
           "constants": {n: {"value": kf.get(n, v["value"]), "fitted": n in kf,
                             "informed_by_families": sorted(CASE_CONSTANTS.get(n, [])),
                             "bounds": BOUNDS.get(n),
                             "at_bound": (n in kf and BOUNDS.get(n) is not None and
                                          min(abs(kf[n] - b) for b in BOUNDS[n]) < 1e-3 *
                                          max(1.0, abs(kf[n]))),
                             "identification": ident.get(n),
                             **{kk: vv for kk, vv in v.items() if kk != "value"}}
                         for n, v in gc.PRIOR_CONSTANTS.items()},
           "identification_rule": "a constant is exposed on a training row when a relative "
                                  "step of 1e-3 (absolute 1e-4 at 0) changes that row's "
                                  "prediction by > 1e-7 in log time; weakly identified: "
                                  "exposed on fewer than 3 distinct problems or by a single "
                                  "source experiment (Codex 08:14: ws_probe_us)"}
    with open(a.constants_out, "w") as fh:
        json.dump(_clean(cal), fh, indent=1)
        fh.write("\n")
    for name, obj in (("success.json", success), ("folds.json", folds)):
        with open(os.path.join(a.out_dir, name), "w") as fh:
            json.dump(_clean(obj), fh, indent=1, default=str)
            fh.write("\n")
    for arm, byf in success.get("by_family", {}).items():
        for fam, c in sorted(byf.items()):
            print(f"success {arm:<9} {fam:<16} {c}")
    print(f"wrote {os.path.relpath(a.constants_out, gc.PT)} and "
          f"{os.path.relpath(a.out_dir, gc.PT)}/")


if __name__ == "__main__":
    sys.exit(main())
