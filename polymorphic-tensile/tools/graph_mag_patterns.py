#!/usr/bin/env python3
# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT
"""Usage: graph_mag_patterns.py [--consts graph/graph-mag-constants.json] [--window primary]
                              [--out graph/eval/graph-mag-patterns.json]

Session graph-mag, deliverable 5: the recovery-pattern catalogue re-priced with the camping
constants identified on the disjoint set.  For every graph-v2 pattern (graph_core.load_patterns)
and every measured pair it carries (trigger_mid / compensation_mid rows of
graph/measurements.csv), on the TRIGGER row's base cell (graph_core_ingest.row_cell):

  * graph_core.pattern_lookup(cell, the pattern's trigger, its first requirement) under
    (a) phase 1's calibration (graph/constants-v2.json) and (b) the same constants with
    kappa_camp, rho0 and I0 replaced by the identification fit (--consts, --window);
  * the pattern's predicted change vs the trigger, ratio_pct(compensation, trigger), next to the
    pair's measured recovery_vs_trigger_pct, and whether the pattern is proposable;
  * (b) is PRICED only where the cell's rho band is identified by the ID set (the gate of
    graph-mag-constants.json); elsewhere it is reported as rank-only (the sign of the predicted
    change) and its price is left unset, as the id_gated arm does for su_removal;
  * the handoff guard of the pattern on the same cell (shape match, failed clauses, unverified
    host clauses), evaluated separately for every pattern; the constants never change it;
  * where a guard names its qualified pins (MK_in x N_in with the pinned kernel fields), the
    pattern on those pins too: guard shape match, chosen compensation and predicted recovery
    under both constant sets (rank only outside identified bands).

Not a held-out test: only the camping triple is held out from these rows (it was fitted on the
disjoint ID set); every other constant is phase 1's full-data calibration.  No fitting, no GPU.
"""
import argparse
import collections
import csv
import json
import math
import os
import statistics as st
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import graph_core as gc  # noqa: E402
import graph_core_ingest as gi  # noqa: E402

CONSTS = os.path.join(gc.GRAPH_DIR, "graph-mag-constants.json")
OUT = os.path.join(gc.GRAPH_DIR, "eval", "graph-mag-patterns.json")
MEAS = os.path.join(gc.GRAPH_DIR, "measurements.csv")
CAMP3 = ("kappa_camp", "rho0", "I0")


def mlog(p, m):
    return abs(math.log((100.0 + p) / (100.0 + m)))


