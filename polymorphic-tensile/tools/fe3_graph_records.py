#!/usr/bin/env python3
# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT
"""Usage: python3 polymorphic-tensile/tools/fe3_graph_records.py [--check]

Graph form of feature-enable phase 3 (notes/feature-enable.md section 12): writes
  graph/edits/feature-enable-p3-<name>.json     one record per graph edit
  graph/patterns/feature-enable-p3-<name>.json  "remove X => add/modify Y" recovery patterns
for pt-graph-core to ingest (orchestration/specs/_common.md, "THE GRAPH IS THE
DELIVERABLE" and "every fix lands in TWO forms").

The structure (nodes, edges, citations, closure) is written here; every number is
read from the committed data files, and each per-cell entry names its source row:
  data/feature_enable_p3_frozen_gfx{942,950}.csv      predictions, committed 445f17d9415
                                                       (2026-12-16 05:10 PST, before any timing)
  data/feature_enable_p3_measured_gfx{942,950}.csv    v5 runs through analyze (guard v7, --ids)
  data/feature_enable_p3_fingerprint_{pred,measured}.csv
  data/feature_enable_p3_xcc_gfx942.csv               certified per-XCC counters (fe3_xcc.py v7)
  data/feature_enable_p3_devtime_gfx950.csv           certified device time (fe3_devtime.py v7)
Labels: [V] read from code, [M] measured, [G] graph inference, [H] hypothesis.
--check regenerates in memory and fails if a committed record differs.
"""
import argparse
import csv
import json
import sys
from pathlib import Path

PT = Path(__file__).resolve().parent.parent
DATA = PT / "data"
SCHEMA = "polymorphic-tensile/graph-edit-record/1"
PATTERN_SCHEMA = "polymorphic-tensile/graph-recovery-pattern/1"
#: root-level unit metadata on every record and pattern (codex-review-2 round 66), so the numbers
#: are not mixed with percent-valued schemas
UNITS = {"delta": "fraction of the reference time: -0.1594 means -15.94%. Edit vs incumbent for "
                  "*_delta*; S vs Q for ws_vs_q_* and *S_over_Q*",
         "floor": "fraction, as delta (noise_floor, guard_floor, ws_vs_q_floor)",
         "time": "microseconds: every field ending in _us, including device_delta_us",
         "count": "per_xcc_transfers entries name their own unit (whole tiles or SQ_INSTS_MFMA counts); "
                  "workgroups, inc_workgroups and cap_G count workgroups; items counts work items",
         "size": "M, N, K and B are problem dimensions in elements",
         "text": "percentages written inside text fields carry a % sign"}
FROZEN_AT = "445f17d9415"
CS = "projects/hipblaslt/tensilelite/src/ContractionSolution.cpp"
SK = "projects/hipblaslt/tensilelite/src/StreamK.cpp"
ARCH = {"942": "gfx942", "950": "gfx950"}


def rows(name):
    with open(DATA / name, newline="") as fh:
        return list(csv.DictReader(fh))


def num(v):
    try:
        return round(float(v), 4)
    except (TypeError, ValueError):
        return None


def cell_entries(arms):
    out = []
    for a in ("942", "950"):
        f = f"feature_enable_p3_measured_gfx{a}.csv"
        for r in rows(f):
            if r.get("arm") not in arms or not r.get("meas_delta_mean"):
                continue
            out.append({
                "arch": ARCH[a], "cell": int(r["cell"]), "arm": r["arm"], "stratum": r["stratum"],
                "regime": {"M": int(r["M"]), "N": int(r["N"]), "K": int(r["K"]), "B": int(r["B"]),
                           "tiles": r["tiles"], "iters_per_tile": r["iters"], "role": r["role"]},
                "predicted_delta": [num(r["pred_lo"]), num(r["pred_hi"])],
                "predicted_decision": r["pred_decision"],
                "measured_delta_mean": num(r["meas_delta_mean"]),
                "measured_delta_mincall": num(r["meas_delta_mincall"]),
                "matched_delta": num(r["matched_delta"]),
                # the verdict's floor (incumbent A/A, at least 1%) and the enable guard's
                # (also the edit's own S/S null) differ: keep both
                "noise_floor": num(r["floor_used"]), "guard_floor": num(r["guard_floor"]),
                "verdict": r["verdict"], "guard": r["guard"].split(" (")[0],
                "cell_enable": r["cell_enable"], "identity_binding": r["identity_binding"],
                "ws_vs_q_mean": num(r["ws_vs_q_mean"]), "ws_vs_q_floor": num(r["ws_vs_q_floor"]),
                "ws_vs_q_mincall": num(r["ws_vs_q_mincall"]), "ws_vs_q_matched": num(r["ws_vs_q_matched"]),
                "ws_vs_q_blocks": [num(x) for x in r["ws_vs_q_blocks"].split()],
                "ws_vs_q_verdict": r["ws_vs_q_verdict"].split(" (")[0] or None,
                "source": f"data/{f}: cell={r['cell']},arm={r['arm']}"})
    return out


