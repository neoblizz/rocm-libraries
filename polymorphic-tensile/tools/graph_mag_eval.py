#!/usr/bin/env python3
# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT
"""Usage: graph_mag_eval.py run   [--consts graph/graph-mag-constants.json] [--window primary]
                                [--out graph/eval/graph-mag-predictions.csv]
       graph_mag_eval.py score [--pred graph/eval/graph-mag-predictions.csv]
                                [--json graph/eval/graph-mag-scoreboard.json]

Session graph-mag, deliverable 2 (protocol: notes/graph-mag.md section 1.7, fixed before any
measurement).  Held-out pricing of the existing evaluation (the 893 usable rows of
graph/measurements.csv) with the camping constants identified on the DISJOINT set only.

run    Phase 1's LOCO over case families with its purge (graph_core_eval.prepare, purge,
       predict_row), two arms (anchored, structure).  In every fold kappa_camp, rho0 and I0 are
       PINNED to the identification fit and removed from the fitted list; every other constant
       is refit on the fold's purged training rows exactly as graph_core_eval.fit does (arm
       `id`).  Arm `id_gated`: in a rho band the identification set did not identify
       (graph-mag-constants.json windows.<w>.gate), the CHANNEL_CAMPING term is cut, and a row
       whose remaining |dlog| <= 1e-6 is ABSTAINED (no price).  Writes the predictions with
       their sha256 sidecar; they are committed before `score` is run.
score  Validates the predictions file (sha256 sidecar; unique MIDs equal to the usable MIDs of
       measurements.csv; meas/noise/family joined per MID; finite prices) and prints, per family
       and pooled over rows and over problems: rho of `id`, median |log((100+p)/(100+m))| of
       `id`, of `id_gated` (abstained rows scored as 0) and of `id_gated` on its priced subset
       against zero on the same rows, of zero, and phase 1's LOCO arms (graph/eval/
       predictions.csv, sha256-bound) for reference; and (1.10, declared before timing was
       parsed) the same on the rows that run NO incumbent of a retained ID cell (kernel-disjoint)
       and on the overlapping rows.  No fitting; fails closed (exit 1).
"""
import argparse
import collections
import csv
import hashlib
import json
import math
import os
import statistics as st
import sys
import time

import numpy as np
from scipy.optimize import least_squares
from scipy.stats import spearmanr

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import graph_core as gc  # noqa: E402
import graph_core_eval as ge  # noqa: E402

PT = gc.PT
MEAS = os.path.join(gc.GRAPH_DIR, "measurements.csv")
CONSTS = os.path.join(gc.GRAPH_DIR, "graph-mag-constants.json")
PRED = os.path.join(gc.GRAPH_DIR, "eval", "graph-mag-predictions.csv")
P1 = os.path.join(gc.GRAPH_DIR, "eval", "predictions.csv")
SCORE_JSON = os.path.join(gc.GRAPH_DIR, "eval", "graph-mag-scoreboard.json")
IDSET = os.path.join(PT, "data", "graph_mag_idset_gfx1201.csv")
PROBE = os.path.join(PT, "data", "graph_mag_probe_gfx1201.csv")
CELLS = os.path.join(PT, "data", "graph_mag_id_cells_gfx1201.csv")
CAMP3 = ("kappa_camp", "rho0", "I0")
ACTIVE = 1e-6
ARMS = ("anchored", "structure")
COLS = (["mid", "case", "family", "kind", "problem", "rho_band", "token_band", "meas_pct",
         "noise_pct", "noise_is_floor"] +
        [f"id_{a}_pct" for a in ARMS] + [f"id_gated_{a}_pct" for a in ARMS] +
        [f"id_gated_{a}_abstain" for a in ARMS])


class Invalid(Exception):
    pass


