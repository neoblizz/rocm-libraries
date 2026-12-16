#!/usr/bin/env python3
# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT
"""Usage: graph_core_freeze.py p3 [--rev origin/polymorphic-tensile] [--out graph/edits/graph-core-p3-frozen.json]
       graph_core_freeze.py score-p3 [--frozen graph/edits/graph-core-p3-frozen.json] [--out graph/eval/p3_heldout.json]

Freeze the graph's predictions for NEW held-out cells before their measurements are read.

  p3   feature-enable phase 3 (gfx942/gfx950): for every frozen cell, the graph prices
       sk3 = add_node(StreamK) on the planned static grid, sk4 = the dynamic work queue at its
       planned geometry (grid, parts = items / tiles), sk4_ws = sk4 + WorkQueueStealing, and
       S/Q = stealing on top of the queue.  Inputs are ONLY the frozen plan tables
       (data/feature_enable_p3_frozen_<arch>.csv at --rev) plus, for the anchored arm, each
       cell's incumbent time (inc_mean_us), which the script reads without printing anything
       else from the measured table.
  score-p3  AFTER the freeze is committed: join the frozen predictions to
       data/feature_enable_p3_measured_<arch>.csv (arm deltas vs the incumbent, S/Q from the
       ws_vs_q columns) and report rank correlation, magnitude error, within-one-floor, sign
       accuracy and the enable decisions, next to the zero predictor and the P3 session's own
       frozen predictions.  Held-out only: these rows never enter a calibration.
The Stream-K/WS constants (t_fixed_us, sk_fixed_us, sk_tile_us, ws_probe_us) are fitted on the
committed measurements with every row of the SAME problems (arch, M, N, K, batch) purged, in
two arms: structure-only (no measured time anywhere) and anchored (training and test rows use
their own incumbent time).  Writes the edit record (predictions, constants, purge list, model
commit).  No GPU.
"""
import argparse
import csv
import json
import math
import os
import subprocess
import sys

import numpy as np
from scipy.optimize import least_squares

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import graph_core as gc  # noqa: E402
import graph_core_ingest as gi  # noqa: E402

SK_CONSTANTS = ("t_fixed_us", "sk_fixed_us", "sk_tile_us", "ws_probe_us")
BOUNDS = {"t_fixed_us": (0.0, 9.0), "sk_fixed_us": (-2.0, 10.0), "sk_tile_us": (-1.0, 5.0),
          "ws_probe_us": (-5.0, 20.0)}
TAU = 0.01


def git(*args):
    return subprocess.run(["git", *args], capture_output=True, text=True, cwd=gc.PT,
                          check=True).stdout


def prob_key(arch, M, N, K, B):
    return f"{arch}|{int(M)}|{int(N)}|{int(K)}|{int(B or 1)}"


def train_rows(purge):
    out = []
    for r in csv.DictReader(open(os.path.join(gc.GRAPH_DIR, "measurements.csv"))):
        if r["case"] not in ("streamk", "work_stealing") or r["valid"] != "yes" or r["exclude"]:
            continue
        if prob_key(r["arch"], r["M"], r["N"], r["K"], r["batch"]) in purge:
            continue
        cell = gi.row_cell(r)
        base, _, _ = gc.apply_edit(cell, gc.parse_edit(r["base_edit"]))
        out.append((r, base, gc.parse_edit(r["edit"])))
    return out


def price(base, ops, k, base_us):
    """Graph prediction (log ratio) for one edit; base_us None = structure-only."""
    b = {f: v for f, v in base.items() if f != "base_us"}
    p = gc.predict(b, ops, k, base_us=base_us)
    return p["dlog"]