def fingerprint():
    pred = {r["grid"]: r for r in rows("feature_enable_p3_fingerprint_pred.csv")}
    out = []
    for r in rows("feature_enable_p3_fingerprint_measured.csv"):
        p = pred.get(r["cap"], {})
        out.append({"arch": "gfx942", "case": "synthetic 111 (cell 11's names, M=304 N=1024 K=16384 f8)",
                    "cap_G": int(r["cap"]), "items": 304,
                    "predicted_S_over_Q": num(r["pred_S_over_Q"]),
                    "predicted_stolen_items": p.get("stolen_items"),
                    "measured_S_over_Q_mean": num(r["sk4_ws_vs_sk4_mean"]),
                    "measured_S_over_Q_mincall": num(r["sk4_ws_vs_sk4_mincall"]),
                    "measured_S_over_Q_matched": num(r["sk4_ws_vs_sk4_matched"]),
                    "noise_floor": num(r["sk4_ws_vs_sk4_floor"]),
                    "faster_blocks": r["sk4_ws_vs_sk4_faster_blocks"],
                    "source": f"data/feature_enable_p3_fingerprint_measured.csv: cap={r['cap']}; "
                              f"data/feature_enable_p3_fingerprint_pred.csv: grid={r['cap']}"})
    return out


def xcc():
    by = {}
    for r in rows("feature_enable_p3_xcc_gfx942.csv"):
        by.setdefault((r["frame"], r["cell"], int(r["cap"])), {})[r["arm"]] = \
            [int(r[f"PT_C_X{q}"]) for q in range(8)]
    out = []
    for (frame, cell, cap), arms in sorted(by.items(), key=lambda kv: (kv[0][1], kv[0][2], kv[0][0])):
        if not {"sk4", "sk4_ws"} <= set(arms):
            continue
        total = sum(arms["sk4"])
        unit = total / 304 if cell == "111" else None
        q = [v / (unit or 1) for v in arms["sk4"]]
        s = [v / (unit or 1) for v in arms["sk4_ws"]]
        d = [b - a for a, b in zip(q, s)]
        x = [0.0]
        for v in d[:-1]:
            x.append(x[-1] + v)
        ring = round(sum(v - min(x) for v in x), 2)
        out.append({"frame": frame, "cell": int(cell), "cap_G": cap,
                    "unit": "whole tiles" if unit else "SQ_INSTS_MFMA counts",
                    "Q_per_xcc": [round(v, 2) for v in q], "S_per_xcc": [round(v, 2) for v in s],
                    "net_moved": round(sum(max(0.0, v) for v in d), 2),
                    "ring_steals_if_xcc_q_runs_queue_q": ring,
                    "source": f"data/feature_enable_p3_xcc_gfx942.csv: frame={frame},cap={cap}"})
    return out


def devtime():
    by = {}
    for r in rows("feature_enable_p3_devtime_gfx950.csv"):
        by.setdefault(r["cell"], {}).setdefault(r["arm"], []).append(r)
    out = []
    for cell in sorted(by, key=int):
        inc = by[cell]["inc"]
        dinc = sum(float(r["dev_mean_us"]) for r in inc) / len(inc)
        hinc = sum(float(r["host_us"]) - float(r["dev_mean_us"]) for r in inc) / len(inc)
        for arm in ("sk3", "sk4", "sk4_ws"):
            rs = by[cell][arm]
            dev = sum(float(r["dev_mean_us"]) for r in rs) / len(rs)
            gap = sum(float(r["host_us"]) - float(r["dev_mean_us"]) for r in rs) / len(rs)
            out.append({"arch": "gfx950", "cell": int(cell), "arm": arm, "workgroups": int(rs[0]["wgs"]),
                        "inc_workgroups": int(inc[0]["wgs"]),
                        "device_delta_us": round(dev - dinc, 3), "device_delta": round(dev / dinc - 1, 4),
                        "host_minus_device_us": round(gap, 3), "inc_host_minus_device_us": round(hinc, 3),
                        "source": f"data/feature_enable_p3_devtime_gfx950.csv: cell={cell},arm={arm}"})
    return out


