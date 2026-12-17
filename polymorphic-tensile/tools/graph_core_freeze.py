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
       ws_vs_q columns) with fail-closed validation (identity, completeness, positive finite
       timings and floors, Q present for S/Q, trusted digests of the frozen forecast and both
       tables enforced before scoring) and report rank correlation,
       magnitude error, within-one-floor (verdict and guard floors), sign accuracy and the
       point-prediction enables, for all rows and the matched-grid subset, next to the zero
       predictor, the P3 session's frozen predictions and a coherent S/Q composition.  This is
       a problem-purged historical transfer with prior aggregate disclosure, not a blind test.
       Held-out only: these rows never enter a calibration.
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


def _sha256(path):
    import hashlib
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def _pos(r, key):
    """A finite positive number from a table cell, else None."""
    try:
        v = float(r.get(key, ""))
    except (TypeError, ValueError):
        return None
    return v if math.isfinite(v) and v > 0 else None


FREEZE_COMMIT = "880050e8a711630a38af5279de837ebac33709a7"
TRUSTED = {  # path -> (commit, sha256), pinned before any re-scoring (codex-review-2 09:03):
            # the frozen forecast; the plan and measured P3 tables at the rev the freeze read.
            # score-p3 refuses to run unless the working bytes, the bytes at that commit and
            # (tables) the ingest manifest all equal the pin.  The forecast's pin is its one
            # metadata-only commit (3a01f1bedde, graph-mag-2 D0: the schema key); verify_trusted
            # also proves through tools/graph_viz/p3_record.py that those bytes minus the key
            # are the bytes frozen at FREEZE_COMMIT (6b3f88e1...).
    "graph/edits/graph-core-p3-frozen.json":
        ("3a01f1bedde", "cc632cc5c168cb996ee009825e79325de9a307fda4170ba3da58d71e768d42fb"),
    "data/feature_enable_p3_frozen_gfx942.csv":
        ("8f4c2e40182", "1b196af47b2c7886d39a9fbf9272b2e2a40937d3f4d1064fd166395ddeb40026"),
    "data/feature_enable_p3_frozen_gfx950.csv":
        ("8f4c2e40182", "8ac957414a88f084bb64d50b1ef9480145f488ff829d8dc29648a4b0c5499a16"),
    "data/feature_enable_p3_measured_gfx942.csv":
        ("8f4c2e40182", "415b1699714a64db834e9005040b2488749eed4a2496e471a0b3dbe10cbd6db1"),
    "data/feature_enable_p3_measured_gfx950.csv":
        ("8f4c2e40182", "e5e9251e4230abe3a203d57f431f52d79b59bb01ea87c21b5b63be4ef533f304"),
}


def verify_trusted(frozen_rel):
    """Fail-closed check of the trusted snapshot; returns (problems, verified pins)."""
    import hashlib
    bad, ok = [], {}
    if frozen_rel not in TRUSTED:
        bad.append(f"{frozen_rel}: not the trusted frozen record (pinned: "
                   f"{sorted(r for r in TRUSTED if r.startswith('graph/'))})")
    man = json.load(open(os.path.join(gc.GRAPH_DIR, "measurements.sources.json")))["sources"]
    for rel, (rev, want) in TRUSTED.items():
        cur = _sha256(os.path.join(gc.PT, rel))
        blob = subprocess.run(["git", "show", f"{rev}:./{rel}"], capture_output=True,
                              cwd=gc.PT)
        hist = hashlib.sha256(blob.stdout).hexdigest() if blob.returncode == 0 else None
        pin = (man.get(rel) or {}).get("sha256") if rel.startswith("data/") else want
        for what, got in (("working file", cur), (f"bytes at {rev}", hist),
                          ("ingest manifest pin", pin)):
            if got != want:
                bad.append(f"{rel}: {what} sha256 {(got or 'missing')[:12]} != trusted "
                           f"{want[:12]}")
        ok[rel] = {"commit": rev, "sha256": want}
    if subprocess.run(["git", "merge-base", "--is-ancestor", FREEZE_COMMIT, "HEAD"],
                      cwd=gc.PT).returncode != 0:
        bad.append(f"freeze commit {FREEZE_COMMIT[:11]} is not an ancestor of HEAD")
    from graph_viz import p3_record      # the one verifier of the record's schema key
    allowed = [p3_record.SCHEMA_COMMIT, FREEZE_COMMIT]
    touched = git("log", "--format=%H", "--", frozen_rel).split() \
        if frozen_rel in TRUSTED else allowed
    if touched != allowed:
        bad.append(f"{frozen_rel} changed after the freeze: commits "
                   f"{[c[:11] for c in touched]} (allowed: the freeze and the metadata-only "
                   f"{p3_record.SCHEMA_COMMIT[:11]})")
    if frozen_rel in TRUSTED:
        frozen = subprocess.run(["git", "show", f"{FREEZE_COMMIT}:./{frozen_rel}"],
                                capture_output=True, cwd=gc.PT).stdout
        try:
            with open(os.path.join(gc.PT, frozen_rel), "rb") as fh:
                if p3_record.frozen_bytes(fh.read()) != frozen:
                    bad.append(f"{frozen_rel}: minus its schema key, not the bytes at "
                               f"{FREEZE_COMMIT[:11]}")
        except ValueError as error:
            bad.append(f"{frozen_rel}: {error}")
    return bad, ok


