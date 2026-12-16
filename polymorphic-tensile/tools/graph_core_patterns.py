#!/usr/bin/env python3
# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT
"""Usage: graph_core_patterns.py [--meas graph/measurements.csv] [--out graph/patterns]

Write the graph-core recovery patterns (schema polymorphic-tensile/graph-v2-pattern/1), one
JSON per fix: trigger edit -> compensation edit(s), the node and edge ids they touch, expected
recovery (sign, magnitude form, regime), costs, handoff status and the measured same-run
evidence recomputed from graph/measurements.csv (valid, non-excluded rows; trigger and
compensation joined on problem, pin and source file).

The lookup (graph_core.pattern_lookup) prices a pattern on a new cell with the graph's own
prediction; the measured evidence stored here is reported next to that price and is NEVER used
to rank, so a pattern can be proposed for a held-out case.  Patterns written by other sessions
in their own schemas stay in graph/patterns/ as catalogue entries and are cited in
`derived_from`.
"""
import argparse
import collections
import csv
import json
import os
import re
import statistics
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import graph_core as gc  # noqa: E402

SCHEMA = gc.PATTERN_SCHEMA
FILE_RE = re.compile(r"([A-Za-z0-9_.\-/]+\.(?:csv|json|md))")

USO1, USO2 = "add_node(USO,mode=1)", "add_node(USO,mode=2)"
PATTERNS = [
    {
        "id": "graph-core-uso1-col-rewire",
        "label": "Row-wise USO (stagger off) -> column-only USO (stagger kept on the M axis)",
        "trigger": {"edit": USO1, "node_ids": ["USO", "StaggerU"],
                    "edge_ids": ["clamp:USO1->StaggerU", "clamp:USO1->StaggerUMapping",
                                 "clamp:USO1->strideShift"],
                    "removes_duty": "K_START_SPREAD -> CHANNEL_DIVERSITY"},
        "requirement": ["col"],
        "compensation": {"edit": USO2, "replaces_trigger": True,
                         "node_ids": ["USO", "StaggerUMapping", "StaggerU"],
                         "edge_ids": ["clamp:USO2->StaggerUMapping",
                                      "sub:StaggerUMapping(free0)~StaggerU", "breaks:row",
                                      "perf:StaggerU->K_START_SPREAD",
                                      "perf:StaggerUMapping->SHARED_OPERAND_REUSE"]},
        "needs": [],
        "expected_recovery": {
            "sign": "- (faster than the trigger) where the M-axis stagger restores channel "
                    "diversity; + where resident M tiles that share a B panel start at "
                    "different K offsets (SHARED_OPERAND_REUSE)",
            "magnitude": "graph path: CHANNEL_CAMPING(D_g with stagger on M) - CHANNEL_CAMPING"
                         "(D_g, stagger off) + SHARED_OPERAND_REUSE(reuse_excess of B)",
            "regime": {"memory_bound": "rho > rho0", "tiles0": ">= 2",
                       "requirement": "column uniformity only (rows may differ)"}},
        "costs": {"device_instructions_added": 0, "workspace_bytes": 0, "extra_launches": 0,
                  "numerics": "column-only uniform summation order: identical input columns "
                              "give identical output columns; identical rows need not"},
        "evidence": [("uso_col_uso1", "uso_col_col", "pt/uso-column-mode heuristic run"),
                     ("uso1", "uso2_col", "pt/uso-fp8-r2 column-mode run"),
                     ("ucp_ON", "ucp_COL", "pt/uso-col-parity in-process run")],
        "handoff": {"status": "in polymorphic-tensile, not in develop",
                    "commits": ["2f5fb23f55e"], "patch_series": None, "note": None,
                    "gaps": ["no handoff patch series", "no handoff note"]},
        "derived_from": ["2f5fb23f55e (hipblaslt: column-only uniform summation order mode)"],
    },
    {
        "id": "graph-core-uso1-panelpitch",
        "label": "Row-wise USO -> PanelPitchA (per-panel pitch pad of prepacked weights)",
        "trigger": {"edit": USO1, "node_ids": ["USO", "StaggerU"],
                    "edge_ids": ["clamp:USO1->StaggerU"],
                    "removes_duty": "K_START_SPREAD -> CHANNEL_DIVERSITY"},
        "requirement": ["any"],
        "compensation": {"edit": "add_node(PanelPitchA)", "replaces_trigger": False,
                         "node_ids": ["PanelPitchA", "PREPACKED_WEIGHTS", "TILE_PHASE_SPREAD"],
                         "edge_ids": ["sub:PanelPitchA~StaggerU",
                                      "req:PanelPitchA->PREPACKED_WEIGHTS"]},
        "needs": ["PREPACKED_WEIGHTS"],
        "expected_recovery": {
            "sign": "- (recovers the stagger loss) where tiles along M supply the phases",
            "magnitude": "graph path: TILE_PHASE_SPREAD (S_panel = min(C, tiles0, P/pad)) -> "
                         "CHANNEL_DIVERSITY -> CHANNEL_CAMPING; no per-call cost when prepacked",
            "regime": {"memory_bound": "rho > rho0", "tiles0": ">= 2",
                       "contract": "weights packed once (PREPACKED_WEIGHTS)"}},
        "costs": {"contract": "PREPACKED_WEIGHTS",
                  "per_call_pack": "PROXY only: +60.6..+185.3% vs stagger on was measured for "
                                   "StripA + per-call pack (+A), not PanelPitchA "
                                   "(notes/codex-remap-r2.md:648-662); rejected",
                  "workspace_bytes": 0, "extra_launches": 0,
                  "numerics": "unchanged summation order (USO=1 kept)"},
        "evidence": [("remap_strip_off", "remap_strip_panel", "codex-remap strip round"),
                     ("remap_r2_off", "remap_r2_panel", "codex-remap r2 round"),
                     ("remap_r1_off", "remap_r1_panel", "codex-remap r1 primary sample")],
        "handoff": {"status": "private prepacked prototype (codex-remap)", "commits": [],
                    "patch_series": None, "note": None,
                    "gaps": ["no commits in hipBLASLt", "no handoff note",
                             "needs a prepacked-weights API contract"]},
        "derived_from": ["notes/codex-remap-r2.md"],
    },
    {
        "id": "graph-core-uso1-strip",
        "label": "Row-wise USO -> StripA (strip-major prepacked A)",
        "trigger": {"edit": USO1, "node_ids": ["USO", "StaggerU"],
                    "edge_ids": ["clamp:USO1->StaggerU"],
                    "removes_duty": "K_START_SPREAD -> CHANNEL_DIVERSITY"},
        "requirement": ["any"],
        "compensation": {"edit": "add_node(StripA)", "replaces_trigger": False,
                         "node_ids": ["StripA", "PREPACKED_WEIGHTS", "TILE_PHASE_SPREAD"],
                         "edge_ids": ["sub:StripA~StaggerU", "req:StripA->PREPACKED_WEIGHTS"]},
        "needs": ["PREPACKED_WEIGHTS"],
        "expected_recovery": {
            "sign": "- where tiles along M supply the phases (same duty as PanelPitchA)",
            "magnitude": "graph path: TILE_PHASE_SPREAD -> CHANNEL_DIVERSITY -> CHANNEL_CAMPING",
            "regime": {"memory_bound": "rho > rho0", "tiles0": ">= 2",
                       "contract": "weights packed once (PREPACKED_WEIGHTS)"}},
        "costs": {"contract": "PREPACKED_WEIGHTS",
                  "per_call_pack": "+60.6..+185.3% vs stagger on (rejected)",
                  "workspace_bytes": 0, "extra_launches": 0,
                  "numerics": "unchanged summation order (USO=1 kept)"},
        "evidence": [("remap_strip_off", "remap_strip_strip", "codex-remap strip round")],
        "handoff": {"status": "private prepacked prototype (codex-remap)", "commits": [],
                    "patch_series": None, "note": None,
                    "gaps": ["no commits in hipBLASLt", "no handoff note",
                             "needs a prepacked-weights API contract"]},
        "derived_from": ["notes/codex-remap-r2.md (strip round)"],
    },
    {
        "id": "graph-core-uso1-split",
        "label": "Row-wise USO -> deterministic K split (option B: SummationSplit, GA=2)",
        "trigger": {"edit": USO1, "node_ids": ["USO", "StaggerU"],
                    "edge_ids": ["clamp:USO1->StaggerU"],
                    "removes_duty": "K_START_SPREAD -> CHANNEL_DIVERSITY"},
        "requirement": ["any"],
        "compensation": {"edit": "add_node(SummationSplit,g={g},GSUC=0,GA=2)",
                         "params": {"g": [2, 4, 8, 16]}, "replaces_trigger": False,
                         "node_ids": ["SummationSplit", "WORKSPACE", "REDUCTION_TRAFFIC",
                                      "EXTRA_LAUNCH"],
                         "edge_ids": ["sub:SummationSplit~StaggerU",
                                      "req:SummationSplit->WORKSPACE",
                                      "perf:SummationSplit->REDUCTION_TRAFFIC",
                                      "perf:SummationSplit->EXTRA_LAUNCH",
                                      "perf:SummationSplit->SPLIT_OVERHEAD"]},
        "needs": ["WORKSPACE"],
        "expected_recovery": {
            "sign": "- for small g on skinny memory-bound shapes; + once the partials traffic "
                    "and the extra launch exceed the camping gain",
            "magnitude": "graph path: split starts -> K_START_SPREAD (S_split) -> "
                         "CHANNEL_CAMPING (gain), plus the positive costs REDUCTION_TRAFFIC"
                         "(2 g M N acc_bpe / BW) + EXTRA_LAUNCH + SPLIT_OVERHEAD (log_cost)",
            "regime": {"memory_bound": "rho > rho0", "tokens": "small N (decode)",
                       "contract": "WORKSPACE for g partial tiles"}},
        "costs": {"workspace_bytes": "g x M x N x 4", "extra_launches": 1,
                  "numerics": "fixed reduction order (deterministic run to run)"},
        "evidence": [("optb_run_uso1", "optb_b4", "option-B run (g=4)"),
                     ("optb_run_uso1", "optb_b8", "option-B run (g=8)"),
                     ("optb_run_uso1", "optb_b16", "option-B run (g=16)"),
                     ("optb_run_uso1", "optb_b8rt", "option-B run (runtime g=8)"),
                     ("optb_run_uso1", "optb_b4c", "option-B run (g=4, GSUC=1)")],
        "handoff": {"status": "measured on gfx1201 (pt/uso-column-mode option B)", "commits": [],
                    "patch_series": None, "note": None,
                    "gaps": ["no handoff note", "no parity statement vs SU on"]},
        "derived_from": ["bench/gfx1201/results/uso_col_optb_ab_summary_gfx1201.csv",
                         "bench/gfx1201/results/uso_col_optb4c_ab_summary_gfx1201.csv"],
    },
    {
        "id": "graph-core-col-band-cap",
        "label": "Column-only USO -> cap StaggerU to the WGM band (native adapter of col-band-cap)",
        "trigger": {"edit": USO2, "node_ids": ["USO", "StaggerUMapping"],
                    "edge_ids": ["clamp:USO2->StaggerUMapping"],
                    "side_effect": "the M-tile driver turns the shipped K starts (2 on the 10555 "
                                   "pins) into up to SU_eff (32) per shared B panel"},
        "requirement": ["col"],
        "compensation": {"edit": "set(StaggerU={b})", "params": {"b": [2, 4, 8, 16]},
                         "replaces_trigger": False,
                         "node_ids": ["StaggerU", "SHARED_OPERAND_REUSE", "CHANNEL_CAMPING"],
                         "edge_ids": ["perf:StaggerU->K_START_SPREAD",
                                      "perf:StaggerUMapping->SHARED_OPERAND_REUSE",
                                      "perf:SHARED_OPERAND_REUSE->TIME",
                                      "perf:CHANNEL_CAMPING->TIME"]},
        "needs": [],
        "applicability": {"single_problem": True, "GSU_eq": 1, "TPS_ne": "SK",
                          "note": "structural: any single-problem USO=2 launch; the graph "
                                  "picks b by its own price"},
        "handoff_guard": {
            "patch": "c2208e89851 (host), 63e38335903 (test) on pt/handoff-col-band-cap "
                     "(tip 6a55be3ebd7, handoff/col-band-cap.md)",
            "word": "02200001 -> 02020001 (StaggerU 32 -> 2)",
            "edit": "set(StaggerU=2)",
            "predicates": {"arch_in": ["gfx1201"], "dtype_in": ["f16"], "dtypeB_same": True,
                           "trans_eq": ["T", "N"], "N_in": [512], "batch_eq": 1, "GSU_eq": 1,
                           "MT_eq": [128, 256], "DU_eq": 32, "WGM_eq": 8,
                           "SU_eq": 32, "shift_eq": 2, "mapping_in": [1],
                           "single_problem": True, "fusedA2A_ne": True,
                           "persistent_ne": True,   # useTwoTileColumnBand rejects persistent
                           "MK_in": [[14336, 4096], [8192, 8192], [28672, 8192]]},
            "unverified": ["solution UID 366143595390346780 (the cell carries an index only)",
                           "beta zero", "no bias / fused epilogue", "dense leading dimensions",
                           "default controls (no explicit StaggerU / mapping overrides)"],
            "note": "exact UID 366143595390346780 (index 10555), dense half TN, beta zero, "
                    "default controls, no fused epilogue; the cell carries no UID, so the "
                    "guard is checked as MT 128x256 + the three qualified (M, K) pins"},
        "expected_recovery": {
            "sign": "- where the reuse excess of the uncapped column stagger exceeds the "
                    "channel diversity it buys; 0 where b >= SU_eff",
            "magnitude": "graph path: fewer distinct K starts per shared B panel "
                         "(reuse_excess down, kappa_reuse) against fewer channel phases "
                         "(D_g down, kappa_camp); b chosen by the graph's own prediction",
            "regime": {"requirement": "column uniformity",
                       "occupancy": "resident window holds several M tiles per B panel"}},
        "costs": {"device_instructions_added": 0, "workspace_bytes": 0, "extra_launches": 0,
                  "host": "+672 B .text (handoff/col-band-cap.md)",
                  "numerics": "column-only uniform; a different summation order from the "
                              "uncapped column mode"},
        "evidence": [("ccp_CA", "ccp_band_FA", "codex-col-parity band arm F/A against C/A "
                      "(separate panels: NOT a paired F/C)", None)],
        "limits": ["no paired F/C measurement (handoff/col-band-cap.md): the F/A and C/A "
                   "panels are separate",
                   "stress pins, not heuristic coverage: do not extrapolate to q512, FP8 or "
                   "10132 (handoff/col-band-cap.md)",
                   "the window model cannot price this cap on the fp8 E1/COL cells nor fit "
                   "both 10555 K8192 F/C intervals with one nonnegative kappa_reuse "
                   "(Codex 08:17; notes/graph-core.md section 7)"],
        "handoff": {"status": "review candidate on a handoff branch, not in develop",
                    "commits": ["c2208e89851", "63e38335903", "6a55be3ebd7"],
                    "patch_series": ["pt/handoff-col-band-cap"],
                    "note": ["handoff/col-band-cap.md"],
                    "conflicts": "423a131c1c6 and 6a55be3ebd7 (common base 85cccfff5a5) "
                                 "conflict at ContractionSolution.cpp:1607 in either order; "
                                 "on the overlapping qualified pins (M8192 K8192, M28672 "
                                 "K8192) both give the same final word: one action, not two "
                                 "gains (codex-review-2 08:25)",
                    "gaps": ["needs USO=2 (graph-core-uso1-col-rewire) first",
                             "M14336 K4096 is a band-cap input but not in the measured E1 "
                             "panel; M4096 K4096 the reverse"]},
        "derived_from": ["graph/patterns/col-band-cap.json (recovery-pattern/1)"],
    },
    {
        "id": "graph-core-uso2-keep-start-count",
        "label": "Column-only USO -> keep the shipped K start count (E1g, native adapter)",
        "trigger": {"edit": USO2, "node_ids": ["USO", "StaggerUMapping"],
                    "edge_ids": ["clamp:USO2->StaggerUMapping"],
                    "side_effect": "K_START_SPREAD moves from min(SU_eff, tiles1) to "
                                   "min(SU_eff, tiles0)"},
        "requirement": ["col"],
        "compensation": {"edit": "set(StaggerU=$E1_SU)", "replaces_trigger": False,
                         "node_ids": ["StaggerU", "K_START_SPREAD", "SHARED_OPERAND_REUSE"],
                         "edge_ids": ["perf:StaggerU->K_START_SPREAD",
                                      "perf:SHARED_OPERAND_REUSE->TIME",
                                      "perf:CHANNEL_CAMPING->TIME"]},
        "needs": [],
        "applicability": {"single_problem": True, "batch_eq": 1, "GSU_eq": 1, "TPS_ne": "SK",
                          "K_mod_DU_eq": 0,
                          "note": "E1 guard S_ship >= 2 and ceil_pow2(S_ship) < S_col is "
                                  "graph_core.e1_start_count (binds $E1_SU, fails closed); one "
                                  "summation index and no fused A2A are not visible in a cell "
                                  "(assumed)"},
        "handoff_guard": {
            "patch": "pt/handoff-uso2-start-count at 423a131c1c6 "
                     "(handoff/uso2-start-count.md; grouped fix/test 125838c1b7b, af099456dec; "
                     "earlier 29e8fa4d23b, f827c2749b4); E1g single-problem limit de541ef3806",
            "predicates": {"single_problem": True, "batch_eq": 1, "GSU_eq": 1,
                           "TPS_ne": "SK", "K_mod_DU_eq": 0, "mapping_in": [1], "SU_gt": 1,
                           "fusedA2A_ne": True, "persistent_ne": True, "sum_idx_eq": 1},
            "unverified": ["default controls (no explicit StaggerU override)"],
            "note": "the host rule (423a131c1c6:ContractionSolution.cpp:1734-1765) applies "
                    "across arch, but the evidence is gfx1201 only; <= 8 clamp steps; an ABI "
                    "change; grouped launches keep the merged re-aim (shared_node_rule; grouped "
                    "fix/test 125838c1b7b, af099456dec) (Codex 09:05)"},
        "shared_node_rule": "when a per-problem derivation edge (K_START_SPREAD(shipped) -> "
                            "StaggerU) targets a node a grouped launch shares, drop the edge in "
                            "that regime and keep the unlowered value (de541ef3806 "
                            "graph/patterns/uso2-keep-start-count.json shared_node_rule)",
        "expected_recovery": {
            "sign": "- on the over class (S_col > ceil_pow2(S_ship)); not applicable on the "
                    "under class",
            "magnitude": "graph path: K starts back to S_ship (reuse_excess down) against the "
                         "channel phases the column driver added",
            "regime": {"requirement": "column uniformity", "class": "over"}},
        "costs": {"device_instructions_added": 0, "workspace_bytes": 0, "extra_launches": 0,
                  "host": "one calculateGrid and a clamp loop of at most 8 steps per "
                          "launch (423a131c1c6:handoff/uso2-start-count.md Costs)",
                  "numerics": "column-only uniform"},
        "evidence": [("ucp_COL", "ucp_E1", "pt/uso-col-parity in-process (E1 vs COL); the "
                      "direct E1/COL ratio is used where the row carries it", "e1_vs_col")],
        "limits": ["single problems only: the grouped latency bound in de541ef3806 "
                   "graph/patterns/uso2-keep-start-count.json:111 is an untested hypothesis, "
                   "not a timing guarantee (codex-review-2 08:25)",
                   "E1 recovered pp vs OFF is not a paired incremental price: 70b gate "
                   "+11.77 pp vs the measured E1/COL -9.918% (codex-review-2 08:25)",
                   "R2 round 77 grouped-GEMM counterexample"],
        "handoff": {"status": "on polymorphic-tensile since the pt/uso-col-parity merge "
                              "(0b9ed7ad655); not in develop",
                    "commits": ["423a131c1c6", "125838c1b7b", "af099456dec", "29e8fa4d23b",
                                "f827c2749b4"],
                    "patch_series": ["pt/handoff-uso2-start-count"],
                    "note": ["423a131c1c6:handoff/uso2-start-count.md"],
                    "conflicts": "423a131c1c6 and 6a55be3ebd7 conflict at "
                                 "ContractionSolution.cpp:1607 (see graph-core-col-band-cap)",
                    "gaps": ["the host patch and its test reached polymorphic-tensile with the "
                             "pt/uso-col-parity merge (0b9ed7ad655): ContractionSolution.cpp "
                             "blob fbfd355ac9a and row_uniformity_gtest.cpp blob c4c880b1281 "
                             "are identical at 423a131c1c6 and 0b9ed7ad655 (Codex 10:07); "
                             "it is not in develop",
                             "gfx1201 evidence only, though the host rule applies across arch"]},
        "derived_from": ["pt/uso-col-parity de541ef3806 "
                         "graph/patterns/uso2-keep-start-count.json (recovery-pattern/1)"],
    },
    {
        "id": "graph-core-streamk-enable",
        "label": "Incumbent (data-parallel, maybe GSU split) -> Stream-K (host grid)",
        "trigger": {"edit": "", "node_ids": ["GlobalSplitU", "TAIL_WAVE_FILL"],
                    "edge_ids": [], "condition": "tail-wave quantization of the incumbent"},
        "requirement": ["none"],
        "compensation": {"edit": "add_node(StreamK)", "replaces_trigger": False,
                         "node_ids": ["StreamK", "WORKSPACE", "TAIL_WAVE_FILL",
                                      "PARTIAL_TILE_FIXUP", "BW_SATURATION",
                                      "PERSISTENT_TILE_OVERHEAD", "SK_SETUP_COST"],
                         "edge_ids": ["clamp:StreamK->GlobalSplitU", "sub:StreamK~GlobalSplitU",
                                      "req:StreamK->WORKSPACE", "perf:StreamK->TAIL_WAVE_FILL",
                                      "perf:StreamK->PARTIAL_TILE_FIXUP",
                                      "perf:StreamK->PERSISTENT_TILE_OVERHEAD",
                                      "perf:StreamK->SK_SETUP_COST", "breaks:streamk"]},
        "needs": ["WORKSPACE"],
        "expected_recovery": {
            "sign": "- where the critical path shrinks (dp_path > sk_path) by more than the "
                    "fixed and per-segment costs; + on full waves and short kernels",
            "magnitude": "graph path: (max(work x path_ratio, traffic/BW_tier) + sk_tile_us x "
                         "segs - work + sk_fixed_us)/T_base",
            "regime": {"fill": "partial last wave", "kernel_time": "long enough that the "
                       "persistent fixed cost is small"}},
        "costs": {"workspace_bytes": "allocation follows the host's partialTileSize(grid) and "
                                     "path (static, parallel GSU and dynamic differ; "
                                     "ContractionSolution.cpp:6793-6799,7973), e.g. one tile on "
                                     "304 workers allocates 9961472 B "
                                     "(data/feature_enable_p2_measured_gfx942.csv:45); the model's "
                                     "2 x MT0 x MT1 x ws_bpe per inside boundary is TRAFFIC, not "
                                     "allocation (Codex 09:05)",
                  "extra_launches": 0,
                  "numerics": "split tiles reduce in a different order; not row/column uniform"},
        "evidence": [(None, "sk_sk3", "feature-enable P2 static Stream-K vs incumbent")],
        "handoff": {"status": "logic edits in the feature-enable sessions",
                    "commits": [], "patch_series": None, "note": None,
                    "edit_records": ["graph/edits/feature-enable-p3-sk3-static-streamk.json"],
                    "gaps": ["no handoff note", "no recovery pattern from the session"]},
        "derived_from": ["notes/feature-enable.md sections 11-12"],
    },
    {
        "id": "graph-core-streamk-ws",
        "label": "Stream-K queue -> + work-queue stealing (negative pattern)",
        "trigger": {"edit": "add_node(StreamK)", "node_ids": ["StreamK"],
                    "edge_ids": ["perf:StreamK->TAIL_WAVE_FILL"],
                    "condition": "any Stream-K arm (keywords are wildcards)"},
        "requirement": ["none"],
        "compensation": {"edit": "add_node(WorkQueueStealing)", "replaces_trigger": False,
                         "node_ids": ["WorkQueueStealing", "QUEUE_ATOMIC", "STEAL_BOUND"],
                         "edge_ids": ["req:WorkQueueStealing->StreamK",
                                      "perf:WorkQueueStealing->QUEUE_ATOMIC",
                                      "perf:WorkQueueStealing->STEAL_BOUND",
                                      "sub:WorkQueueStealing~StaticGrid"]},
        "needs": [],
        "expected_recovery": {
            "sign": "+ (never proposed): one queue probe per worker on the critical path; the "
                    "steal bound |gain| <= 1/ceil(T/G) is not reached by balanced queues",
            "magnitude": "ws_probe_us / t_Q with t_Q the predicted queue-arm time",
            "regime": {"unconditional": True}},
        "costs": {"workspace_bytes": 0, "extra_launches": 0,
                  "numerics": "same as the queue arm"},
        "evidence": [("ws_QA", "ws_SA", "codex-ws triads (S vs Q through A)")],
        "handoff": {"status": "negative result, complete",
                    "commits": [], "patch_series": None,
                    "note": ["handoff/feature-enable-p3-work-stealing.md"], "gaps": []},
        "derived_from": ["graph/patterns/feature-enable-p3-ws-enable.json "
                         "(graph-recovery-pattern/1)", "notes/codex-ws.md"],
    },
    {
        "id": "graph-core-kernel-substitution",
        "label": "Row-wise USO -> pick another kernel (baseline only; inadmissible)",
        "trigger": {"edit": USO1, "node_ids": ["USO"], "edge_ids": ["clamp:USO1->StaggerU"]},
        "requirement": ["any"],
        "compensation": {"edit": "add_node(KernelSubstitution)", "replaces_trigger": False,
                         "node_ids": ["KernelSubstitution"],
                         "edge_ids": ["sub:KernelSubstitution~StaggerU"]},
        "needs": [], "admissible": False, "unpriced": True,
        "expected_recovery": {"sign": "unpriced", "magnitude": "unpriced (codegen mechanism)",
                              "regime": {"unconditional": True}},
        "costs": {"policy": "NO KERNEL SUBSTITUTION (standing directive): baseline only"},
        "evidence": [("v2_su0_incumbent", "v2_su0_pick1", "graph-edit V2 pick 1"),
                     ("v2_su0_incumbent", "v2_su0_pick2", "graph-edit V2 pick 2"),
                     ("v2_su0_incumbent", "v2_su0_pick3", "graph-edit V2 pick 3")],
        "handoff": {"status": "not a fix", "commits": [], "patch_series": None, "note": None,
                    "gaps": []},
        "derived_from": ["notes/graph-edit-procedure.md V2"],
    },
    {
        "id": "graph-core-uso-preference-reset",
        "kind": "correctness",
        "label": "USO preference returns to -1 -> restore the setProblem USO mode",
        "trigger": {"edit": None, "event": "a C++ USO preference returns to -1 after "
                                           "setProblem chose a mode",
                    "node_ids": ["USO"], "edge_ids": []},
        "requirement": ["any"],
        "compensation": {"edit": None, "rule": "restore the USO mode setProblem selected",
                         "node_ids": ["USO", "ROW_UNIFORM", "COL_UNIFORM"], "edge_ids": []},
        "needs": [], "unpriced": True,
        "expected_recovery": {"sign": "0 (correctness: the requested uniformity is honoured)",
                              "magnitude": "none", "regime": {"unconditional": True}},
        "costs": {"host": "one field restore"},
        "evidence": [],
        "handoff": {"status": "in polymorphic-tensile, not in develop",
                    "commits": ["6cc68261afc"], "patch_series": None, "note": None,
                    "gaps": ["no branch", "no handoff note"]},
        "derived_from": ["6cc68261afc (fix(hipblaslt): restore the setProblem USO mode when a "
                         "C++ preference returns to -1)"],
    },
]