def ws_record():
    cells = cell_entries({"sk4", "sk4_ws"})
    sq = [c for c in cells if c["arm"] == "sk4_ws"]
    return {
        "schema": SCHEMA, "id": "feature-enable-p3-ws-dynamic-rewire", "session": "feature-enable-p3",
        "title": "Work stealing: rewire WorkAssignment to DynamicWorkQueue (+ WorkQueueStealing=1) on the incumbent",
        "overlay_of": "polymorphic-tensile/graph/param-graph.json",
        "generated_by": "polymorphic-tensile/tools/fe3_graph_records.py",
        "edit_ops": [
            {"op": "rewire_edge", "node": "WorkAssignment", "from": "StaticGrid (incumbent) / Hybrid (phase-2 request)",
             "to": "DynamicWorkQueue", "arm": "sk4",
             "why": "[V] the Hybrid -> dynamic derivation is gated by a per-call API node that defaults to OFF; "
                    "DynamicWorkQueue reaches the dynamic launch through the solution alone"},
            {"op": "add_node", "node": "WorkQueueStealing", "value": 1, "arm": "sk4_ws",
             "precondition": "WorkAssignment in {DynamicWorkQueue, Hybrid}"},
        ],
        "nodes": [
            {"id": "WorkAssignment", "kind": "tuning-parameter", "values": ["StaticGrid", "Hybrid", "DynamicWorkQueue"]},
            {"id": "WorkQueueStealing", "kind": "feature/mode", "values": [0, 1]},
            {"id": "streamk_tile_scheduling", "kind": "runtime/internal arg",
             "default": "0 = OFF", "at": "projects/hipblaslt/library/src/amd_detail/rocblaslt/src/include/handle.h:467 "
                                         "(streamk_tile_scheduling_ext = 0); projects/hipblaslt/tensilelite/include/"
                                         "Tensile/ContractionProblem.hpp:272 (m_streamKTileSchedulingMode = 0)"},
            {"id": "effectiveWorkAssignment", "kind": "runtime/internal arg (host-derived)",
             "values": ["StaticGrid", "DynamicWorkQueue"]},
            {"id": "NUM_XCD queues", "kind": "mechanism", "value": 8,
             "at": f"{SK}:155-173 bakedQueueCount; projects/hipblaslt/tensilelite/rocisa/rocisa/include/"
                   "hardware_caps.hpp:621 NumXCD=8 for 9.4.2/9.5.0"},
            {"id": "tail-wave queue imbalance", "kind": "mechanism",
             "definition": "per-XCD queue makespans differ because items/grid leaves uneven final rounds"},
            {"id": "persistent-loop fixed cost", "kind": "mechanism",
             "see": "graph/edits/feature-enable-p3-persistent-fixed-cost.json"},
        ],
        "edges": [
            {"src": "WorkAssignment=Hybrid", "dst": "effectiveWorkAssignment", "kind": "derivation",
             "predicate": "dynamic only if streamk_tile_scheduling != OFF or an sm_count_target is set",
             "at": f"{CS}:6278-6330 streamK5EffectiveDynamic (OFF -> static at 6307-6313)", "status": "existing [V]"},
            {"src": "WorkAssignment=DynamicWorkQueue", "dst": "effectiveWorkAssignment=DynamicWorkQueue",
             "kind": "derivation", "at": f"{CS}:6717-6726 (hasDynamicAssignment() || effectiveDynamic)",
             "status": "existing [V]; the path the edit takes"},
            {"src": "phase-2 assumption 'Hybrid and WQS=1 -> stealing'", "dst": "effectiveWorkAssignment",
             "kind": "derivation", "status": "MISSING in the code: phase 2 modelled an edge that does not exist; "
                                             "every Hybrid+WQS enable launched StaticGrid [V+M]"},
            {"src": "WorkQueueStealing=1", "dst": "tail-wave queue imbalance", "kind": "performance",
             "sign": "-", "magnitude": "S/Q = (rounds with stealing)/(rounds without) - 1, from the per-XCD "
                                       "queue schedule (feature_enable_p3.py queue_makespan)",
             "regime": "only when per-queue tails differ (items not a multiple of the per-queue grid share); "
                       "zero when every queue finishes in the same round",
             "provenance": "derivation, frozen before timing; fingerprint measured", "confidence": "high on the fingerprint"},
            {"src": "WorkAssignment=DynamicWorkQueue", "dst": "persistent-loop fixed cost", "kind": "performance",
             "sign": "+", "magnitude": "see the persistent-fixed-cost record", "status": "added after data [G]"},
            {"src": "WorkAssignment=DynamicWorkQueue", "dst": "tile order / L2 locality", "kind": "performance",
             "sign": "+", "regime": "streaming cells whose incumbent order is L2-friendly (gfx942 cell 22: +12%)",
             "status": "hypothesis [H]"},
        ],
        "forced_closure": [
            "[V] WorkQueueStealing valid only with WorkAssignment in {DynamicWorkQueue, Hybrid}",
            f"[V] allowParallel needs Hybrid ({CS}:8025-8026): DynamicWorkQueue reduces split tiles by tree",
            f"[V] allowSplit = arrivalFixup && splittable ({CS}:8014-8017)",
            f"[V] grid = min(totalItems, residentGrid[, flagSlots]) ({SK}:336-344); residentGrid = "
            f"min(CUs x max(1, occupancy), TENSILE_PERSISTENT_MAX_CUS) ({SK}:423-430)",
            f"[V] dynamic partials workspace = MT0 x MT1 x ComputeDataType bytes x slots ({CS}:8208-8213)",
            "[V] no host change: the logic edit alone launches the dynamic path (launch summary "
            "effective=DynamicWorkQueue, isDynamic=yes, numQueues=8 in every measured sk4/sk4_ws call)",
        ],
        "regime": {"arch": ["gfx942", "gfx950"], "dtype": "per cell (f8, bf16, f16, f32, f64 complex)",
                   "occupancy": "from the solution's CUOccupancy; cell 3 occupancy 3 -> grid 912",
                   "K depth / tiles vs CUs": "strata S0-S4 in the frozen tables"},
        "prediction": {"committed": FROZEN_AT,
                       "files": ["data/feature_enable_p3_frozen_gfx942.csv", "data/feature_enable_p3_frozen_gfx950.csv",
                                 "data/feature_enable_p3_fingerprint_pred.csv"],
                       "graph_path": "WorkAssignment=DynamicWorkQueue -> dynamic decomposition (StreamK.cpp "
                                     "Dynamic::computeSplit, feature_enable_p3.dynamic_split) -> per-XCD queue "
                                     "schedule (queue_makespan) -> phase-2 critical-path terms "
                                     "(feature_enable.predict_entry); WorkQueueStealing=1 -> queue imbalance only",
                       "stealing_increment_prediction": "S/Q = 0 on every production cell (balanced queues); "
                                                        "S/Q < 0 only on the tail-imbalanced fingerprint",
                       "post_data_corrections": [
                           "[G] gfx942 cell 3 occupancy 3: resident grid 912, not 304 (midpoint unchanged at 0)",
                           "[V] SKItersPerWI is the packet base floor(I/F) (projects/hipblaslt/tensilelite/include/Tensile/"
                           "StreamK.hpp:675-678 evenSplitBase)",
                           "[G] c_fix bytes DepthU x (MT0*Abytes + MT1*Bbytes) for mixed-width cells 942:12/15"]},
        "measurement": {"producer": "bench/remote/fe2_run.py fail-closed-v5 (ABBA, 6 blocks), reducer "
                                    "tools/feature_enable_p2.py analyze with --ids compiled identities (reducer v9, "
                                    "one build per run, reproduces the committed tables byte for byte)",
                        "per_cell": cells, "fingerprint": fingerprint(), "per_xcc_transfers": xcc()},
        "verdict": {
            "stealing_runs": "[M] yes: with WorkQueueStealing=1 the certified per-XCC MFMA counts differ from the "
                             "WQS=0 arm by whole tiles. Fingerprint G=14: 13-14 tiles net moved in each of three "
                             "repeats; 19-21 ring steals only if XCC q runs queue q; the placement-free lower bound "
                             "is 7/6/7 (codex-review-2 round 48), and only G=14 gives one. The G=15 count (13-18) "
                             "stays conditional on the logical-to-physical XCC mapping. At cap 304 S == Q per XCC "
                             "on the production cells except 3 and 26, where Q itself is unequal per queue, so "
                             "their S-Q difference is not counted as transfer evidence. The counters come from "
                             "separate profiled launches: they show that stealing runs on this kernel and cap, "
                             "not that it ran in each timed block",
            "stealing_helps_production": sq_score_text(sq),
            "stealing_helps_tail_imbalance": "[M] yes on the fingerprint: S/Q -15.9% (G=14) and -31.6% (G=15) vs "
                                             "predicted -15.8% / -31.6%; 0 at G=16 as predicted",
            "enables": "[M] no DynamicWorkQueue arm is enabled on any production cell; the static Stream-K edit "
                       "(sk3) is (graph/edits/feature-enable-p3-sk3-static-streamk.json)"},
        "evidence": ["notes/feature-enable.md section 12", "data/feature_enable_p3_measured_gfx942.csv",
                     "data/feature_enable_p3_measured_gfx950.csv", "data/feature_enable_p3_fingerprint_measured.csv",
                     "data/feature_enable_p3_xcc_gfx942.csv"],
    }