def fit(rows, anchored):
    k = gc.load_constants(None)
    for n in SK_CONSTANTS:
        k[n] = gc.PRIOR_CONSTANTS[n]["value"]
    y = np.array([math.log1p(float(r["meas_pct"]) / 100) for r, _, _ in rows])
    s = np.array([math.sqrt((float(r["noise_pct"] or 1) / 100) ** 2 + TAU ** 2)
                  for r, _, _ in rows])

    def unpack(v):
        kk = dict(k)
        kk.update(dict(zip(SK_CONSTANTS, v)))
        return kk

    def resid(v):
        kk = unpack(v)
        return (np.array([price(b, ops, kk, float(r["base_us"]) if anchored else None)
                          for r, b, ops in rows]) - y) / s
    lo = [BOUNDS[n][0] for n in SK_CONSTANTS]
    hi = [BOUNDS[n][1] for n in SK_CONSTANTS]
    best = None
    for x0 in ([0.0, 0.0, 0.0, 0.0], [2.0, 1.0, 0.5, 0.5]):
        res = least_squares(resid, x0, bounds=(lo, hi), loss="soft_l1", f_scale=1.0,
                            max_nfev=300)
        if best is None or res.cost < best.cost:
            best = res
    return unpack(best.x), {n: round(float(v), 4) for n, v in zip(SK_CONSTANTS, best.x)}