def one(cell, pat, k):
    req = (pat.get("requirement") or ["both"])[0]
    req = "both" if req == "any" else req
    for r in gc.pattern_lookup(cell, pat["trigger"]["edit"], req, k):
        if r["pattern"] == pat["id"]:
            return r
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--consts", default=CONSTS)
    ap.add_argument("--window", default="primary", choices=("primary", "probe"))
    ap.add_argument("--out", default=OUT)
    a = ap.parse_args()
    c = json.load(open(a.consts))
    w = c["windows"][a.window]
    identified = {b for b, g in w["gate"].items() if g["identified"]}
    k1 = gc.load_constants(gc.CONSTANTS_PATH)
    km = dict(k1, **{n: float(w["constants"][n]) for n in CAMP3})
    meas = {r["mid"]: r for r in csv.DictReader(open(MEAS))}
    res = {"schema": "polymorphic-tensile/graph-mag-patterns/1",
           "consts": os.path.relpath(a.consts, gc.PT), "window": a.window,
           "identified_rho_bands": sorted(identified),
           "camping_triple": {n: km[n] for n in CAMP3}, "patterns": {}}
    for pat in gc.load_patterns():
        pairs = [p for mr in (pat.get("measured_recovery") or []) if isinstance(mr, dict)
                 for p in mr.get("pairs", []) if p.get("trigger_mid") in meas]
        guard = pat.get("handoff_guard")
        recs = []
        for p in pairs:
            row = meas[p["trigger_mid"]]
            cell = dict(gi.row_cell(row))
            cell.pop("base_us", None)
            band = row["rho_band"]
            got = {}
            for name, k in (("phase1", k1), ("mag", km)):
                try:
                    r = one(cell, pat, k)
                except ValueError as ex:
                    r = {"error": str(ex)}
                got[name] = r
            r1, rm = got["phase1"], got["mag"]

            def chg(r):
                if not r or r.get("error") or r.get("pred_delta_vs_base_pct") is None or \
                        r.get("pred_recovery_pp") is None:
                    return None
                trig = r["pred_delta_vs_base_pct"] + r["pred_recovery_pp"]
                return gc.ratio_pct(r["pred_delta_vs_base_pct"], trig)
            c1, cm = chg(r1), chg(rm)
            priced = cm is not None and band in identified
            recs.append({
                "trigger_mid": p["trigger_mid"], "compensation_mid": p.get("compensation_mid"),
                "problem": p.get("problem"), "rho_band": band,
                "measured_vs_trigger_pct": p.get("recovery_vs_trigger_pct"),
                "recovery_basis": p.get("recovery_basis"),
                "phase1_pred_vs_trigger_pct": c1,
                "mag_pred_vs_trigger_pct": cm if priced else None,
                "mag_rank_only_sign": (None if cm is None else
                                       (0 if abs(cm) < 1e-9 else (1 if cm > 0 else -1))),
                "mag_priced": priced,
                "proposable_phase1": bool(r1 and r1.get("proposable")),
                "proposable_mag": bool(rm and rm.get("proposable")),
                "handoff_guard_shape_match": (r1 or {}).get("handoff_guard_shape_match"),
                "handoff_guard_fails": (r1 or {}).get("handoff_guard_fails"),
                "errors": [x.get("error") for x in (r1, rm) if x and x.get("error")]})
        summ = {"pairs": len(recs), "has_handoff_guard": guard is not None}
        ok = [r for r in recs if r["measured_vs_trigger_pct"] is not None]
        if ok:
            m = [r["measured_vs_trigger_pct"] for r in ok]
            summ["zero_med_abs_log"] = st.median(mlog(0.0, y) for y in m)
            p1 = [(r["phase1_pred_vs_trigger_pct"], r["measured_vs_trigger_pct"]) for r in ok
                  if r["phase1_pred_vs_trigger_pct"] is not None]
            summ["phase1_n"] = len(p1)
            summ["phase1_med_abs_log"] = st.median(mlog(a_, b_) for a_, b_ in p1) if p1 else None
            pm = [(r["mag_pred_vs_trigger_pct"], r["measured_vs_trigger_pct"]) for r in ok
                  if r["mag_priced"]]
            summ["mag_priced_n"] = len(pm)
            summ["mag_priced_med_abs_log"] = (st.median(mlog(a_, b_) for a_, b_ in pm)
                                              if pm else None)
            summ["zero_on_mag_priced"] = (st.median(mlog(0.0, b_) for _, b_ in pm)
                                          if pm else None)
            sg = [(r["mag_rank_only_sign"], r["measured_vs_trigger_pct"]) for r in ok
                  if r["mag_rank_only_sign"] not in (None, 0) and
                  abs(r["measured_vs_trigger_pct"]) > 1.0]
            summ["mag_sign_n"] = len(sg)
            summ["mag_sign_agree"] = sum((s > 0) == (y > 0) for s, y in sg)
        g = collections.Counter(str(r["handoff_guard_shape_match"]) for r in recs)
        summ["guard_shape_match"] = dict(g)
        summ["proposable_phase1"] = sum(r["proposable_phase1"] for r in recs)
        summ["proposable_mag"] = sum(r["proposable_mag"] for r in recs)
        pins = []
        gp = (guard or {}).get("predicates") or {}
        if gp.get("MK_in") and gp.get("N_in"):        # the guard's own qualified pins
            for (M, K) in gp["MK_in"]:
                for N in gp["N_in"]:
                    cell = {"arch": gp.get("arch_in", ["gfx1201"])[0],
                            "dtype": gp.get("dtype_in", ["f16"])[0], "M": M, "N": N, "K": K,
                            "batch": gp.get("batch_eq", 1), "transA": "T", "transB": "N",
                            "GSU": gp.get("GSU_eq", 1)}
                    if gp.get("MT_eq"):
                        cell["MT0"], cell["MT1"] = gp["MT_eq"]
                    for src, dst in (("DU_eq", "DU"), ("WGM_eq", "WGM"), ("SU_eq", "SU"),
                                     ("shift_eq", "shift")):
                        if src in gp:
                            cell[dst] = gp[src]
                    if gp.get("mapping_in"):
                        cell["mapping"] = gp["mapping_in"][0]
                    band = gc.rho_band(gc.regime(cell)["rho"])
                    got = {}
                    for name, k in (("phase1", k1), ("mag", km)):
                        try:
                            got[name] = one(cell, pat, k)
                        except ValueError as ex:
                            got[name] = {"error": str(ex)}
                    r1, rm = got["phase1"], got["mag"]
                    pins.append({
                        "M": M, "N": N, "K": K, "rho_band": band,
                        "handoff_guard_shape_match": (r1 or {}).get("handoff_guard_shape_match"),
                        "handoff_guard_fails": (r1 or {}).get("handoff_guard_fails"),
                        "handoff_guard_unknown": (r1 or {}).get("handoff_guard_unknown"),
                        "compensation_phase1": (r1 or {}).get("compensation"),
                        "compensation_mag": (rm or {}).get("compensation"),
                        "pred_recovery_pp_phase1": (r1 or {}).get("pred_recovery_pp"),
                        "pred_recovery_pp_mag": ((rm or {}).get("pred_recovery_pp")
                                                 if band in identified else None),
                        "mag_rank_only": band not in identified,
                        "proposable_phase1": bool((r1 or {}).get("proposable")),
                        "proposable_mag": bool((rm or {}).get("proposable"))})
        summ["guard_pins"] = len(pins)
        res["patterns"][pat["id"]] = {"summary": summ, "pairs": recs, "guard_pins": pins}
    with open(a.out, "w") as fh:
        json.dump(res, fh, indent=1)
        fh.write("\n")
    print(f"identified rho bands: {sorted(identified)}; triple "
          f"{ {n: round(km[n], 4) for n in CAMP3} }")
    print("| pattern | pairs | zero | phase-1 (n) | mag priced (n) | zero on priced | "
          "rank-only sign agree | proposable p1/mag | guard shape match |")
    print("|---|---:|---:|---:|---:|---:|---:|---:|---|")

    def f(v):
        return "—" if v is None else f"{v:.4f}"
    for pid, d in res["patterns"].items():
        s = d["summary"]
        if not s["pairs"]:
            print(f"| {pid} | 0 | | | | | | | {s['guard_shape_match']} |")
            continue
        print(f"| {pid} | {s['pairs']} | {f(s.get('zero_med_abs_log'))} | "
              f"{f(s.get('phase1_med_abs_log'))} ({s.get('phase1_n')}) | "
              f"{f(s.get('mag_priced_med_abs_log'))} ({s.get('mag_priced_n')}) | "
              f"{f(s.get('zero_on_mag_priced'))} | {s.get('mag_sign_agree')}/{s.get('mag_sign_n')} | "
              f"{s['proposable_phase1']}/{s['proposable_mag']} | {s['guard_shape_match']} |")
    for pid, d in res["patterns"].items():
        for pin in d["guard_pins"]:
            print(f"  guard pin {pid} M{pin['M']} N{pin['N']} K{pin['K']} ({pin['rho_band']}): "
                  f"shape match {pin['handoff_guard_shape_match']}; phase-1 "
                  f"{pin['compensation_phase1']} {pin['pred_recovery_pp_phase1']} pp "
                  f"proposable {pin['proposable_phase1']}; mag {pin['compensation_mag']} "
                  f"{'rank only' if pin['mag_rank_only'] else pin['pred_recovery_pp_mag']} "
                  f"proposable {pin['proposable_mag']}")
    print(f"wrote {os.path.relpath(a.out, gc.PT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