def sk3_record():
    cells = cell_entries({"sk3"})
    return {
        "schema": SCHEMA, "id": "feature-enable-p3-sk3-static-streamk", "session": "feature-enable-p3",
        "title": "Static Stream-K on the incumbent: TileProcessingStrategy None -> StreamK, WorkAssignment StaticGrid",
        "overlay_of": "polymorphic-tensile/graph/param-graph.json",
        "generated_by": "polymorphic-tensile/tools/fe3_graph_records.py",
        "edit_ops": [{"op": "rewire_edge", "node": "TileProcessingStrategy", "from": "None (data-parallel)",
                      "to": "StreamK", "keep": {"WorkAssignment": "StaticGrid", "GlobalSplitU": "0 (forced)"}}],
        "nodes": [{"id": "TileProcessingStrategy", "kind": "tuning-parameter"},
                  {"id": "GlobalSplitU", "kind": "tuning-parameter",
                   "note": "auto-GSU incumbents (stratum S4) lose their own K split under the edit"}],
        "edges": [{"src": "TileProcessingStrategy=StreamK", "dst": "K-split fill of idle CUs", "kind": "performance",
                   "sign": "-", "regime": "tiles < CUs with deep K (stratum S1)",
                   "provenance": "phase-2 critical-path model, frozen"},
                  {"src": "TileProcessingStrategy=StreamK", "dst": "GlobalSplitU", "kind": "substitution",
                   "duty": "split K across workgroups", "regime": "S4 (auto-GSU incumbents)",
                   "note": "Stream-K supplies the K-split duty that GSU supplied, at the cost of partial-tile fixup"}],
        "regime": {"arch": ["gfx942", "gfx950"]},
        "prediction": {"committed": FROZEN_AT, "note": "sk3 keeps its phase-2 frozen prediction",
                       "files": ["data/feature_enable_p3_frozen_gfx942.csv", "data/feature_enable_p3_frozen_gfx950.csv"]},
        "measurement": {"per_cell": cells},
        "verdict": {"enabled": sorted(f"{c['arch']}:{c['cell']}" for c in cells if c["guard"] == "enable"),
                    "note": "[M] enable = faster than both nulls on mean, min-call, every block and the matched "
                            "position estimate; gfx942 cell 6 (-7.5%) misses in one block, so it is kept"},
        "evidence": ["notes/feature-enable.md section 12", "data/feature_enable_p3_measured_gfx942.csv",
                     "data/feature_enable_p3_measured_gfx950.csv"],
    }