DIRECT_BASIS = {"e1_vs_col": "direct E1/COL ratio: the median of 9x9 cross-library ratios "
                             "(dd1c03e7ec3:tools/uso_col_parity.py:932), NOT nine rep-matched "
                             "pairs (those are at :983-995) (Codex 09:05)"}


def fnum(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def _file(src):
    m = FILE_RE.search(src or "")
    return m.group(1) if m else src


def evidence(rows, spec):
    """Same-run pairs: trigger and compensation rows of one problem, pin and source file."""
    usable = [r for r in rows if r["valid"] == "yes" and not r["exclude"]]
    by = collections.defaultdict(list)
    for r in usable:
        by[(r["edit_id"], r["arch"], r["M"], r["N"], r["K"], r["batch"], r["solution"],
            _file(r["source"]))].append(r)
    out = []
    for spec_row in spec:
        trig, comp, label = spec_row[:3]
        paired_tag = spec_row[3] if len(spec_row) > 3 else None
        pairs = []
        for key, cs in sorted(by.items()):
            if key[0] != comp:
                continue
            for c in cs:
                mc, nc = fnum(c["meas_pct"]), fnum(c["noise_pct"]) or 0.0
                if trig is None:
                    t, mt, nt = None, 0.0, 0.0
                else:
                    ts = by.get((trig,) + key[1:])
                    if not ts:
                        continue
                    t = ts[0]
                    mt, nt = fnum(t["meas_pct"]), fnum(t["noise_pct"]) or 0.0
                rec = gc.ratio_pct(mc, mt)
                paired = None
                if paired_tag:
                    m = re.search(re.escape(paired_tag) + r"=(-?[0-9.]+)", c["tags"])
                    paired = float(m.group(1)) if m else None
                pairs.append({"shape": c["shape"], "problem": "|".join(key[1:6]),
                              "solution": key[6], "trigger_mid": t["mid"] if t else None,
                              "compensation_mid": c["mid"],
                              "trigger_vs_base_pct": mt, "compensation_vs_base_pct": mc,
                              "derived_vs_trigger_pct": round(rec, 3),
                              "paired_vs_trigger_pct": paired,   # direct ratio (see basis)
                              "recovery_vs_trigger_pct": round(paired if paired is not None
                                                               else rec, 3),
                              "recovery_basis": (DIRECT_BASIS.get(paired_tag, paired_tag)
                                                 if paired is not None else
                                                 "derived: ratio of two deltas vs a shared "
                                                 "base (not a paired measurement)"),
                              "floor_pct": round(max(nt, nc), 3)})
        recs = [p["recovery_vs_trigger_pct"] for p in pairs]
        out.append({"trigger": trig, "compensation": comp, "label": label, "n": len(pairs),
                    "n_direct": sum(1 for p in pairs if p["paired_vs_trigger_pct"] is not None),
                    "median_recovery_vs_trigger_pct": (round(statistics.median(recs), 3)
                                                       if recs else None),
                    "range_pct": [min(recs), max(recs)] if recs else None,
                    "faster_than_trigger": sum(1 for p in pairs if p["recovery_vs_trigger_pct"]
                                               < -p["floor_pct"]),
                    "slower_than_trigger": sum(1 for p in pairs if p["recovery_vs_trigger_pct"]
                                               > p["floor_pct"]),
                    "pairs": pairs})
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--meas", default=os.path.join(gc.GRAPH_DIR, "measurements.csv"))
    ap.add_argument("--out", default=gc.PATTERN_DIR)
    a = ap.parse_args()
    rows = list(csv.DictReader(open(a.meas)))
    g = json.load(open(gc.V2_PATH))
    node_ids = {n["id"] for n in g["nodes"]} | set(json.load(open(gc.V1_PATH))["nodes"])
    edge_ids = {e["id"] for e in g["edges"]}
    for p in PATTERNS:
        for part in ("trigger", "compensation"):
            bad = [n for n in p[part].get("node_ids", []) if n not in node_ids] + \
                  [e for e in p[part].get("edge_ids", []) if e not in edge_ids]
            if bad:
                raise SystemExit(f"{p['id']}: {part} references unknown ids {bad}")
            if p[part].get("edit"):
                gc.parse_edit(p[part]["edit"].replace("{g}", "4").replace("{b}", "8")
                              .replace("$E1_SU", "2"))
        doc = {"schema": SCHEMA, **{k: v for k, v in p.items() if k != "evidence"},
               "measured_recovery": evidence(rows, p["evidence"]),
               "measured_recovery_use": "reported only; pattern_lookup ranks by the graph's own "
                                        "prediction on the cell",
               "generated_by": "tools/graph_core_patterns.py"}
        path = os.path.join(a.out, p["id"] + ".json")
        with open(path, "w") as f:
            json.dump(doc, f, indent=1)
            f.write("\n")
        ev = doc["measured_recovery"]
        print(f"{p['id']:<36} " + "; ".join(
            f"{e['compensation']}: n={e['n']} med={e['median_recovery_vs_trigger_pct']} "
            f"faster={e['faster_than_trigger']} slower={e['slower_than_trigger']}" for e in ev))
    return 0


if __name__ == "__main__":
    sys.exit(main())