def p3_cells(rev):
    cells = []
    for arch in ("gfx942", "gfx950"):
        rel = f"polymorphic-tensile/data/feature_enable_p3_frozen_{arch}.csv"
        for i, r in enumerate(csv.DictReader(git("show", f"{rev}:{rel}").splitlines())):
            if r.get("duplicate_of"):
                continue
            da = gi._dt(r["pt_DataTypeA"]) or gi._dt(r["pt_DataType"])
            db = gi._dt(r["pt_DataTypeB"]) or da
            dd = gi._dt(r["pt_DestDataType"]) or da
            occ = int(r["occupancy"]) if r["occupancy"].lstrip("-").isdigit() and \
                int(r["occupancy"]) > 0 else 1
            cell = {"arch": arch, "dtype": da[0], "M": int(r["M"]), "N": int(r["N"]),
                    "K": int(r["K"]), "batch": int(r["B"] or 1), "MT0": int(r["mt0"]),
                    "MT1": int(r["mt1"]), "DU": int(r["depthu"]), "GSU": int(r["gsu_eff"]),
                    "GSU_inc": int(r["gsu_eff"]), "occupancy": occ, "bpe_d": dd[1],
                    "ws_bpe": int(r["ws_bpe"] or 4),
                    "transA": "T" if r["pt_TransposeA"] == "True" else "N",
                    "transB": "T" if r["pt_TransposeB"] == "True" else "N"}
            if db != da:
                cell["dtypeB"] = db[0]
            T = int(r["tiles"])
            q = (int(r["sk4_dyn_grid"]), max(1, int(r["sk4_dyn_items"]) // T))
            qs = (int(r["sk4_ws_dyn_grid"]), max(1, int(r["sk4_ws_dyn_items"]) // T))
            edits = {
                "sk3": f"add_node(StreamK,grid={r['sk_grid']})",
                "sk4": f"add_node(StreamK,WA=queue,grid={q[0]},parts={q[1]})",
                "sk4_ws": f"add_node(StreamK,WA=queue,grid={qs[0]},parts={qs[1]});"
                          "add_node(WorkQueueStealing)",
            }
            cells.append({"arch": arch, "cell": r["cell"], "cfg": cell, "edits": edits,
                          "queue": f"add_node(StreamK,WA=queue,grid={q[0]},parts={q[1]})",
                          "stratum": r["stratum"], "source": f"{rev}:{rel}:{i + 2}",
                          "p3_frozen": {a: r.get(f"predicted_delta_{a}") for a in
                                        ("sk3", "sk4", "sk4_ws")}})
    return cells


def incumbent_times(rev):
    """{(arch, cell): median inc_mean_us} read from the measured tables; nothing else is used."""
    out = {}
    for arch in ("gfx942", "gfx950"):
        rel = f"polymorphic-tensile/data/feature_enable_p3_measured_{arch}.csv"
        vals = {}
        for r in csv.DictReader(git("show", f"{rev}:{rel}").splitlines()):
            v = gi.fnum(r.get("inc_mean_us"))
            if v:
                vals.setdefault(r["cell"], []).append(v)
        for c, v in vals.items():
            out[(arch, c)] = float(np.median(v))
    return out


def cmd_p3(a):
    rev = git("rev-parse", "--short=11", a.rev).strip()
    cells = p3_cells(rev)
    purge = {prob_key(c["arch"], c["cfg"]["M"], c["cfg"]["N"], c["cfg"]["K"], c["cfg"]["batch"])
             for c in cells}
    rows = train_rows(purge)
    k_struct, v_struct = fit(rows, anchored=False)
    k_anch, v_anch = fit(rows, anchored=True)
    inc = incumbent_times(rev)
    preds = []
    for c in cells:
        t_inc = inc.get((c["arch"], c["cell"]))
        for arm, edit in list(c["edits"].items()) + [("S/Q", "add_node(WorkQueueStealing)")]:
            base = dict(c["cfg"])
            if arm == "S/Q":
                base, _, _ = gc.apply_edit(base, gc.parse_edit(c["queue"]))
            ops = gc.parse_edit(edit)
            ps = 100 * math.expm1(price(base, ops, k_struct, None))
            pa = 100 * math.expm1(price(base, ops, k_anch, t_inc)) if t_inc else None
            sk = gc.streamk_structure(gc.apply_edit(c["cfg"], gc.parse_edit(
                c["edits"]["sk4"] if arm == "S/Q" else edit))[0])
            preds.append({"arch": c["arch"], "cell": c["cell"], "arm": arm,
                          "edit": edit, "base_edit": c["queue"] if arm == "S/Q" else "",
                          "pred_structure_only_pct": round(ps, 3),
                          "pred_anchored_pct": None if pa is None else round(pa, 3),
                          "anchor": "median incumbent time of the cell (inc_mean_us)"
                          if arm != "S/Q" else "incumbent time (queue time unknown before "
                                               "measurement; S/Q anchored on it)",
                          "graph_path": {"stratum": c["stratum"][:4], "tier": sk["tier"],
                                         "dp_path": sk["dp_path"], "sk_path": sk["sk_path"],
                                         "segs": sk["segs"], "n_inside": sk["n_inside"],
                                         "grid": sk["grid_used"], "whole": sk["whole"]},
                          "p3_session_frozen_pct": (None if arm == "S/Q" or
                                                    c["p3_frozen"].get(arm) in (None, "")
                                                    else round(100 * float(c["p3_frozen"][arm]), 3)),
                          "source": c["source"]})
    head = git("rev-parse", "--short=11", "HEAD").strip()
    dirty = bool(git("status", "--porcelain", "--", "tools/graph_core.py").strip())
    rec = {
        "edit_id": "graph-core-p3-frozen",
        "session": "graph-core",
        "status": "predicted (frozen before the measured P3 values were read)",
        "model_commit": head + (" (+uncommitted tools/graph_core.py)" if dirty else ""),
        "inputs": f"{rev}: data/feature_enable_p3_frozen_gfx942.csv, "
                  "data/feature_enable_p3_frozen_gfx950.csv (plan tables); anchored arm also "
                  "reads inc_mean_us from data/feature_enable_p3_measured_<arch>.csv",
        "ops": ["add_node(StreamK) [sk3, planned static grid]",
                "add_node(StreamK,WA=queue,grid,parts) [sk4]",
                "add_node(StreamK,WA=queue,grid,parts);add_node(WorkQueueStealing) [sk4_ws]",
                "add_node(WorkQueueStealing) on the queue [S/Q]"],
        "nodes": ["StreamK", "WorkQueueStealing", "GlobalSplitU", "TAIL_WAVE_FILL",
                  "PARTIAL_TILE_FIXUP", "BW_SATURATION", "KERNEL_FIXED_LATENCY",
                  "PERSISTENT_TILE_OVERHEAD", "QUEUE_ATOMIC", "SK_SETUP_COST"],
        "edges": ["clamp:StreamK->GlobalSplitU", "perf:StreamK->PERSISTENT_TILE_OVERHEAD",
                  "perf:WorkQueueStealing->QUEUE_ATOMIC", "perf:StreamK->SK_SETUP_COST",
                  "perf:KERNEL_FIXED_LATENCY->TIME", "perf:BW_SATURATION->TIME"],
        "fit": {"rows": len(rows), "mids": [r["mid"] for r, _, _ in rows],
                "purged_problems": sorted(purge),
                "constants_structure_only": v_struct, "constants_anchored": v_anch,
                "loss": "soft_l1 on (pred-meas)/sqrt(noise^2+0.01^2), log time ratio"},
        "decision_rule": "enable an arm iff the predicted delta < -1 pp (pre-action threshold, "
                         "fixed before measurement); S/Q: propose stealing iff < -1 pp",
        "predictions": preds,
    }
    os.makedirs(os.path.dirname(a.out), exist_ok=True)
    with open(a.out, "w") as fh:
        json.dump(rec, fh, indent=1)
        fh.write("\n")
    n_en = sum(1 for p in preds if p["arm"] != "S/Q" and p["pred_structure_only_pct"] < -1)
    print(f"froze {len(preds)} predictions for {len(cells)} cells (fit rows {len(rows)}, "
          f"purged problems {len(purge)}); structure-only enables {n_en} arms; "
          f"constants struct {v_struct} anchored {v_anch} -> {os.path.relpath(a.out, gc.PT)}")
    return 0


def _metrics(pairs):
    """pairs: [(pred_pct, meas_pct, floor_pct)] -> metrics (predictions may be None)."""
    from scipy.stats import spearmanr
    pts = [(p, m, f) for p, m, f in pairs if p is not None and m is not None]
    if not pts:
        return {"n": 0}
    P = np.array([p for p, _, _ in pts])
    Mm = np.array([m for _, m, _ in pts])
    F = np.array([f for _, _, f in pts])
    out = {"n": len(pts)}
    out["spearman"] = (float(spearmanr(P, Mm).correlation)
                       if len(pts) >= 5 and np.std(P) > 0 and np.std(Mm) > 0 else None)
    out["med_abs_log"] = float(np.median(np.abs(np.log((100 + P) / (100 + Mm)))))
    out["within_one_floor"] = float(np.mean(np.abs(P - Mm) <= F))
    res = np.abs(Mm) > F
    out["n_resolved"] = int(res.sum())
    out["sign_acc_resolved"] = float(np.mean(np.sign(P[res]) == np.sign(Mm[res]))) \
        if res.sum() else None
    return out


def cmd_score_p3(a):
    rec = json.load(open(a.frozen))
    meas = {}
    for arch in ("gfx942", "gfx950"):
        rel = f"data/feature_enable_p3_measured_{arch}.csv"
        for i, r in enumerate(csv.DictReader(open(os.path.join(gc.PT, rel)))):
            if not r.get("arm") or not r.get("meas_delta_mean"):
                continue
            ok = r["inc_valid"] == "pass" and r["edit_valid"] == "pass"
            mism = r["edit_final"] != {"sk3": r["sk_grid"]}.get(r["arm"], r["edit_final"])
            meas[(arch, r["cell"], r["arm"])] = {
                "meas_pct": 100 * float(r["meas_delta_mean"]),
                "floor_pct": 100 * float(r["floor_used"]), "valid": ok,
                "final_grid": r["edit_final"], "verdict": r["verdict"],
                "src": f"{rel}:{i + 2}"}
            if r["arm"] == "sk4_ws" and r.get("ws_vs_q_mean"):
                meas[(arch, r["cell"], "S/Q")] = {
                    "meas_pct": 100 * float(r["ws_vs_q_mean"]),
                    "floor_pct": 100 * float(r["ws_vs_q_floor"]), "valid": ok,
                    "final_grid": r["edit_final"], "verdict": r["ws_vs_q_verdict"],
                    "src": f"{rel}:{i + 2}"}
    rows = []
    for p in rec["predictions"]:
        m = meas.get((p["arch"], p["cell"], p["arm"]))
        if not m:
            continue
        planned = p["graph_path"]["grid"]
        rows.append({**p, **m, "grid_realized_as_planned":
                     str(planned) == str(m["final_grid"]) or p["arm"] == "sk3"})
    out = {"frozen_record": os.path.relpath(a.frozen, gc.PT),
           "frozen_model_commit": rec["model_commit"],
           "decision_threshold_pp": -1.0, "rows": rows, "by": {}}
    groups = {"all arms": lambda r: r["arm"] != "S/Q", "S/Q": lambda r: r["arm"] == "S/Q",
              "sk3": lambda r: r["arm"] == "sk3", "sk4": lambda r: r["arm"] == "sk4",
              "sk4_ws": lambda r: r["arm"] == "sk4_ws"}
    for g, sel in groups.items():
        rs = [r for r in rows if sel(r) and r["valid"]]
        res = {}
        for lab, key in (("graph structure-only", "pred_structure_only_pct"),
                         ("graph anchored", "pred_anchored_pct"),
                         ("P3 session frozen", "p3_session_frozen_pct"),
                         ("zero", None)):
            res[lab] = _metrics([((r[key] if key else 0.0), r["meas_pct"], r["floor_pct"])
                                 for r in rs])
        dec = {}
        if g != "S/Q":
            for lab, key in (("structure-only", "pred_structure_only_pct"),
                             ("anchored", "pred_anchored_pct")):
                en = [r for r in rs if r[key] is not None and r[key] < -1.0]
                gain = [r for r in rs if r["meas_pct"] < -r["floor_pct"]]
                dec[lab] = {"enabled": len(en),
                            "enabled_and_gain": sum(1 for r in en if r["meas_pct"] <
                                                    -r["floor_pct"]),
                            "enabled_but_slower": sum(1 for r in en if r["meas_pct"] >
                                                      r["floor_pct"]),
                            "missed_gains": sum(1 for r in gain if r not in en),
                            "measured_gains": len(gain)}
        out["by"][g] = {"n": len(rs), "metrics": res, "decisions": dec,
                        "unrealized_grid": sum(1 for r in rs if not r["grid_realized_as_planned"])}
    os.makedirs(os.path.dirname(a.out), exist_ok=True)
    with open(a.out, "w") as fh:
        json.dump(out, fh, indent=1)
        fh.write("\n")
    for g, v in out["by"].items():
        print(f"{g:<9} n={v['n']} unrealized_grid={v['unrealized_grid']}")
        for lab, m in v["metrics"].items():
            print(f"   {lab:<22} " + " ".join(f"{k}={round(x, 3) if isinstance(x, float) else x}"
                                             for k, x in m.items()))
        for lab, d in v["decisions"].items():
            print(f"   decisions {lab:<15} {d}")
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("p3")
    p.add_argument("--rev", default="origin/polymorphic-tensile")
    p.add_argument("--out", default=os.path.join(gc.GRAPH_DIR, "edits",
                                                 "graph-core-p3-frozen.json"))
    q = sub.add_parser("score-p3")
    q.add_argument("--frozen", default=os.path.join(gc.GRAPH_DIR, "edits",
                                                    "graph-core-p3-frozen.json"))
    q.add_argument("--out", default=os.path.join(gc.GRAPH_DIR, "eval", "p3_heldout.json"))
    a = ap.parse_args()
    return {"p3": cmd_p3, "score-p3": cmd_score_p3}[a.cmd](a)


if __name__ == "__main__":
    sys.exit(main())