def fixed_cost_record():
    s0 = [c for c in cell_entries({"sk3", "sk4", "sk4_ws"}) if c["stratum"].startswith("S0")]
    return {
        "schema": SCHEMA, "id": "feature-enable-p3-persistent-fixed-cost", "session": "feature-enable-p3",
        "title": "Add the missing performance edges from the persistent Stream-K path to a per-launch fixed cost "
                 "(the 'inert' S0 controls are not free)",
        "overlay_of": "polymorphic-tensile/graph/param-graph.json",
        "generated_by": "polymorphic-tensile/tools/fe3_graph_records.py",
        "edit_ops": [{"op": "add_node", "node": "persistent-loop fixed cost", "kind": "mechanism"},
                     {"op": "add_edge", "src": "TileProcessingStrategy=StreamK", "dst": "persistent-loop fixed cost"},
                     {"op": "add_edge", "src": "WorkAssignment=DynamicWorkQueue", "dst": "persistent-loop fixed cost"},
                     {"op": "add_edge", "src": "WorkQueueStealing=1", "dst": "persistent-loop fixed cost"}],
        "nodes": [{"id": "persistent-loop fixed cost", "kind": "mechanism",
                   "definition": "work a persistent Stream-K workgroup does that a data-parallel one does not, "
                                 "even when the decomposition is the same (S0: the host degrades to data-parallel "
                                 "tiles or grid == tiles): the persistent-loop prologue and epilogue, the queue "
                                 "pops (atomics) and, with stealing, the neighbour-queue probes",
                   "static_evidence": "[V] gfx950 assembly of the S0 kernels: the Stream-K prologue has +16 "
                                      "branches and +1 s_barrier; the epilogue has +202 instructions and +3 barriers"}],
        "edges": [{"src": "TileProcessingStrategy=StreamK", "dst": "persistent-loop fixed cost", "kind": "performance",
                   "sign": "+", "magnitude": "per-launch device time, measured below", "status": "added [G post-data]"},
                  {"src": "WorkAssignment=DynamicWorkQueue", "dst": "persistent-loop fixed cost", "kind": "performance",
                   "sign": "+", "magnitude": "larger than static: atomic queue pops, ~U+G per launch [H]"},
                  {"src": "WorkQueueStealing=1", "dst": "persistent-loop fixed cost", "kind": "performance",
                   "sign": "+", "magnitude": "larger again: neighbour probes when a queue drains, ~U+2G [H]"}],
        "regime": {"strata": "S0 (inert: same decomposition as the incumbent)", "arch": ["gfx942", "gfx950"],
                   "visible_when": "the kernel is short (8-20 us): +0.2 to +1.9 us is 2-17%"},
        "prediction": {"committed": FROZEN_AT, "frozen_value": "0 (inert) for every S0 cell",
                       "status": "FALSIFIED on gfx942 cell 3 (sk4, sk4_ws) and gfx950 cells 2, 5, 9, 10 (sk3), "
                                 "2, 5, 8, 9, 10 (sk4, sk4_ws)",
                       "graph_correction": "inert means 'same decomposition', not 'zero cost'; the S0 delta is the "
                                           "fixed-cost node's magnitude, ordered sk3 < sk4 < sk4_ws",
                       "held_out_prediction": "[G] for a new S0 cell the edit costs device time in the order "
                                              "sk3 < sk4 < sk4_ws, of order 0.2-2 us per launch on gfx950 "
                                              "(more with more tiles per workgroup), never a gain"},
        "measurement": {"per_cell_host_timing": s0, "device_time_gfx950": devtime(),
                        "finding": "[M] on the five gfx950 S0 cells the edited GEMM's own device time rises by "
                                   "+0.16 to +3.61 us (sk3 < sk4 < sk4_ws in every cell) while the profiled "
                                   "host-minus-device gap changes by only -0.075 to +0.026 us: small, not constant "
                                   "(codex-review-2 round 64). Outside S0 an added or removed PostGSU kernel moves "
                                   "that gap by +4.71 (cell 11 sk3) or -4.71 to -5.22 us (cells 25, 26, 28, 30). "
                                   "Profiled gaps are not subtracted from the separate unprofiled timing panel"},
        "verdict": "[M] the cost lives inside the edited kernel; ordered sk3 < sk4 < sk4_ws on every gfx950 S0 cell",
        "evidence": ["notes/feature-enable.md section 12", "data/feature_enable_p3_devtime_gfx950.csv",
                     "data/feature_enable_p3_measured_gfx950.csv"],
    }