def cmd_score_p3(a):
    """Score the frozen P3 predictions.  Fails closed: every frozen prediction must join exactly
    one measured row with the same identity (M, N, B, K, file, solution vs the frozen plan),
    finite positive timings and floors, and (S/Q) a valid queue row at the same launched grid;
    otherwise the problem is reported and nothing is scored.  Absent rows are listed, never
    dropped silently; planned-vs-launched grid misses are reported separately and the metrics
    are given for all rows and for the matched-grid subset, with the verdict floor (floor_used)
    and the guard floor (guard_floor) side by side."""
    frel = os.path.relpath(a.frozen, gc.PT)
    untrusted, trusted = verify_trusted(frel)
    if untrusted:
        for x in untrusted:
            print("UNTRUSTED", x)
        print(f"{len(untrusted)} trusted-snapshot failures: nothing scored (fail closed)")
        return 1
    rec = json.load(open(a.frozen))
    frozen_commit = FREEZE_COMMIT[:11]
    problems, tables, digests = [], {}, {}
    for arch in ("gfx942", "gfx950"):
        rel = f"data/feature_enable_p3_measured_{arch}.csv"
        prel = f"data/feature_enable_p3_frozen_{arch}.csv"
        for x in (rel, prel):
            digests[x] = _sha256(os.path.join(gc.PT, x))
        mrows = list(csv.DictReader(open(os.path.join(gc.PT, rel))))
        plan = {r["cell"]: r for r in csv.DictReader(open(os.path.join(gc.PT, prel)))}
        tables[arch] = {}
        for i, r in enumerate(mrows):
            if not r.get("arm"):
                continue
            key = (r["cell"], r["arm"])
            if key in tables[arch]:
                problems.append(f"{rel}:{i + 2}: duplicate row for {arch}:{key}")
            f = plan.get(r["cell"])
            if f is None:
                problems.append(f"{rel}:{i + 2}: cell {r['cell']} not in {prel}")
                continue
            mism = [c for c in ("M", "N", "B", "K", "file", "solution") if f[c] != r[c]]
            if mism:
                problems.append(f"{rel}:{i + 2}: identity differs from {prel} on {mism}")
            tables[arch][key] = (f"{rel}:{i + 2}", r, f)
    plan_grid = {"sk3": "sk_grid", "sk4": "sk4_dyn_grid", "sk4_ws": "sk4_ws_dyn_grid"}
    rows, absent = [], []
    preds = {(p["arch"], p["cell"], p["arm"]): p for p in rec["predictions"]}
    for p in rec["predictions"]:
        arm = "sk4_ws" if p["arm"] == "S/Q" else p["arm"]
        hit = tables.get(p["arch"], {}).get((p["cell"], arm))
        if hit is None:
            absent.append(f"{p['arch']}:{p['cell']}:{p['arm']}")
            continue
        src, r, f = hit
        valid = r["inc_valid"] == "pass" and r["edit_valid"] == "pass"
        for key in ("inc_mean_us", "edit_mean_us"):
            if _pos(r, key) is None:
                problems.append(f"{src}: {key} is not a finite positive time")
        if p["arm"] == "S/Q":
            qsrc, q, _ = tables[p["arch"]].get((p["cell"], "sk4"), (None, None, None))
            q_ok = q is not None and q["edit_final"] == r["edit_final"] and \
                q["edit_valid"] == "pass"
            if not r.get("ws_vs_q_mean"):
                problems.append(f"{src}: S/Q has no ws_vs_q_mean")
                continue
            if _pos(r, "ws_vs_q_floor") is None:
                problems.append(f"{src}: S/Q floor is not finite positive")
            meas = 100 * float(r["ws_vs_q_mean"])
            floor = guard = 100 * float(r["ws_vs_q_floor"] or "nan")
            valid = valid and q_ok
            sq = (preds.get((p["arch"], p["cell"], "sk4")),
                  preds.get((p["arch"], p["cell"], "sk4_ws")))
            coh = {}
            for arm_key in ("pred_structure_only_pct", "pred_anchored_pct"):
                qa, sa = (x.get(arm_key) if x else None for x in sq)
                coh[arm_key] = (None if qa is None or sa is None else
                                100 * ((100 + sa) / (100 + qa) - 1))
            srcs = f"{qsrc} (Q); {src} (S)"
        else:
            for key in ("floor_used", "guard_floor"):
                if _pos(r, key) is None:
                    problems.append(f"{src}: {key} is not finite positive")
            meas = 100 * float(r["meas_delta_mean"])
            floor, guard = 100 * float(r["floor_used"]), 100 * float(r["guard_floor"])
            coh, srcs = {}, src
        planned = str(f.get(plan_grid[arm], ""))
        priced = str(p["graph_path"].get("grid", ""))
        launched = str(r["edit_final"])
        rows.append({**p, "meas_pct": meas, "floor_pct": floor, "guard_floor_pct": guard,
                     "valid": valid, "planned_grid": planned, "priced_grid": priced,
                     "launched_grid": launched, "intent_miss": priced != launched,
                     "verdict": r["ws_vs_q_verdict"] if p["arm"] == "S/Q" else r["verdict"],
                     "coherent_sq_pct": coh or None, "measured_src": srcs})
    if problems:
        for x in problems:
            print("PROBLEM", x)
        print(f"{len(problems)} validation problems: nothing scored (fail closed)")
        return 1
    out = {"label": "problem-purged historical transfer with prior aggregate disclosure "
                    "(the 07:53 steering reported aggregate P3 outcomes and three band "
                    "estimates before this scoring; the predictions were frozen at "
                    f"{frozen_commit} before the measured rows were read, and are unchanged)",
           "frozen_record": frel, "frozen_record_commit": frozen_commit,
           "frozen_model_commit": rec["model_commit"], "input_sha256": digests,
           "trusted_snapshot": {"rule": "working bytes == bytes at the pinned commit == pin "
                                        "(tables also == graph/measurements.sources.json); "
                                        "the frozen record is touched only by the freeze "
                                        "commit and by the metadata-only commit "
                                        "3a01f1bedde, which added its schema key and nothing "
                                        "else (tools/graph_viz/p3_record.py --check: those "
                                        "bytes minus the key == the frozen bytes); enforced "
                                        "before scoring",
                                "pins": trusted},
           "decision_rule": "point-prediction enable iff pred < -1 pp (not a guard enable)",
           "absent": absent,
           "intent_misses": [f"{r['arch']}:{r['cell']}:{r['arm']} priced {r['priced_grid']} "
                             f"launched {r['launched_grid']}" for r in rows if r["intent_miss"]],
           "anchor_note": "anchored predictions use the measured incumbent time A, also for "
                          "S/Q (A, not Q, is the denominator: see coherent_sq)",
           "rows": rows, "by": {}}
    groups = {"all arms": lambda r: r["arm"] != "S/Q", "S/Q": lambda r: r["arm"] == "S/Q",
              "sk3": lambda r: r["arm"] == "sk3", "sk4": lambda r: r["arm"] == "sk4",
              "sk4_ws": lambda r: r["arm"] == "sk4_ws"}
    for g, sel in groups.items():
        for subset, keep in (("all valid", lambda r: True),
                             ("matched grid", lambda r: not r["intent_miss"])):
            rs = [r for r in rows if sel(r) and r["valid"] and keep(r)]
            res = {}
            for floor_key in ("floor_pct", "guard_floor_pct"):
                preds_g = [("graph structure-only", "pred_structure_only_pct"),
                           ("graph anchored", "pred_anchored_pct"),
                           ("P3 session frozen", "p3_session_frozen_pct"), ("zero", None)]
                block = {}
                for lab, key in preds_g:
                    block[lab] = _metrics([((r[key] if key else 0.0), r["meas_pct"],
                                            r[floor_key]) for r in rs])
                if g == "S/Q":
                    for lab, key in (("coherent structure-only", "pred_structure_only_pct"),
                                     ("coherent anchored", "pred_anchored_pct")):
                        block[lab] = _metrics([((r["coherent_sq_pct"] or {}).get(key),
                                                r["meas_pct"], r[floor_key]) for r in rs])
                res[floor_key] = block
            dec = {}
            if g != "S/Q":
                for lab, key in (("structure-only", "pred_structure_only_pct"),
                                 ("anchored", "pred_anchored_pct")):
                    en = [r for r in rs if r[key] is not None and r[key] < -1.0]
                    gain = [r for r in rs if r["meas_pct"] < -r["floor_pct"]]
                    dec[lab] = {"point_enables": len(en),
                                "enabled_and_gain": sum(1 for r in en if r["meas_pct"] <
                                                        -r["floor_pct"]),
                                "enabled_clear_loss": sum(1 for r in en if r["meas_pct"] >
                                                          r["floor_pct"]),
                                "missed_gains": sum(1 for r in gain if r not in en),
                                "measured_gains": len(gain)}
            out["by"][f"{g} / {subset}"] = {"n": len(rs), "metrics": res, "decisions": dec}
    os.makedirs(os.path.dirname(a.out), exist_ok=True)
    with open(a.out, "w") as fh:
        json.dump(out, fh, indent=1)
        fh.write("\n")
    print(out["label"])
    print("absent:", absent, "intent misses:", out["intent_misses"])
    for g, v in out["by"].items():
        print(f"{g:<26} n={v['n']}")
        for fk, block in v["metrics"].items():
            for lab, m in block.items():
                print(f"   [{fk:<15}] {lab:<24} " + " ".join(
                    f"{k}={round(x, 3) if isinstance(x, float) else x}" for k, x in m.items()))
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