def sha256(path):
    with open(path, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()


def fit_pinned(train, arm, triple):
    """graph_core_eval.fit with kappa_camp, rho0 and I0 pinned and never fitted."""
    k = ge.untrained()
    k.update(triple)
    tr = [x for x in train if ge.trainable(x)]
    fams = {x.fam for x in tr}
    names = [c for c, cs in ge.CASE_CONSTANTS.items() if fams & cs and c not in CAMP3]
    if not names or not tr:
        return k, [], len(tr)
    s = np.array([math.sqrt(x.noise ** 2 + ge.TAU ** 2) for x in tr])
    y = np.array([x.y for x in tr])

    def unpack(v):
        kk = dict(k)
        for n, val in zip(names, v):
            kk[n] = math.exp(val) if n in ge.LOG_PARAMS else float(val)
        return kk

    def resid(v):
        kk = unpack(v)
        return (np.array([ge.predict_row(x, kk, arm) for x in tr]) - y) / s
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
    alt = [ge.ALT_START.get(n, v) for n, v in zip(names, x0)]
    best = None
    for start in (x0, alt):
        res = least_squares(resid, start, bounds=(lo, hi), loss="soft_l1", f_scale=1.0,
                            max_nfev=200)
        if best is None or res.cost < best.cost:
            best = res
    return unpack(best.x), names, len(tr)


def gated(x, k, arm, identified):
    """(price, abstained): CHANNEL_CAMPING cut outside identified rho bands (section 1.7)."""
    td = ge.term_deltas(x, k, arm)
    if x.r["rho_band"] in identified or "CHANNEL_CAMPING" not in td:
        return sum(td.values()), False
    rest = sum(d for m, d in td.items() if m != "CHANNEL_CAMPING")
    return rest, abs(rest) <= ACTIVE


def cmd_run(a):
    c = json.load(open(a.consts))
    w = c["windows"][a.window]
    triple = {n: float(w["constants"][n]) for n in CAMP3}
    identified = {b for b, g in w["gate"].items() if g["identified"]}
    t0 = time.time()
    rows, _ = ge.prepare(MEAS)
    allidx = list(range(len(rows)))
    out = {}
    folds = []
    for fam in sorted({x.fam for x in rows}):
        tr = [i for i in allidx if rows[i].fam != fam]
        te = [i for i in allidx if rows[i].fam == fam]
        tr, n_prob, n_src = ge.purge(rows, tr, te)
        train = [rows[i] for i in tr]
        info = {"fold": f"LOCO:{fam}", "purged_same_problem": n_prob,
                "purged_shared_source": n_src, "arms": {}}
        for arm in ARMS:
            k, names, n_fit = fit_pinned(train, arm, triple)
            info["arms"][arm] = {"n_fit": n_fit, "fitted": names,
                                 "constants": {n: k[n] for n in names + list(CAMP3)}}
            for i in te:
                x = rows[i]
                p = ge.predict_row(x, k, arm)
                g, ab = gated(x, k, arm, identified)
                d = out.setdefault(i, {})
                d[f"id_{arm}_pct"] = 100 * math.expm1(p)
                d[f"id_gated_{arm}_pct"] = 100 * math.expm1(g)
                d[f"id_gated_{arm}_abstain"] = int(ab)
        folds.append(info)
        print(f"LOCO {fam:<20} test={len(te)} fitted(anch)={info['arms']['anchored']['fitted']} "
              f"({time.time() - t0:.0f}s)", flush=True)
    with open(a.out, "w", newline="") as fh:
        wr = csv.DictWriter(fh, fieldnames=COLS, lineterminator="\n")
        wr.writeheader()
        for i, x in enumerate(rows):
            if not x.ok:
                continue
            r = x.r
            row = {"mid": r["mid"], "case": r["case"], "family": x.fam, "kind": x.kind,
                   "problem": x.prob, "rho_band": r["rho_band"], "token_band": r["token_band"],
                   "meas_pct": r["meas_pct"], "noise_pct": r["noise_pct"],
                   "noise_is_floor": int(x.floor)}
            for col in COLS[10:]:
                v = out[i][col]
                row[col] = v if col.endswith("abstain") else f"{v:.6f}"
            wr.writerow(row)
    with open(a.out + ".sha256", "w") as fh:
        fh.write(f"{sha256(a.out)}  {os.path.basename(a.out)}\n")
    meta = {"consts": {"path": os.path.relpath(a.consts, PT), "sha256": sha256(a.consts)},
            "window": a.window, "triple": triple, "identified_rho_bands": sorted(identified),
            "measurements": {"path": os.path.relpath(MEAS, PT), "sha256": sha256(MEAS)},
            "predictions": {"path": os.path.relpath(a.out, PT), "sha256": sha256(a.out)},
            "folds": folds}
    with open(a.out.replace(".csv", ".json"), "w") as fh:
        json.dump(meta, fh, indent=1)
        fh.write("\n")
    print(f"wrote {a.out} (+ .sha256, .json) sha256 {sha256(a.out)}")
    return 0


# ---------------------------------------------------------------------------
# score
# ---------------------------------------------------------------------------
def mlog(p, m):
    return abs(math.log((100.0 + p) / (100.0 + m)))


def rho(ps, ms):
    if len(ps) < 3 or len(set(ps)) < 2 or len(set(ms)) < 2:
        return None
    return float(spearmanr(ps, ms).correlation)


def digest_ok(path):
    side = path + ".sha256"
    if not os.path.exists(side):
        raise Invalid(f"{side} is absent")
    want = open(side).read().split()[0]
    got = sha256(path)
    if got != want:
        raise Invalid(f"{path} does not match its recorded sha256")


def load(pred):
    digest_ok(pred)
    digest_ok(P1)
    meas = {r["mid"]: r for r in csv.DictReader(open(MEAS))}
    usable = {m for m, r in meas.items() if r["valid"] == "yes" and not r["exclude"]
              and r["meas_pct"] not in ("", None)}
    with open(pred) as fh:
        rd = csv.DictReader(fh)
        if rd.fieldnames != COLS:
            raise Invalid(f"schema {rd.fieldnames} != {COLS}")
        rows = list(rd)
    mids = [r["mid"] for r in rows]
    if len(set(mids)) != len(mids):
        raise Invalid("duplicate MID")
    if set(mids) != usable:
        raise Invalid(f"MID set differs from the usable measurements "
                      f"({len(set(mids) - usable)} extra, {len(usable - set(mids))} missing)")
    p1 = {r["mid"]: r for r in csv.DictReader(open(P1))}
    for r in rows:
        m = meas[r["mid"]]
        for f in ("case", "meas_pct", "noise_pct", "rho_band", "token_band"):
            if r[f] != m[f]:
                raise Invalid(f"{r['mid']}: {f} {r[f]!r} != measurements {m[f]!r}")
        for col in COLS[10:14]:
            v = float(r[col])
            if not math.isfinite(v) or v <= -100:
                raise Invalid(f"{r['mid']}: {col} not a finite price")
        for col in COLS[14:]:
            if r[col] not in ("0", "1"):
                raise Invalid(f"{r['mid']}: {col} not 0/1")
        if r["mid"] not in p1 or p1[r["mid"]]["usable"] != "1":
            raise Invalid(f"{r['mid']}: absent from phase 1 predictions")
        r["p1_loco_structure_pct"] = p1[r["mid"]]["loco_structure_pct"]
        r["p1_loco_anchored_pct"] = p1[r["mid"]]["loco_anchored_pct"]
        r["p1_in_sample_anchored_pct"] = p1[r["mid"]]["in_sample_anchored_pct"]
    return rows


def summary(rs):
    if not rs:
        return {"n": 0}
    m = [float(r["meas_pct"]) for r in rs]
    out = {"n": len(rs), "problems": len({r["problem"] for r in rs}),
           "zero": st.median(mlog(0.0, y) for y in m)}
    for arm in ARMS:
        p = [float(r[f"id_{arm}_pct"]) for r in rs]
        g = [float(r[f"id_gated_{arm}_pct"]) for r in rs]
        ab = [r[f"id_gated_{arm}_abstain"] == "1" for r in rs]
        pr = [(pp, y) for pp, y, a_ in zip(g, m, ab) if not a_]
        out[f"rho_id_{arm}"] = rho(p, m)
        out[f"id_{arm}"] = st.median(mlog(pp, y) for pp, y in zip(p, m))
        out[f"id_gated_{arm}"] = st.median(mlog(0.0 if a_ else pp, y)
                                           for pp, y, a_ in zip(g, m, ab))
        out[f"id_gated_{arm}_priced_n"] = len(pr)
        out[f"id_gated_{arm}_priced"] = st.median(mlog(pp, y) for pp, y in pr) if pr else None
        out[f"id_gated_{arm}_priced_zero"] = (st.median(mlog(0.0, y) for _, y in pr) if pr
                                              else None)
        p1 = [float(r[f"p1_loco_{arm}_pct"]) for r in rs]
        out[f"p1_loco_{arm}"] = st.median(mlog(pp, y) for pp, y in zip(p1, m))
        out[f"rho_p1_loco_{arm}"] = rho(p1, m)
    pi = [float(r["p1_in_sample_anchored_pct"]) for r in rs]
    out["p1_in_sample_anchored"] = st.median(mlog(pp, y) for pp, y in zip(pi, m))
    return out


def problem_weighted(rs):
    prob = collections.defaultdict(list)
    for r in rs:
        prob[r["problem"]].append(r)
    agg = {}
    for key in ["zero"] + [f"id_{a}" for a in ARMS] + [f"id_gated_{a}" for a in ARMS] + \
            [f"p1_loco_{a}" for a in ARMS]:
        per = []
        for v in prob.values():
            def price(r):
                if key == "zero":
                    return 0.0
                if key.startswith("id_gated_"):
                    arm = key[len("id_gated_"):]
                    return 0.0 if r[f"id_gated_{arm}_abstain"] == "1" else \
                        float(r[f"id_gated_{arm}_pct"])
                if key.startswith("p1_"):
                    return float(r[f"{key}_pct"])
                return float(r[f"{key}_pct"])
            per.append(st.median(mlog(price(r), float(r["meas_pct"])) for r in v))
        agg[key] = float(np.median(per))
    agg["problems"] = len(prob)
    return agg


def id_kernels():
    """Incumbent kernels of the RETAINED identification cells (notes/graph-mag.md 1.10): macro
    keys (dtype, MT0, MT1, DU) and (dtype, solution index)."""
    ids = {r["cell_id"]: r for r in csv.DictReader(open(IDSET))}
    pr = {r["cell_id"]: r for r in csv.DictReader(open(PROBE))}
    kept = [r["cell_id"] for r in csv.DictReader(open(CELLS)) if r["retained"] == "1"]
    if not kept:
        raise Invalid("no retained identification cells")
    macro = {(ids[c]["dtype"], pr[c]["MT0"], pr[c]["MT1"], pr[c]["DU"]) for c in kept}
    sols = {(ids[c]["dtype"], pr[c]["pin"]) for c in kept}
    return macro, sols, len(kept)


def kernel_split(rows):
    """(overlapping rows, kernel-disjoint rows): a row overlaps when it is a gfx1201 row whose
    incumbent macro key or (dtype, solution index) is one of a retained ID cell's."""
    macro, sols, n_kept = id_kernels()
    meas = {r["mid"]: r for r in csv.DictReader(open(MEAS))}
    ov, kd = [], []
    for r in rows:
        m = meas[r["mid"]]
        hit = m["arch"] == "gfx1201" and (
            (m["dtype"], m["MT0"], m["MT1"], m["DU"]) in macro or
            (m["solution"] != "" and (m["dtype"], m["solution"]) in sols))
        (ov if hit else kd).append(r)
    info = {"id_cells": n_kept, "id_macro_keys": sorted("|".join(k) for k in macro),
            "id_solutions": sorted("|".join(k) for k in sols), "overlap_rows": len(ov),
            "overlap_by_family": dict(sorted(collections.Counter(r["family"] for r in ov)
                                             .items()))}
    return ov, kd, info


def f4(v):
    return "—" if v is None else f"{v:.4f}"


def f3(v):
    return "—" if v is None else f"{v:.3f}"


def cmd_score(a):
    try:
        rows = load(a.pred)
    except Invalid as ex:
        print(f"ERROR: {ex}; refusing to score", file=sys.stderr)
        return 1
    fams = collections.defaultdict(list)
    for r in rows:
        fams[r["family"]].append(r)
    res = {"pred": {"path": os.path.relpath(a.pred, PT), "sha256": sha256(a.pred)},
           "families": {f: summary(v) for f, v in sorted(fams.items())},
           "pooled_rows": summary(rows), "pooled_problems": problem_weighted(rows)}
    ov, kd, kinfo = kernel_split(rows)
    res["kernel_overlap"] = kinfo
    res["kernel_disjoint"] = {"pooled_rows": summary(kd), "pooled_problems": problem_weighted(kd),
                              "su_removal": summary([r for r in kd
                                                     if r["family"] == "su_removal"])}
    res["kernel_overlapping"] = {"pooled_rows": summary(ov),
                                 "su_removal": summary([r for r in ov
                                                        if r["family"] == "su_removal"])}
    su = [r for r in rows if r["family"] == "su_removal"]
    res["su_removal_rho_band"] = {b: summary([r for r in su if r["rho_band"] == b])
                                  for b in sorted({r["rho_band"] for r in su})}
    res["su_removal_token_band"] = {b: summary([r for r in su if r["token_band"] == b])
                                    for b in sorted({r["token_band"] for r in su})}
    with open(a.json, "w") as fh:
        json.dump(res, fh, indent=1)
        fh.write("\n")
    print("| family (LOCO) | n | rho id anch | rho id struct | rho p1 struct | |log| id anch | "
          "|log| id struct | |log| id_gated anch | gated priced n | gated priced | zero on priced "
          "| |log| p1 anch | |log| p1 struct | |log| zero |")
    print("|---|---:|" + "---:|" * 12)

    def line(name, s):
        return (f"| {name} | {s['n']} | {f3(s['rho_id_anchored'])} | {f3(s['rho_id_structure'])}"
                f" | {f3(s['rho_p1_loco_structure'])} | {f4(s['id_anchored'])} | "
                f"{f4(s['id_structure'])} | {f4(s['id_gated_anchored'])} | "
                f"{s['id_gated_anchored_priced_n']} | {f4(s['id_gated_anchored_priced'])} | "
                f"{f4(s['id_gated_anchored_priced_zero'])} | {f4(s['p1_loco_anchored'])} | "
                f"{f4(s['p1_loco_structure'])} | {f4(s['zero'])} |")
    for f, s in res["families"].items():
        print(line(f, s))
    print(line("**pooled (rows)**", res["pooled_rows"]))
    pw = res["pooled_problems"]
    print(f"| **pooled (problems, n={pw['problems']})** | {len(rows)} | | | | "
          f"{f4(pw['id_anchored'])} | {f4(pw['id_structure'])} | {f4(pw['id_gated_anchored'])}"
          f" | | | | {f4(pw['p1_loco_anchored'])} | {f4(pw['p1_loco_structure'])} | "
          f"{f4(pw['zero'])} |")
    print()
    print(f"kernel overlap (1.10): {kinfo['overlap_rows']} of {len(rows)} rows run an incumbent "
          f"of the {kinfo['id_cells']} retained ID cells; by family {kinfo['overlap_by_family']}")
    for name, part in (("kernel-disjoint", res["kernel_disjoint"]),
                       ("kernel-overlapping", res["kernel_overlapping"])):
        for sub, s_ in (("pooled", part["pooled_rows"]), ("su_removal", part["su_removal"])):
            if s_["n"]:
                print(f"  {name:<18} {sub:<10} n={s_['n']:4d} rho id anch "
                      f"{f3(s_['rho_id_anchored'])} |log| id anch {f4(s_['id_anchored'])} "
                      f"struct {f4(s_['id_structure'])} gated {f4(s_['id_gated_anchored'])} "
                      f"zero {f4(s_['zero'])} p1-loco anch {f4(s_['p1_loco_anchored'])}")
    print()
    print("su_removal by rho band / token band (id anchored vs zero; p1 LOCO anchored; "
          "p1 in-sample anchored):")
    for key in ("su_removal_rho_band", "su_removal_token_band"):
        for b, s in res[key].items():
            print(f"  {b:<11} n={s['n']:4d} id {f4(s['id_anchored'])} gated "
                  f"{f4(s['id_gated_anchored'])} (priced {s['id_gated_anchored_priced_n']}) "
                  f"zero {f4(s['zero'])} p1-loco {f4(s['p1_loco_anchored'])} p1-insample "
                  f"{f4(s['p1_in_sample_anchored'])}")
    print(f"wrote {a.json}")
    return 0


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("--consts", default=CONSTS)
    r.add_argument("--window", default="primary", choices=("primary", "probe"))
    r.add_argument("--out", default=PRED)
    s = sub.add_parser("score")
    s.add_argument("--pred", default=PRED)
    s.add_argument("--json", default=SCORE_JSON)
    a = ap.parse_args()
    return {"run": cmd_run, "score": cmd_score}[a.cmd](a)


if __name__ == "__main__":
    sys.exit(main())