def cell38_record():
    return {
        "schema": SCHEMA, "id": "feature-enable-p3-cell38-dtv-swizzle", "session": "feature-enable-p3",
        "title": "Codegen edge: classic swizzled A (DirectToVgprA) needs the MI factor in the GSU=0 K step and the "
                 "Stream-K start offset",
        "overlay_of": "polymorphic-tensile/graph/param-graph.json",
        "generated_by": "polymorphic-tensile/tools/fe3_graph_records.py",
        "edit_ops": [{"op": "add_edge", "src": "DirectToVgprA & swizzled A (classic MI-block layout)",
                      "dst": "GlobalReadIncrement A (GSU=0) and Stream-K partial-tile start", "kind": "codegen",
                      "fix": "7b38f497b2a"}],
        "nodes": [{"id": "DirectToVgprA", "kind": "tuning-parameter"},
                  {"id": "SwizzleTensorA (host pre-shuffle)", "kind": "runtime/internal arg",
                   "at": "projects/hipblaslt/clients/common/include/testing_matmul.hpp:440-468 (whole 16-row MI block "
                         "per K window)"}],
        "edges": [{"src": "DirectToVgprA & swizzled A", "dst": "A K-step bytes", "kind": "codegen",
                   "rule": "K step and start scale by the MI block (16 rows) like the GSU>1 path does",
                   "at": "projects/hipblaslt/tensilelite/tensilelite/Components/GSU.py GSUOff.graIncrements; "
                         "Components/StreamK.py _preShuffleRows",
                   "status": "was MISSING for GSU=0 and Stream-K starts; added by 7b38f497b2a [V]"}],
        "regime": {"arch": "gfx942", "cell": 38, "dtype": "bf16", "condition": "more than one K iteration per tile (K > DepthU = 256) breaks the A advance; "
                                                                    "the start offset matters once tiles split (K = 65536)"},
        "prediction": {"basis": "[V] CPU codegen tests in 7b38f497b2a (test_r7_gsu_reduce_char.py, "
                                "test_r9_preshuffled_char.py) before the GPU sweep",
                       "value": "after the fix the Stream-K arms match the incumbent's offsets: --verify_strict "
                                "passes at every K, norm equal to the incumbent's"},
        "measurement": {"before_fix": "[M] all three SK arms FAIL --verify_strict at K = 512 / 1024 / 65536 (norm "
                                      "0.71339 / 0.918258 / 1.00372) and pass at K = 256 (one K iteration). At 512 "
                                      "and 1024 no tile is split (skTiles = 0, 116 items for 116 tiles): the wrong "
                                      "per-iteration A advance alone fails them",
                        "after_fix": "[M] every arm passes at every K with the incumbent's norm: 6.20859e-07 / "
                                     "1.55083e-06 / 8.42918e-07 / 0.00019338 at K = 256 / 512 / 1024 / 65536",
                        "data": "untracked K sweep logs (cell38/k38pre, k38post) with matching compiled identity "
                                "tables; independently rebound by codex-review-2 rounds 53/54"},
        "verdict": "correctness defect independent of stealing; fixed",
        "evidence": ["notes/feature-enable.md section 12", "commit 7b38f497b2a"],
    }


