#!/usr/bin/env python3
# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT
"""Usage: graph_mag2_p3.py forms               p3's forms and constants from identification rows only
                                             -> graph/graph-mag2-p3-constants.json
       graph_mag2_p3.py freeze              p3 and p3_gated prices of every E row (no E outcome read)
                                             -> graph/eval/graph-mag2-p3-e-predictions.csv (+ .sha256)
       graph_mag2_p3.py score [--boot 2000] every arm on E: rows, problems, paired bootstrap against
                                             zero, Spearman, breakdowns and the predeclared
                                             sensitivities -> graph/eval/graph-mag2-e-score.json
       graph_mag2_p3.py selftest            fail-closed checks of the freeze reader on damaged copies

Session graph-mag-2, deliverable 3 (protocol: notes/graph-mag-2.md 1.3-1.5, amendments A1-A4).

forms   (A3) Camping candidates `flat` (kappa_camp, rho0, I0; mall_bw_ratio 1) and `tier` (+ the
        MALL_RESIDENCY multiplier), each fitted on every gfx1201 camping identification row
        (USO=1 clamp cost, all kernel-disjoint from E): the phase-2 ID cells, the phase-2 split
        set's uso1 cells, the M1 cells and the M2 uso1 cells. Leave-one-problem-out (LOPO) per
        candidate; p3 takes the lowest LOPO per-problem median |log|. Gate (1.4): a rho band is
        priced iff >= 6 ID problems lie in it and the chosen form's LOPO rows median |log| there
        is below zero's. GRID_FILL candidates nofill / fill_cu / fill_wgp on the split ID rows
        (phase-2 split and M2 cells, every arm) with the chosen camping constants, LOPO, same
        rule. Every other constant stays at its prior (graph_core.PRIOR_CONSTANTS).
freeze  Prices every E row through graph_core with those constants. measurements.csv is read
        from a copy whose meas_pct is overwritten with 0 for every row, so no E outcome can
        enter. Stream-K rows (streamk+ws) take the M3 primary E freeze (pass/pass,
        graph/eval/graph-mag2-sk-e-predictions-passpass.csv). p3_gated: camping-type terms
        (CHANNEL_CAMPING, WG_SPAN_PENALTY, SHARED_OPERAND_REUSE, PACKING_COST) are cut outside
        the priced rho bands and a row whose remaining |dlog| <= 1e-6 abstains; codegen_kring and
        kernel_substitution always abstain; Stream-K rows abstain where the M3 stratum gate
        abstains. Commit the output before `score`.
score   Fails closed unless the predictions file is the pinned freeze (FROZEN_P3_SHA). Arms:
        zero; p1_loco and p2_id / p2_id_gated (phase 1 and 2 frozen prices, pinned readers of
        graph_mag_eval); p2_sk on its own rows; p3 and p3_gated (anchored and structure).
"""
import argparse
import collections
import csv
import hashlib
import json
import math
import os
import shutil
import statistics as st
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np  # noqa: E402
from scipy.stats import spearmanr  # noqa: E402

import graph_core as gc  # noqa: E402
import graph_core_eval as ge  # noqa: E402
import graph_mag_eval as gev  # noqa: E402
import graph_mag_id as gm  # noqa: E402
import graph_mag_split as gs  # noqa: E402
import graph_mag2_fill as gf  # noqa: E402
import graph_mag2_id as gid  # noqa: E402
import graph_mag2_split as sp  # noqa: E402

PT = gc.PT
MEAS = os.path.join(gc.GRAPH_DIR, "measurements.csv")
CONSTS = os.path.join(gc.GRAPH_DIR, "graph-mag2-p3-constants.json")
OUT = os.path.join(gc.GRAPH_DIR, "eval", "graph-mag2-p3-e-predictions.csv")
SCORE = os.path.join(gc.GRAPH_DIR, "eval", "graph-mag2-e-score.json")
SK_FREEZE = os.path.join(gc.GRAPH_DIR, "eval", "graph-mag2-sk-e-predictions-passpass.csv")
SK_FREEZE_SHA = "157638f5ef3cca9dbad82fcff11484d6ac0910ce8e5e66f4b9c962df82f9544f"  # 048df86e664
P2_SK = os.path.join(gc.GRAPH_DIR, "eval", "graph-mag-sk-predictions.csv")
P2_SK_SHA = "afcad1f71a65b6fd055a8eaa8d8f4073d7f1e834b9944b4337a7cce0aa0d06d4"   # b7634a4361e
FROZEN_P3_SHA = "4b03aabe2031fd3f273be582fabb1714d6a22e44b9fe4c682e791d61177204a0"   # a freeze commit
ARMS = ("anchored", "structure")
CAMP_TERMS = ("CHANNEL_CAMPING", "WG_SPAN_PENALTY", "SHARED_OPERAND_REUSE", "PACKING_COST")
ALWAYS_ABSTAIN = ("codegen_kring", "kernel_substitution")
CAP_PROBLEMS = ("gfx1201|14336|512|4096|1", "gfx1201|8192|512|8192|1",
                "gfx1201|28672|512|8192|1")