def sq_score(sq):
    """The reducer's S/Q verdicts (feature_enable_p2.py cmd_analyze, ws_vs_q_verdict): wins and
    losses need mean, min-call, every block and the matched estimate beyond the floor; "as
    predicted" is decided by the mean alone; anything else is unresolved."""
    def kind(prefix):
        return [c for c in sq if (c["ws_vs_q_verdict"] or "").startswith(prefix)]
    score = {"wins": kind("S faster"), "losses": kind("S slower"),
             "as_predicted": kind("as predicted"), "unresolved": kind("unresolved")}
    if sum(map(len, score.values())) != len(sq):
        raise SystemExit("an S/Q verdict is outside win / loss / as predicted / unresolved")
    return score


def outside(c):
    """The S/Q metrics of a cell that leave its floor, as text (empty when none do)."""
    f = c["ws_vs_q_floor"]
    out = [f"{k} {c['ws_vs_q_' + k] * 100:+.2f}%" for k in ("mean", "mincall", "matched")
           if c["ws_vs_q_" + k] is not None and abs(c["ws_vs_q_" + k]) > f]
    blocks = [f"{b * 100:+.2f}%" for b in c["ws_vs_q_blocks"] if abs(b) > f]
    if blocks:
        out.append(f"{len(blocks)} of {len(c['ws_vs_q_blocks'])} blocks ({' '.join(blocks)})")
    return ", ".join(out)


def described(c):
    return f"{c['arch']} cell {c['cell']}: {outside(c)} against a {c['ws_vs_q_floor'] * 100:.2f}% floor"


def sq_score_text(sq):
    s = sq_score(sq)
    mixed = [c for c in s["as_predicted"] if outside(c)]
    return (f"[M] no. Of {len(sq)} S/Q pairs: {len(s['wins'])} wins; {len(s['losses'])} losses on every "
            f"metric ({', '.join(c['arch'] + ':' + str(c['cell']) for c in s['losses'])}); "
            f"{len(s['as_predicted'])} as predicted by the mean (|S/Q| mean within the floor, the "
            f"reducer's rule), of which {len(mixed)} still have other metrics outside the floor ("
            + "; ".join(described(c) for c in mixed)
            + f"); {len(s['unresolved'])} unresolved (" + "; ".join(
                described(c) + ", the other metrics inside" for c in s["unresolved"]) + ")")


def production_sq():
    sq = [c for c in cell_entries({"sk4_ws"}) if c["ws_vs_q_verdict"]]
    s = sq_score(sq)
    def ids(cs):
        return [f"{c['arch']}:{c['cell']}" for c in cs]
    mixed = [c for c in s["as_predicted"] if outside(c)]
    return {"cells": len(sq), "wins": len(s["wins"]), "losses_on_every_metric": ids(s["losses"]),
            "rest": "within the floor or unresolved",
            "as_predicted_by_mean": len(s["as_predicted"]),
            "as_predicted_with_other_metrics_outside": ids(mixed),
            "unresolved": ids(s["unresolved"])}


def patterns():
    ws = {
        "schema": PATTERN_SCHEMA, "id": "feature-enable-p3-ws-enable", "session": "feature-enable-p3",
        "native_pattern": "graph-core-streamk-ws", "source_commit": "db6dd744142",
        "rule": "remove the Hybrid-gated dynamic request (WorkAssignment=Hybrid, which needs a per-call mode that "
                "defaults OFF) => set WorkAssignment=DynamicWorkQueue (+ WorkQueueStealing=1)",
        "recovers": "the dynamic queue launch, and with stealing the tail-wave queue balance",
        "regime_conditions": ["per-XCD queue tails differ (items vs grid leaves uneven final rounds)",
                              "the kernel is long enough that the persistent fixed cost is small"],
        "measured_recovery": {"fingerprint_S_over_Q": {str(f["cap_G"]): f["measured_S_over_Q_mean"]
                                                        for f in fingerprint()},
                              "production_S_over_Q": production_sq()},
        "costs": ["persistent-loop fixed cost: gfx950 S0 device time +0.7 to +3.6 us per launch (sk4/sk4_ws)",
                  "loss of the incumbent's tile order on streaming cells [H] (gfx942 cell 22: +12%)",
                  "no extra workspace on whole-tile launches; dynamic partials when tiles split"],
        "edit_record": "graph/edits/feature-enable-p3-ws-dynamic-rewire.json",
        "predicted_before_measurement": FROZEN_AT,
    }
    c38 = {
        "schema": PATTERN_SCHEMA, "id": "feature-enable-p3-cell38-dtv-swizzle", "session": "feature-enable-p3",
        "native_pattern": "graph-core-cell38-dtv-swizzle", "source_commit": "db6dd744142",
        "rule": "set GSU=0 (every persistent or Stream-K kernel) on a DirectToVgprA kernel with classic swizzled A "
                "=> scale the A K-step, and the Stream-K start offset, by the MI block factor",
        "recovers": "correct results (the GSU>1 path already had the factor)",
        "regime_conditions": ["DirectToVgprA=1", "host pre-shuffled (swizzled) A, classic MI-block layout",
                              "more than one K iteration per tile (the advance); tiles split across workgroups "
                              "(the start offset)"],
        "measured_recovery": "norm 0.71339 / 0.918258 / 1.00372 (FAIL) -> the incumbent's norm at K = 512 / 1024 / "
                             "65536 (all three SK arms)",
        "costs": ["none measured: two immediates change"],
        "edit_record": "graph/edits/feature-enable-p3-cell38-dtv-swizzle.json",
        "handoff": "handoff/feature-enable-p3-cell38-dtv-swizzle.md",
    }
    return {"feature-enable-p3-ws-enable": ws, "feature-enable-p3-cell38-dtv-swizzle": c38}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    out = {PT / "graph" / "edits" / f"{r['id']}.json": r
           for r in (ws_record(), sk3_record(), fixed_cost_record(), cell38_record())}
    out.update({PT / "graph" / "patterns" / f"{k}.json": v for k, v in patterns().items()})
    bad = 0
    for path, rec in out.items():
        rec = {**{k: rec[k] for k in ("schema", "id")}, "units": UNITS,
               **{k: v for k, v in rec.items() if k not in ("schema", "id")}}
        text = json.dumps(rec, indent=1, sort_keys=False) + "\n"
        if a.check:
            if not path.exists() or path.read_text() != text:
                print(f"STALE {path.relative_to(PT)}")
                bad += 1
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
        print(f"wrote {path.relative_to(PT)}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