K12_MACRO = "gfx942|fp8|16|64|16"
CUSTOM_PLACEHOLDER = {"10793"}     # R10: custom kernels with placeholder geometry
GATE_MIN_PROBLEMS = 6
ACTIVE = 1e-6
BOOT_SEED = 20261216
PRED_COLS = ["mid", "family", "kind", "arch", "problem", "rho_band", "token_band", "tier",
             "solution", "macro_key", "source"] + \
            [f"p3_{a}_pct" for a in ARMS] + [f"p3_gated_{a}_pct" for a in ARMS] + \
            ["p3_gated_abstain", "p3_gate_reason"]


class Refused(Exception):
    pass


def sha256(path):
    with open(path, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()


def mlog(p, m):
    return abs(math.log((100.0 + p) / (100.0 + m)))


# ---------------------------------------------------------------------------
# identification rows
# ---------------------------------------------------------------------------
class CampRow(gm.IdRow):
    __slots__ = ("src",)


def tagged(x, src):
    y = CampRow()
    for n in gm.IdRow.__slots__:
        setattr(y, n, getattr(x, n))
    y.src = src
    return y


def split_uso1_row(src, cid_, sr, pr, r):
    """A split-set uso1 cell (USO=1 vs base on the incumbent) as a camping ID row, primary
    window (no resident window, as the phase-2 ID rows and every E row)."""
    x = CampRow()
    x.cid, x.meas, x.src = cid_, float(r["delta_pct"]), src
    x.prob = (str(sr["M"]), str(sr["N"]), str(sr["K"]))
    x.y = math.log1p(x.meas / 100)
    x.noise = float(r["floor_pct"]) / 100
    if not (math.isfinite(x.y) and math.isfinite(x.noise) and x.noise >= 0):
        raise Refused(f"{cid_}: malformed delta or floor")
    x.floor, x.ok, x.dtype = True, True, "f16"
    shape = {"arch": "gfx1201", "dtype": "f16", "M": int(sr["M"]), "N": int(sr["N"]),
             "K": int(sr["K"]), "batch": 1, "bpe_d": 2}
    x.band = gc.rho_band(gc.regime(shape)["rho"])
    x.tband, x.kband = gc.token_band(int(sr["N"])), gc.k_band(int(sr["K"]))
    base, _, _ = gc.apply_edit(gs.graph_cell(sr, pr), [])
    x.base = base
    x.ed, _, _ = gc.apply_edit(base, gc.parse_edit(gs.EDITS["uso1"]))
    x.sb, x.se = gc.mechanism_state(x.base), gc.mechanism_state(x.ed)
    return x


def camp_rows():
    """Every gfx1201 camping identification row, through each set's own fail-closed reader.
    Order matters: the phase-2 split readers are used before graph_mag2_fill re-aims them."""
    out = []
    for x in gm.load_rows("primary"):
        out.append(tagged(x, "p2_id"))
    rows, opts = gs.load_cells(gs.CELLS_CSV, gs.RAW)
    if opts != gs.PRIMARY_OPTS:
        raise Refused("phase-2 split cells are not the primary panel")
    cells, probe = gs.set_rows(), gs.load_probe()
    for r in rows:
        if r["arm"] == "uso1" and r["retained"] == "1":
            out.append(split_uso1_row("p2_split", r["cell_id"], cells[r["cell_id"]],
                                      probe[r["cell_id"]], r))
    for x in gid.m1_rows():
        out.append(tagged(x, "m1"))
    m2, cells2, probe2 = gf.m2_cells()
    for r in m2:
        if r["arm"] == "uso1" and r["retained"] == "1":
            out.append(split_uso1_row("m2", r["cell_id"], cells2[r["cell_id"]],
                                      probe2[r["cell_id"]], r))
    seen = collections.Counter(x.cid for x in out)
    if any(v > 1 for v in seen.values()):
        raise Refused("an identification cell appears twice")
    return out


def split_rows(kcamp):
    """Every retained split ID row (phase-2 split set and M2, all arms), probe window."""
    rows = gf.phase2_split_rows()
    rows += gf.m2_split_rows()
    for x in rows:
        x["k_camp"] = kcamp
    return rows


# ---------------------------------------------------------------------------
# forms
# ---------------------------------------------------------------------------
def summarize(rows, preds):
    errs = [mlog(100 * math.expm1(p), x.meas) for x, p in zip(rows, preds)]
    zero = [mlog(0.0, x.meas) for x in rows]
    byp, byz = collections.defaultdict(list), collections.defaultdict(list)
    for x, e, z in zip(rows, errs, zero):
        byp[x.prob].append(e)
        byz[x.prob].append(z)
    return {"rows": len(rows), "problems": len(byp),
            "rows_med_abs_log": st.median(errs), "zero_rows_med_abs_log": st.median(zero),
            "problems_med_abs_log": st.median([st.median(v) for v in byp.values()]),
            "zero_problems_med_abs_log": st.median([st.median(v) for v in byz.values()]),
            "spearman": float(spearmanr([100 * math.expm1(p) for p in preds],
                                        [x.meas for x in rows]).correlation)}


FORMS = {"flat": lambda rows: gm.fit3(rows), "tier": lambda rows: gid.fit4(rows)}


def lopo_camp(rows, form):
    preds = {}
    for prob in sorted({x.prob for x in rows}):
        k, _, _ = FORMS[form]([x for x in rows if x.prob != prob])
        for x in rows:
            if x.prob == prob:
                preds[x.cid] = gm.pred(x, k)
    return [preds[x.cid] for x in rows]


def lopo_fill(rows, k0, names):
    errs = []
    for prob in sorted({x["prob"] for x in rows}):
        kf, _ = gf.fit([x for x in rows if x["prob"] != prob], k0, names)
        errs += [(x, gf.pred(x, kf)) for x in rows if x["prob"] == prob]
    return errs


def fill_summary(pairs):
    e = collections.defaultdict(list)
    z = collections.defaultdict(list)
    for x, p in pairs:
        e[x["prob"]].append(mlog(100 * math.expm1(p), x["meas"]))
        z[x["prob"]].append(mlog(0.0, x["meas"]))
    return {"rows": len(pairs), "problems": len(e),
            "rows_med_abs_log": st.median([v for vs in e.values() for v in vs]),
            "problems_med_abs_log": st.median([st.median(v) for v in e.values()]),
            "zero_problems_med_abs_log": st.median([st.median(v) for v in z.values()])}


def cmd_forms(a):
    rows = camp_rows()
    out = {"schema": "polymorphic-tensile/graph-mag2-p3-constants/1",
           "rule": "A3: lowest LOPO per-problem median |log| on identification rows only; gate "
                   "1.4: band priced iff >= 6 ID problems and LOPO rows median |log| < zero's",
           "id_rows": {s: sum(1 for x in rows if x.src == s) for s in
                       ("p2_id", "p2_split", "m1", "m2")},
           "id_problems": len({x.prob for x in rows}),
           "inputs": {"graph_core": sha256(os.path.join(HERE, "graph_core.py")),
                      "m1_freeze": gid.FROZEN_SHA, "m1_cells": gid.CELLS_SHA,
                      "m2_cells": gf.CELLS_SHA, "m2_manifest": gf.MANIFEST_SHA},
           "camping": {}, "fill": {}}
    for form in FORMS:
        k, cost, at = FORMS[form](rows)
        lp = lopo_camp(rows, form)
        ins = [gm.pred(x, k) for x in rows]
        bands = {}
        for b in sorted({x.band for x in rows}):
            sel = [i for i, x in enumerate(rows) if x.band == b]
            sub = summarize([rows[i] for i in sel], [lp[i] for i in sel])
            sub["priced"] = bool(sub["problems"] >= GATE_MIN_PROBLEMS and
                                 sub["rows_med_abs_log"] < sub["zero_rows_med_abs_log"])
            bands[b] = sub
        out["camping"][form] = {
            "constants": {n: k[n] for n in ("kappa_camp", "rho0", "I0", "mall_bw_ratio")},
            "at_bound": at, "cost": cost, "in_sample": summarize(rows, ins),
            "lopo": summarize(rows, lp), "lopo_by_rho_band": bands,
            "lopo_by_source": {s: summarize([x for x in rows if x.src == s],
                                            [p for x, p in zip(rows, lp) if x.src == s])
                               for s in ("p2_id", "p2_split", "m1", "m2")
                               if any(x.src == s for x in rows)}}
        v = out["camping"][form]
        print(f"camping {form:5s} {({n: round(c, 4) for n, c in v['constants'].items()})} "
              f"LOPO problems {v['lopo']['problems_med_abs_log']:.4f} rows "
              f"{v['lopo']['rows_med_abs_log']:.4f} rho {v['lopo']['spearman']:.3f} (zero "
              f"{v['lopo']['zero_problems_med_abs_log']:.4f}/{v['lopo']['zero_rows_med_abs_log']:.4f})"
              f" priced bands {[b for b, s in bands.items() if s['priced']]}")
    chosen = min(out["camping"], key=lambda f: (out["camping"][f]["lopo"]["problems_med_abs_log"],
                                                f))
    out["chosen_camping"] = chosen
    out["priced_rho_bands"] = sorted(b for b, s in out["camping"][chosen]["lopo_by_rho_band"].items()
                                     if s["priced"])
    kc = dict(ge.untrained(), **out["camping"][chosen]["constants"])
    srows = split_rows(kc)
    for arm, (names, wgp) in gf.ARMS.items():
        k0 = dict(kc, fill_bw_frac=0.0, fill_wgp=wgp)
        kf, cost = gf.fit(srows, k0, names)
        out["fill"][arm] = {"constants": dict({n: kf[n] for n in gf.FIT}, fill_wgp=wgp),
                            "cost": cost,
                            "in_sample": fill_summary([(x, gf.pred(x, kf)) for x in srows]),
                            "lopo": fill_summary(lopo_fill(srows, k0, names))}
        v = out["fill"][arm]
        print(f"fill {arm:8s} {({n: round(c, 4) for n, c in v['constants'].items()})} LOPO "
              f"problems {v['lopo']['problems_med_abs_log']:.4f} rows "
              f"{v['lopo']['rows_med_abs_log']:.4f} (zero {v['lopo']['zero_problems_med_abs_log']:.4f})")
    out["chosen_fill"] = min(out["fill"], key=lambda f: (out["fill"][f]["lopo"]
                                                          ["problems_med_abs_log"], f))
    out["p3_constants"] = dict(out["camping"][chosen]["constants"],
                               **out["fill"][out["chosen_fill"]]["constants"])
    with open(a.out, "w") as fh:
        json.dump(out, fh, indent=1)
        fh.write("\n")
    print(f"chosen camping {chosen}, priced rho bands {out['priced_rho_bands']}, chosen fill "
          f"{out['chosen_fill']}; wrote {a.out}")
    return 0


# ---------------------------------------------------------------------------
# freeze
# ---------------------------------------------------------------------------
def blind_rows():
    """graph_core_eval rows of every E MID, prepared from a copy of measurements.csv whose
    meas_pct is 0 on every row (the pricing path cannot see an outcome)."""
    if sha256(MEAS) != sp.PINS["graph/measurements.csv"]:
        raise Refused("graph/measurements.csv is not the pinned file")
    e = sp.load_e()
    tmp = tempfile.mkdtemp(prefix="p3blind")
    try:
        path = os.path.join(tmp, "measurements.csv")
        with open(MEAS, newline="") as fh:
            rd = csv.DictReader(fh)
            cols = rd.fieldnames
            rows = list(rd)
        for r in rows:
            if r["meas_pct"] not in ("", None):
                r["meas_pct"] = "0"
        with open(path, "w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=cols, lineterminator="\n")
            w.writeheader()
            w.writerows(rows)
        prepared, ledger = ge.prepare(path)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    by = {x.r["mid"]: x for x in prepared}
    refused = {r["mid"]: why for r, why in ledger}
    return e, by, refused


def load_sk_freeze():
    if sha256(SK_FREEZE) != SK_FREEZE_SHA:
        raise Refused("the M3 Stream-K E freeze is not the pinned pass/pass file")
    if open(SK_FREEZE + ".sha256").read().split()[:1] != [SK_FREEZE_SHA]:
        raise Refused("the M3 Stream-K freeze sidecar disagrees")
    rows = list(csv.DictReader(open(SK_FREEZE)))
    mids = [r["mid"] for r in rows]
    if len(mids) != len(set(mids)):
        raise Refused("duplicate MID in the Stream-K freeze")
    return {r["mid"]: r for r in rows}


def cmd_freeze(a):
    if os.path.exists(a.out):
        raise Refused(f"{a.out} exists: the E freeze is never regenerated")
    if not gf.committed(CONSTS):
        raise Refused("graph/graph-mag2-p3-constants.json is not committed")
    cons = json.load(open(CONSTS))
    k3 = dict(ge.untrained(), **cons["p3_constants"])
    priced = set(cons["priced_rho_bands"])
    e, by, refused = blind_rows()
    sk = load_sk_freeze()
    out = []
    for r in e:
        mid, fam = r["mid"], r["family"]
        row = {"mid": mid, "family": fam, "arch": r["arch"], "problem": r["problem"],
               "rho_band": r["rho_band"], "token_band": r["token_band"], "tier": r["tier"],
               "solution": r["solution"], "macro_key": r["macro_key"]}
        if fam == "streamk+ws":
            s = sk.get(mid)
            if s is None:
                raise Refused(f"{mid}: Stream-K row without an M3 freeze price")
            row.update({"kind": s["kind"], "source": "m3_sk_freeze_passpass"})
            if s["refused"]:
                row.update({f"p3_{x}_pct": "" for x in ARMS})
                row.update({f"p3_gated_{x}_pct": "0.000000" for x in ARMS})
                row.update({"p3_gated_abstain": 1, "p3_gate_reason": "refused: " + s["refused"]})
            else:
                for x in ARMS:
                    row[f"p3_{x}_pct"] = f"{float(s[f'p3_{x}_pct']):.6f}"
                    row[f"p3_gated_{x}_pct"] = f"{float(s[f'p3_gated_{x}_pct']):.6f}"
                ab = s["gate_priced"] != "1"
                row.update({"p3_gated_abstain": int(ab),
                            "p3_gate_reason": f"stratum {s['stratum']} "
                                              f"{'abstains' if ab else 'priced'} (M3 gate)"})
            out.append(row)
            continue
        x = by.get(mid)
        if x is None:
            row.update({"kind": "", "source": "refused", "p3_gated_abstain": 1,
                        "p3_gate_reason": "edit algebra refused: " + refused.get(mid, "absent")})
            row.update({f"p3_{y}_pct": "" for y in ARMS})
            row.update({f"p3_gated_{y}_pct": "0.000000" for y in ARMS})
            out.append(row)
            continue
        row.update({"kind": x.kind, "source": "graph_core"})
        reasons = set()
        ab_all = True
        for arm in ARMS:
            td = ge.term_deltas(x, k3, arm)
            p = sum(td.values())
            row[f"p3_{arm}_pct"] = f"{100 * math.expm1(p):.6f}"
            if fam in ALWAYS_ABSTAIN or x.kind == "kring":
                g, ab, why = 0.0, True, f"{fam}: unpriced mechanism (always abstains)"
            elif r["arch"] != "gfx1201":
                g, ab, why = 0.0, True, "camping constants identified on gfx1201 only"
            elif r["rho_band"] in priced:
                g, ab, why = p, False, f"rho band {r['rho_band']} priced"
            else:
                g = sum(d for m, d in td.items() if m not in CAMP_TERMS)
                ab = abs(g) <= ACTIVE
                why = f"rho band {r['rho_band']} not priced: camping-type terms cut"
            row[f"p3_gated_{arm}_pct"] = f"{100 * math.expm1(g):.6f}" if not ab else "0.000000"
            ab_all = ab_all and ab
            reasons.add(why)
        row.update({"p3_gated_abstain": int(ab_all), "p3_gate_reason": "; ".join(sorted(reasons))})
        out.append(row)
    with open(a.out, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=PRED_COLS, lineterminator="\n")
        w.writeheader()
        w.writerows(out)
    digest = sha256(a.out)
    with open(a.out + ".sha256", "w") as fh:
        fh.write(f"{digest}  {os.path.basename(a.out)}\n")
    meta = {"schema": "polymorphic-tensile/graph-mag2-p3-e-freeze/1",
            "predictions": {"path": os.path.relpath(a.out, PT), "sha256": digest},
            "inputs": {"constants": {"path": os.path.relpath(CONSTS, PT), "sha256": sha256(CONSTS)},
                       "sk_freeze": {"path": os.path.relpath(SK_FREEZE, PT), "sha256": SK_FREEZE_SHA},
                       "E": {"path": os.path.relpath(sp.OUT, PT), "sha256": sp.E_SHA},
                       "measurements_structure_only": {"path": "graph/measurements.csv",
                                                       "sha256": sha256(MEAS),
                                                       "meas_pct": "overwritten with 0 before "
                                                                   "pricing"},
                       "graph_core": {"sha256": sha256(os.path.join(HERE, "graph_core.py"))}},
            "counts": dict(collections.Counter(f"{r['source']}|gated_abstain={r['p3_gated_abstain']}"
                                               for r in out))}
    with open(a.out.replace(".csv", ".json"), "w") as fh:
        json.dump(meta, fh, indent=1)
        fh.write("\n")
    print(f"wrote {a.out} (+ .sha256, .json): sha256 {digest}")
    for k_, v in sorted(meta["counts"].items()):
        print(f"  {k_}: {v}")
    return 0


# ---------------------------------------------------------------------------
# score
# ---------------------------------------------------------------------------
def load_p3():
    if FROZEN_P3_SHA is None:
        raise Refused("no committed p3 freeze is pinned (FROZEN_P3_SHA)")
    if sha256(OUT) != FROZEN_P3_SHA or open(OUT + ".sha256").read().split()[:1] != [FROZEN_P3_SHA]:
        raise Refused("the p3 E predictions are not the pinned freeze")
    if not gf.committed(OUT):
        raise Refused("the p3 E predictions are not committed")
    with open(OUT, newline="") as fh:
        rd = csv.DictReader(fh)
        if rd.fieldnames != PRED_COLS:
            raise Refused("p3 predictions: unexpected columns")
        rows = list(rd)
    e = sp.load_e()
    if [r["mid"] for r in rows] != [r["mid"] for r in e]:
        raise Refused("p3 predictions: not the E rows once each in E order")
    for r in rows:
        if r["p3_gated_abstain"] not in ("0", "1"):
            raise Refused(f"{r['mid']}: abstain flag")
        for c in PRED_COLS[11:15]:
            if r[c] != "" and not math.isfinite(float(r[c])):
                raise Refused(f"{r['mid']}: {c} not finite")
    return rows


def boot_draws(n_prob, n=2000):
    rng = np.random.default_rng(BOOT_SEED)
    return [rng.integers(0, n_prob, n_prob) for _ in range(n)]


def arm_stats(rows, arm, probs, draws):
    """rows: dicts with meas, prob and the arm's price (None = not priced -> not in this arm's
    table). Returns medians and the paired bootstrap of arm minus zero."""
    err = [mlog(r[arm], r["meas"]) for r in rows]
    zero = [mlog(0.0, r["meas"]) for r in rows]
    byp = collections.defaultdict(list)
    for r, e_, z in zip(rows, err, zero):
        byp[r["prob"]].append((e_, z))
    order = [p for p in probs if p in byp]
    pe = np.array([st.median([a for a, _ in byp[p]]) for p in order])
    pz = np.array([st.median([b for _, b in byp[p]]) for p in order])
    rows_e = [np.array([a for a, _ in byp[p]]) for p in order]
    rows_z = [np.array([b for _, b in byp[p]]) for p in order]
    out = {"rows": len(rows), "problems": len(order),
           "rows_med": float(np.median(err)), "zero_rows_med": float(np.median(zero)),
           "problems_med": float(np.median(pe)), "zero_problems_med": float(np.median(pz))}
    ps = [r[arm] for r in rows]
    ms = [r["meas"] for r in rows]
    out["spearman"] = (float(spearmanr(ps, ms).correlation) if len(rows) >= 5 and
                       np.std(ps) > 0 and np.std(ms) > 0 else None)
    if draws is not None and len(order) >= 2:
        P = len(order)
        dr = draws if len(draws[0]) == P else boot_draws(P, len(draws))
        drow, dprob = [], []
        for idx in dr:
            drow.append(float(np.median(np.concatenate([rows_e[i] for i in idx])) -
                              np.median(np.concatenate([rows_z[i] for i in idx]))))
            dprob.append(float(np.median(pe[idx]) - np.median(pz[idx])))
        out["rows_minus_zero"] = out["rows_med"] - out["zero_rows_med"]
        out["problems_minus_zero"] = out["problems_med"] - out["zero_problems_med"]
        out["rows_minus_zero_ci95"] = [float(np.percentile(drow, 2.5)),
                                       float(np.percentile(drow, 97.5))]
        out["problems_minus_zero_ci95"] = [float(np.percentile(dprob, 2.5)),
                                           float(np.percentile(dprob, 97.5))]
    return out


def score_table(rows, arms, probs, nboot, boot=True):
    res = {}
    for arm in arms:
        sub = [r for r in rows if r.get(arm) is not None]
        if not sub:
            continue
        res[arm] = arm_stats(sub, arm, probs,
                             boot_draws(len({r["prob"] for r in sub}), nboot) if boot else None)
    return res


def cmd_score(a):
    p3 = load_p3()
    legacy = {r["mid"]: r for r in gev.load(gev.PRED)}
    meas = {r["mid"]: r for r in csv.DictReader(open(MEAS))}
    e = sp.load_e()
    probs = []
    for r in e:
        if r["problem"] not in probs:
            probs.append(r["problem"])
    if sha256(P2_SK) != P2_SK_SHA:
        raise Refused("phase-2 Stream-K predictions are not the pinned file")
    p2sk = {r["mid"]: r for r in csv.DictReader(open(P2_SK))}
    rows = []
    for er, pr in zip(e, p3):
        m = meas[er["mid"]]
        lg = legacy[er["mid"]]
        x = {"mid": er["mid"], "prob": er["problem"], "family": er["family"],
             "arch": er["arch"], "tier": er["tier"] or "-", "rho_band": er["rho_band"],
             "token_band": er["token_band"], "meas": float(m["meas_pct"]),
             "solution": er["solution"], "macro_key": er["macro_key"],
             "noise_is_floor": m["noise_kind"].startswith(ge.FLOOR_PREFIX)
             if m["noise_pct"] not in ("", None) else False,
             "zero": 0.0}
        for arm in ARMS:
            x[f"p1_loco_{arm}"] = float(lg[f"p1_loco_{arm}_pct"])
            x[f"p2_id_{arm}"] = float(lg[f"id_{arm}_pct"])
            x[f"p2_id_gated_{arm}"] = float(lg[f"id_gated_{arm}_pct"])
            v = pr[f"p3_{arm}_pct"]
            x[f"p3_{arm}"] = float(v) if v != "" else 0.0
            x[f"p3_gated_{arm}"] = float(pr[f"p3_gated_{arm}_pct"])
            if er["mid"] in p2sk:
                x[f"p2_sk_{arm}"] = float(p2sk[er["mid"]][f"sk_{arm}_pct"])
            x[f"p3_gated_priced_{arm}"] = (x[f"p3_gated_{arm}"] if pr["p3_gated_abstain"] == "0"
                                           else None)
        rows.append(x)
    arms = ["zero"] + [f"{p}_{a}" for p in ("p1_loco", "p2_id", "p2_id_gated", "p2_sk", "p3",
                                              "p3_gated", "p3_gated_priced") for a in ARMS]
    out = {"schema": "polymorphic-tensile/graph-mag2-e-score/1",
           "inputs": {"p3": {"path": os.path.relpath(OUT, PT), "sha256": FROZEN_P3_SHA},
                      "E": {"path": os.path.relpath(sp.OUT, PT), "sha256": sp.E_SHA},
                      "measurements": sha256(MEAS)},
           "bootstrap": {"resamples": a.boot, "seed": BOOT_SEED,
                         "problems": "first-seen order of graph/eval/graph-mag2-split.csv"},
           "E": score_table(rows, arms, probs, a.boot)}
    # breakdowns (no bootstrap)
    for key in ("family", "arch", "tier", "rho_band", "token_band"):
        out[f"by_{key}"] = {v: score_table([r for r in rows if r[key] == v], arms, probs, 0,
                                           boot=False)
                            for v in sorted({r[key] for r in rows})}
    # sensitivities (A1, A4, R10)
    universe = collections.Counter(r["problem"] for r in csv.DictReader(open(gev.PRED)))
    in_e = collections.Counter(r["prob"] for r in rows)
    whole = {p for p in in_e if in_e[p] == universe[p]}
    sens = {
        "A1_minus_cap_problems": lambda r: r["prob"] not in CAP_PROBLEMS,
        "A4_minus_K12": lambda r: r["macro_key"] != K12_MACRO,
        "A4_numeric_index": lambda r: r["solution"].isdigit(),
        "A4_whole_problems": lambda r: r["prob"] in whole,
        "R10_indexed_noncustom_floor": lambda r: (r["solution"].isdigit() and r["solution"] not in
                                                  CUSTOM_PLACEHOLDER and r["noise_is_floor"]),
    }
    out["sensitivities"] = {}
    for name, f in sens.items():
        sub = [r for r in rows if f(r)]
        out["sensitivities"][name] = score_table(sub, arms, probs, a.boot)
    with open(a.out, "w") as fh:
        json.dump(out, fh, indent=1)
        fh.write("\n")
    print(f"E: {len(rows)} rows, {len(probs)} problems")
    for arm, s in out["E"].items():
        ci = s.get("problems_minus_zero_ci95")
        print(f"  {arm:28s} n={s['rows']:3d}/{s['problems']:3d} rows {s['rows_med']:.4f} "
              f"(zero {s['zero_rows_med']:.4f}) problems {s['problems_med']:.4f} (zero "
              f"{s['zero_problems_med']:.4f}) CI(prob) {ci and [round(c, 4) for c in ci]} "
              f"rho {s['spearman'] and round(s['spearman'], 3)}")
    return 0


# ---------------------------------------------------------------------------
# selftest
# ---------------------------------------------------------------------------
def cmd_selftest(a):
    """The p3 reader refuses damaged copies (run after the freeze is pinned)."""
    global OUT
    if FROZEN_P3_SHA is None:
        print("selftest: no freeze pinned yet; checking the blind pricing path only")
        e, by, refused = blind_rows()
        mids = [r["mid"] for r in e]
        print(f"  E {len(mids)} rows; graph_core rows {sum(1 for m in mids if m in by)}; "
              f"refused {sum(1 for m in mids if m in refused)}")
        return 0
    orig = OUT
    load_p3()
    lines = open(orig).read().splitlines(True)
    faults = {"row deleted": lambda L: L[:5] + L[6:], "row duplicated": lambda L: L[:6] + L[5:],
              "price changed": lambda L: L[:5] + [L[5].replace(",0.", ",9.", 1)] + L[6:],
              "header changed": lambda L: [L[0].replace("p3_gated_abstain", "abstain")] + L[1:],
              "truncated": lambda L: L[:len(L) // 2]}
    tmp = tempfile.mkdtemp(prefix="p3self")
    bad = []
    try:
        for name, f in faults.items():
            OUT = os.path.join(tmp, "p.csv")
            open(OUT, "w").write("".join(f(list(lines))))
            shutil.copy(orig + ".sha256", OUT + ".sha256")
            try:
                load_p3()
                bad.append(name)
            except Refused as ex:
                print(f"  {name:16s} refused ({str(ex)[:60]})")
    finally:
        OUT = orig
        shutil.rmtree(tmp, ignore_errors=True)
    print("selftest:", "FAILED " + str(bad) if bad else "all damaged copies refused")
    return 1 if bad else 0


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name, outp in (("forms", CONSTS), ("freeze", OUT), ("score", SCORE), ("selftest", None)):
        p = sub.add_parser(name)
        if outp:
            p.add_argument("--out", default=outp)
        if name == "score":
            p.add_argument("--boot", type=int, default=2000)
    a = ap.parse_args()
    try:
        return {"forms": cmd_forms, "freeze": cmd_freeze, "score": cmd_score,
                "selftest": cmd_selftest}[a.cmd](a)
    except (Refused, gf.Refused, gs.Refused, sp.Refused, gm.Refused, gid.Refused,
            gev.Invalid) as ex:
        print(f"REFUSED: {ex}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
