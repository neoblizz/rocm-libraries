#!/usr/bin/env python3
# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT
"""Usage: graph_core_patterns.py [--meas graph/measurements.csv] [--out graph/patterns]

Write the graph-core recovery patterns (schema polymorphic-tensile/graph-v2-pattern/1), one
JSON per fix: trigger edit -> compensation edit(s), the node and edge ids they touch, expected
recovery (sign, magnitude form, regime), costs, handoff status and the measured same-run
evidence recomputed from graph/measurements.csv (valid, non-excluded rows; trigger and
compensation joined on problem, pin and source file). Pinned qualification panels without
such joins stay separate from the ledger pairs and from lookup prices.

The lookup (graph_core.pattern_lookup) prices a pattern on a new cell with the graph's own
prediction; the measured evidence stored here is reported next to that price and is NEVER used
to rank, so a pattern can be proposed for a held-out case.  Patterns written by other sessions
in their own schemas stay in graph/patterns/ as catalogue entries and are cited in
`derived_from`.
"""
import argparse
import collections
import csv
import hashlib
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
HOST_SERIES = ["pt/handoff-uso2-start-count-r9", "pt/handoff-col-band-cap-r9", "pt/handoff-col-transpose-r9"]
REMAP_SOURCES = ["data/codex_remap_strip_gfx1201.csv:2-2825", "data/codex_remap_strip_gfx1201_gates.json",
                 "notes/codex-remap-r2.md:526-579", "notes/codex-remap-r2.md:644-662"]
FEATURE_SOURCES = ["data/feature_enable_p3_measured_gfx942.csv:2-41",
                   "data/feature_enable_p3_measured_gfx950.csv:2-31"]
STRUCT = "graph/edits/codex-struct-recovery.json:edits"
HANDOFF_REFRESH = "graph/edits/codex-handoff9-refresh.json:measured_delta"


def qualification(result, sources, *, source_commit="db6dd744142", **measurements):
    return {"source_commit": source_commit, "sources": sources,
            "result": result, "measurements": measurements}


def split_transfer():
    with open(os.path.join(gc.GRAPH_DIR, "splitcost", "endpoints.json"), "rb") as stream:
        raw = stream.read()
    if hashlib.sha256(raw).hexdigest() != "1771b9473fac67966f26b42357638f805400242b6662651c80393ec6fc26c7c0":
        raise ValueError("split transfer qualification differs from its evidence pin")
    return json.loads(raw)["arches"]["gfx942"]["transfer"]


PATTERNS = [
    {
        "id": "graph-core-uso1-preserved-axis",
        "kind": "correctness", "unpriced": True,
        "label": "Strict USO -> retain the natural OFF packet when its K starts protect the requested axis",
        "trigger": {"edit": USO1, "node_ids": ["USO", "StaggerU", "StaggerUMapping"],
                    "edge_ids": ["clamp:USO1->StaggerU", "clamp:USO1->StaggerUMapping", "clamp:USO1->strideShift"]},
        "requirement": ["row", "col", "both"], "needs": [],
        "compensation": {"edit": "remove_node(USO)", "replaces_trigger": True,
                         "rule": "Read the selected solution and verify its natural OFF word. Test OFF only if "
                                 "the requested duplicate axis is protected. Never force a mapping change.",
                         "node_ids": ["USO", "StaggerU", "StaggerUMapping", "SU_eff", "K_START_SPREAD",
                                      "ROW_UNIFORM", "COL_UNIFORM"],
                         "edge_ids": ["der:StaggerUMapping->K_START_SPREAD", "der:SU_eff->K_START_SPREAD",
                                      "der:tiles0->K_START_SPREAD", "der:tiles1->K_START_SPREAD",
                                      "breaks:row", "breaks:col"]},
        "expected_recovery": {
            "sign": "correctness only", "magnitude": "zero duplicate differences on protected axes; time unpriced",
            "regime": {"device": "MI300X", "layouts": ["TT", "NT", "TN"],
                       "scope": "D2 exact-key, dense static single GEMM, natural strides, no bias or zero bias; "
                                "both tile counts > 1; M,N,K <= 16384, MN <= 2^24, (M+N)K <= 2^27; exact K/1024",
                       "starts": "min(max(1, device-clamped SU_eff), driver tile count)",
                       "single_start": ["row", "col", "both"],
                       "multi_start_by_mapping": {"0": ["col"], "1": ["row"]}}},
        "applicability": {"arch_in": ["gfx942"], "dtype_in": ["f16", "bf16"], "dtypeB_same": True,
                          "single_problem": True, "batch_eq": 1, "GSU_eq": 1, "TPS_ne": "SK", "mapping_in": [0, 1],
                          "note": "Necessary only. Require the D2 regime and detaxis.recovery.protected before gating."},
        "costs": {"device_instructions_added": 0, "workspace_bytes_added": 0, "packing_bytes_added": 0,
                  "extra_launches": 0, "host": "Use the unmodified OFF call; qualification checks are separate."},
        "evidence": [],
        "qualification": qualification(
            "D7 excluding NN: 0/120 protected breaks on 85 arms, 30 bodies. Natural OFF: rows held on 23 active "
            "N drivers, columns on 2 active M drivers, both on 5 single starts. USO1 held both on all 30.",
            ["graph/detaxis/axis.json:rows", "graph/detaxis/axis-raw.json:attempts",
             "graph/edits/codex-detaxis-axis.json:arms", "graph/edits/codex-detaxis-axis.json:measured_delta"],
            source_commit="618a3e10325b2c81ce0e07b307d490f616ad31fe",
            bodies=30, protected_checks=120, violations=0, natural_M=2, natural_N=23, natural_single=5,
            natural_M_row_breaks=1, natural_N_col_breaks=18, probe_flips=25, paired_axis_changes=17),
        "limits": ["No NN: the only active pair was non-discriminating. No inference outside D2.",
                   "Active natural M evidence is only two TN BF16 cases; M support rests mostly on within-body flips.",
                   "The other axis need not differ. Checks are correlated, not independent samples.",
                   "No cross-mode equality or time claim. Gate every use bitwise; do not weaken a strict USO request."],
        "handoff": {"status": "Guarded bitwise check on existing controls only; no patch or default change.",
                    "commits": [], "patch_series": None, "note": ["handoff/preserved-axis.md"],
                    "gaps": ["No active natural M in TT or NT. No grouped or split launches."]},
        "derived_from": ["graph/edits/codex-detaxis-axis.json", "notes/codex-detaxis.md:D2,D3,D7,D14"],
    },
    {
        "id": "graph-core-uso1-col-rewire",
        "label": "Two-axis USO (stagger off) -> column-only USO (stagger kept on the M axis)",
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
        "qualification": qualification(
            "gfx1201: column hashes passed on 24/24 pinned and 16/16 heuristic cases. Only 1/24 and "
            "1/16 passed rows. Strict heuristic time vs shipped stagger-on is too noisy for parity.",
            ["bench/gfx1201/results/uso_col_gate_pin_summary_gfx1201.csv:2-193",
             "bench/gfx1201/results/uso_col_gate_heur_summary_gfx1201.csv:2-97",
             "bench/gfx1201/results/uso_col_ab_heur_summary_gfx1201.csv:2-65",
             "notes/uso-column-mode.md:353-377"],
            strict_geomean_vs_on_pct=0.75, null_sd_pp=4.60, strict_repeat_cells=39, total_repeat_cells=64),
        "verification": {"source": HANDOFF_REFRESH,
                         "result": "The three gfx1201 host tips passed both descriptor precedence checks. "
                                   "On gfx942 E1g preserved replicated columns on 16/16, rows on 0/16. "
                                   "Not a comparison between plain re-aim and the single-problem cap. "
                                   "Withdraw the old grouped 8/8: fresh references had no size hints. "
                                   "61f681ea6d0 fixes only that test: 8/8 valid comparisons pass on gfx942, "
                                   "0/8 distinguish stale reuse. No stagger bits in the grouped launch."},
        "limits": ["Only for a column-only requirement. Replicate op(B) columns and hold other inputs uniform.",
                   "USO=1 dominates mode 2 in a mixed group. No grouped device qualification."],
        "handoff": {"status": "Shared prerequisite; take reset and grouped reference fix through 61f681ea6d0.",
                    "commits": ["750d09174d6", "0aabd58851b"], "patch_series": HOST_SERIES,
                    "note": ["handoff/column-mode.md"], "gaps": ["Not a change of default."]},
        "derived_from": ["notes/uso-column-mode.md"],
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
                  "packing_bytes_added": "256 * (M/Tm - 1) for each packed A, excluding any dense copy",
                  "prologue": "five extra instructions per wave (notes/codex-remap.md:159-183)",
                  "per_call_pack": "PROXY only: +60.6..+185.3% vs stagger on was measured for "
                                   "StripA + per-call pack (+A), not PanelPitchA "
                                   "(notes/codex-remap-r2.md:648-662); rejected",
                  "workspace_bytes": 0, "extra_launches": 0,
                  "numerics": "unchanged summation order (USO=1 kept)"},
        "evidence": [("remap_strip_off", "remap_strip_panel", "codex-remap strip round"),
                     ("remap_r2_off", "remap_r2_panel", "codex-remap r2 round"),
                     ("remap_r1_off", "remap_r1_panel", "codex-remap r1 primary sample")],
        "qualification": qualification(
            "gfx1201 same-address replay, prepacked A vs stagger-on. Both axes passed and D matched "
            "dense USO. q128 failed the null guard; gate128 retains a small loss.",
            REMAP_SOURCES + ["notes/codex-remap-r2.md:184-224"],
            cases=["q128", "down128", "gate128", "gate512"],
            panel_vs_on_pct=[-10.533, -1.555, 0.583, -0.263], null_sd_pp=[3.625, 0.693, 0.178, 1.577]),
        "limits": ["Private packed layout keyed by Tm. A dense lda cannot express the gaps."],
        "handoff": {"status": "Private prepacked prototype, not a dense-layout patch.", "commits": [],
                    "patch_series": None, "note": ["handoff/two-axis-recoveries.md"],
                    "gaps": ["Needs a prepacked-weights API contract and matching code object."]},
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
                  "packing_bytes_added": "256 * (M/Tm - 1) for each packed A, excluding any dense copy",
                  "prologue": "two more scalar moves than panel (notes/codex-remap-r2.md:469-475)",
                  "per_call_pack": "+60.6..+185.3% vs stagger on (rejected)",
                  "workspace_bytes": 0, "extra_launches": 0,
                  "numerics": "unchanged summation order (USO=1 kept)"},
        "evidence": [("remap_strip_off", "remap_strip_strip", "codex-remap strip round")],
        "qualification": qualification(
            "gfx1201 prepacked A vs stagger-on. Both axes passed and D matched dense USO. 2/4 inside "
            "the symmetric band, 3/4 one-sided with null guard. Packing per call loses on all four.",
            REMAP_SOURCES, cases=["q128", "down128", "gate128", "gate512"],
            strip_vs_on_pct=[-9.753, -10.671, 0.303, -0.784], null_sd_pp=[3.625, 0.693, 0.178, 1.577],
            pack_plus_strip_vs_on_pct=[150.33, 147.04, 185.30, 60.59]),
        "limits": ["Private layout keyed by Tm and DepthU, incompatible with panel. q128 failed the null guard."],
        "handoff": {"status": "Private prepacked prototype, not a dense-layout patch.", "commits": [],
                    "patch_series": None, "note": ["handoff/two-axis-recoveries.md"],
                    "gaps": ["Needs a prepacked-weights API contract and matching code object."]},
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
            "sign": "Underfill can help; full grids mixed; no portable K or pass price. Observed on MI300X "
                    "BF16 USO1 transfer only, not causal: underfilled long K (2T < S, K >= 6144) mostly faster "
                    "vs USO1 GSU1 (long4 g=4: 20/25 resolved faster, bridge2 g=2: 22/25). Near-full near2 "
                    "(S/2 <= T < S, g=2, K < 6144) slower on 25/25.",
            "magnitude": "graph path: split starts -> K_START_SPREAD (S_split) -> "
                         "CHANNEL_CAMPING (gain), plus the positive costs REDUCTION_TRAFFIC"
                         "(2 g M N acc_bpe / BW) + EXTRA_LAUNCH + SPLIT_OVERHEAD (log_cost)",
            "regime": {"memory_bound": "rho > rho0", "tokens": "small N (decode)",
                       "contract": "WORKSPACE for g partial tiles"}},
        "costs": {"workspace_bytes": "g x M x N x 4", "extra_launches": 1, "packing_bytes": 0,
                  "partial_traffic": "8gMN logical bytes, not measured DRAM. One existing PostGSU helper.",
                  "numerics": "fixed reduction order; do not infer bitwise equality across edits"},
        "evidence": [("optb_run_uso1", "optb_b4", "option-B run (g=4)"),
                     ("optb_run_uso1", "optb_b8", "option-B run (g=8)"),
                     ("optb_run_uso1", "optb_b16", "option-B run (g=16)"),
                     ("optb_run_uso1", "optb_b8rt", "option-B run (runtime g=8)"),
                     ("optb_run_uso1", "optb_b4c", "option-B run (g=4, GSUC=1)")],
        "qualification": qualification(
            "gfx1201: all 32 STRUCT split arms passed both axis byte checks. Underfilled g2 beat the "
            "clamp on 10/10 points (one within its larger null); full grids mixed. Earlier g4 on two "
            "down pins was slower than shipped stagger-on despite improving on clamp. Phase 6 MI300X: "
            "25 BF16 NN/TN incumbents transferred to three problems each, USO1 on both arms. Measured and "
            "ext+cost predicted latency changes vs GSU1, negative faster; ranges are min to max. Sign hits "
            "require a matching direction beyond the observed floor. Arm ratios are descriptive, post hoc.",
            [STRUCT, "notes/codex-struct.md:390-412", "notes/codex-struct.md:451-485",
             "notes/codex-mech.md:799-843", "notes/uso-column-mode.md:513-584",
             "bench/gfx1201/results/uso_col_optb_bytes_gfx1201.csv:2-25",
             "graph/edits/codex-splitcost-test.json:rows", "graph/splitcost/scores.json:arches.gfx942.groups",
             "graph/splitcost/test-freeze.json:forecasts", "graph/splitcost/scores.json:rows",
             "graph/splitcost/endpoints.json:arches.gfx942.transfer", "notes/codex-splitcost.md:C17-C19"],
            source_commit="933285fba1d9ff8589d8e19d92d61ea83718e35e",
            under_g2_vs_clamp_range_pct=[-52.200, -1.734], full_g2_g8_vs_clamp_range_pct=[-23.595, 204.777],
            strict_g4_vs_on_pct=[14.81, 10.97], gfx942_bf16_uso1_transfer=split_transfer(),
            gfx942_median_before_after_quotient={"long4": 1.380, "bridge2": 1.308, "near2": 1.103}),
        "limits": ["g2 at 8/40 groups vs clamp supports guarded checks, not parity. Full g2/g8 mixed. "
                   "USO1 and workspace mandatory in these trials.",
                   "Graph price (ext+cost) not established against zero on the MI300X transfer UIDs "
                   "(H1 -0.045 [-0.139, +0.082]); the magnitude stays unpriced.",
                   "Post hoc on MI300X: relative to the split endpoint, the unsplit underfilled base is overpriced "
                   "by about 30-40%; which arm carries the absolute error is not identified; the per-CU bandwidth "
                   "idea is a hypothesis. Quotient: median of per-case (predicted/observed before) divided by "
                   "(predicted/observed after)."],
        "handoff": {"status": "Existing controls, not a product patch. No general parity vs stagger-on.",
                    "commits": [], "patch_series": None, "note": ["handoff/two-axis-recoveries.md"],
                    "gaps": ["No hard occupancy threshold or portable K ordering."]},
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
            "patch": "pt/handoff-col-band-cap: 3d1da8200b1 -> 559a01d9c0f (host) -> 9640a3857e1 (test)",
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
                           "default controls, GSUC, GSUWGMRR, C layout and unit first strides"],
            "note": "Tested defaults on UID 366143595390346780 (index 10555), not host eligibility. "
                    "useTwoTileColumnBand does not reject GSUC or GSUWGMRR, or check C or first strides."},
        "expected_recovery": {
            "sign": "indeterminate: fewer B phases alone cannot price the lost spread",
            "magnitude": "graph path: fewer distinct K starts per shared B panel "
                         "(reuse_excess down, kappa_reuse) against fewer channel phases "
                         "(D_g down, kappa_camp); b chosen by the graph's own prediction",
            "regime": {"requirement": "column uniformity",
                       "occupancy": "resident window holds several M tiles per B panel"}},
        "costs": {"device_instructions_added": 0, "workspace_bytes": 0, "extra_launches": 0,
                  "packing_bytes": 0, "host": "+672 B .text; eligibility checks, API cost not timed",
                  "numerics": "column-only uniform; a different summation order from the "
                              "uncapped column mode"},
        "evidence": [("ccp_CA", "ccp_band_FA", "codex-col-parity band arm F/A against C/A "
                      "(separate panels: NOT a paired F/C)", None)],
        "qualification": qualification(
            "gfx1201 10555, N512. F=cap, C=plain column, A=stagger-on. Original forced F/A: 24 blocks "
            "in three acquisitions per case, full byte gates. Separate paired M4 host F/C: unresolved "
            "at K4096, faster at K8192 against the p3 sign. Four repeats, column hash gates. "
            "F/A <= +floor is one-sided, not equivalence. STRUCT C1-C6 are different pins.",
            ["data/codex_col_square_gfx1201_controls.json:4-939", "data/codex_col_band_host_cap.json:2-25",
             "data/graph_mag2_m4_cells_gfx1201.csv:2-4", "data/graph_mag2_m4_gate_gfx1201.csv:2-10",
             "graph/edits/graph-mag2-m4-frozen.json", STRUCT, "notes/graph-mag-2.md:435-548"],
            cases_M_K=[[14336, 4096], [8192, 8192], [28672, 8192]],
            forced_F_A_pct=[-1.480, -1.297, 0.034], forced_null_sd_pp=[0.956, 0.703, 0.862],
            host_F_C_pct=[1.9713, -8.6766, -11.3108], host_F_A_pct=[1.6447, -4.9420, 0.1996],
            host_floor_pp=[6.7623, 3.8043, 9.6655], other_pins_forced_vs_COL_range_pct=[1.915, 27.133]),
        "verification": {"source": HANDOFF_REFRESH,
                         "result": "9640a3857e1 and d981f1121de on gfx1201: 31/31 CPU tests per build; "
                                   "only the new test fails on the respective parent. "
                                   "18/18 calls matched, including 6/6 replicated-column checks. Word 02020001 "
                                   "on the three eligible cases, three unchanged controls. No guard expansion."},
        "limits": ["Original panels separate; later paired M4 on 10555. C1-C6 outside the guard all cost time.",
                   "The host predicate is broader than the evidence. GSUC or GSUWGMRR may leave the cap "
                   "active with 02028001 or 02024001, not tested 02020001. No claim about frontend reachability "
                   "or numerical failure (9640a3857e1:ContractionSolution.cpp:1612-1657,2112-2134).",
                   "stress pins, not heuristic coverage: do not extrapolate to q512, FP8 or "
                   "10132 (handoff/col-band-cap.md)",
                   "the window model cannot price this cap on the fp8 E1/COL cells nor fit "
                   "both 10555 K8192 F/C intervals with one nonnegative kappa_reuse "
                   "(Codex 08:17; notes/graph-core.md section 7)"],
        "handoff": {"status": "Guarded checks only. Alternative to E1g on shared prefix 61f681ea6d0.",
                    "commits": ["1d3db2aef72", "d981f1121de"],
                    "patch_series": ["pt/handoff-col-band-cap-r9"],
                    "note": ["handoff/col-band-cap.md"],
                    "conflicts": "Do not stack with 156bbf1b7e8. One final word on both overlapping "
                                 "10555 K8192 pins, not two gains.",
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
            "patch": "pt/handoff-uso2-start-count: 3d1da8200b1 -> 3deb1b496cd (host) -> 5ecc792883c (test)",
            "predicates": {"single_problem": True, "batch_eq": 1, "GSU_eq": 1,
                           "TPS_ne": "SK", "K_mod_DU_eq": 0, "mapping_in": [1], "SU_gt": 1,
                           "fusedA2A_ne": True, "persistent_ne": True, "sum_idx_eq": 1},
            "unverified": ["default controls (no explicit StaggerU override)"],
            "note": "5ecc792883c:ContractionSolution.cpp:calculateAutoStaggerU is not architecture-specific. "
                    "Single-problem gates on gfx1201 and gfx942. Grouped launches keep the full re-aim or strict mode."},
        "shared_node_rule": "when a per-problem derivation edge (K_START_SPREAD(shipped) -> "
                            "StaggerU) targets a node a grouped launch shares, drop the edge in "
                            "that regime and keep the unlowered value (notes/uso-col-parity.md section 8)",
        "expected_recovery": {
            "sign": "not fixed on the over class; keeping the start count can cost time vs COL",
            "magnitude": "graph path: K starts capped at ceil_pow2(S_ship) against the "
                         "channel phases the column driver added",
            "regime": {"requirement": "column uniformity", "class": "over"}},
        "costs": {"device_instructions_added": 0, "workspace_bytes": 0, "extra_launches": 0,
                  "packing_bytes": 0, "host": "one calculateGrid and up to eight clamp steps; +416 B .text. "
                          "Rebuild C++ consumers of calculateAutoStaggerU (fifth parameter).",
                  "numerics": "column-only uniform"},
        "evidence": [("ucp_COL", "ucp_E1", "pt/uso-col-parity in-process (E1 vs COL); the "
                      "direct E1/COL ratio is used where the row carries it", "e1_vs_col")],
        "qualification": qualification(
            "gfx1201 changed E1 vs stagger-on: 7/7 points, 5/7 intervals below the positive floor. "
            "Only 4/7 points and 2/7 intervals within +/-floor. The unchanged 10132 N8192 still loses. "
            "Six forced two-start settings on other pins lost vs COL, not E1/on tests.",
            ["data/uso_col_parity_inproc_summary_gfx1201.csv:2-11",
             "data/uso_col_parity_inproc_intervals_gfx1201.csv:2-11",
             "data/uso_col_parity_ab_summary_gfx1201.csv:2-11", STRUCT],
            changed_cells=7, no_slower_points=7, no_slower_intervals=5, inside_points=4, inside_intervals=2,
            unchanged_10132_N8192_vs_on_pct=5.619, other_pins_forced_vs_COL_range_pct=[1.915, 27.133]),
        "verification": {"source": "graph/edits/codex-handoff-qualification.json:measured_delta; "
                                   "graph/edits/codex-detaxis-column.json:arms,measured_delta.column; "
                                   "graph/detaxis/score.json:rows,summary; graph/edits/codex-detaxis-timing.json; "
                                   + HANDOFF_REFRESH,
                         "result": "gfx1201: 30/30 exact columns, finite, expected index/UID, words and E1 hashes. "
                                   "Not a UID check of historical timings. gfx942 FP16 TT/NT: 16/16 mode-2 "
                                   "columns exact, 16/16 rows differed (4 exact caps, 4 rounded, 8 re-aim only). "
                                   "OFF columns differed on 15/16; USO1 held both axes on all 16. "
                                   "Same 16 hot packet replays: median E1g/OFF -0.213% (median floor 2.524 pp, "
                                   "1 slower), E1g/USO1 -0.193% (2.288 pp, 1 faster). Each: 15 unresolved "
                                   "signs, 0/16 resolved magnitudes. Descriptive only, not parity or cap alone. "
                                   "Both 5ecc792883c and 156bbf1b7e8 matched all 30 gfx1201 receipts and 16 gfx942 "
                                   "transcripts. No new timing. Host .text +416 B on gfx1201."},
        "limits": ["Single problems only. No grouped latency bound or grouped device claim.",
                   "E1 recovered pp vs OFF is not a paired incremental price: 70b gate "
                   "+11.77 pp vs the measured E1/COL -9.918% (codex-review-2 08:25)",
                   "C1-C6: E1_SU=2 gives the same action as the band cap. Do not stack or infer E1/OFF."],
        "handoff": {"status": "Guarded checks only. On shared prefix 61f681ea6d0; C++ ABI change.",
                    "commits": ["79ce955c9b5", "156bbf1b7e8"],
                    "patch_series": ["pt/handoff-uso2-start-count-r9"],
                    "note": ["handoff/uso2-start-count.md"],
                    "conflicts": "Alternative to d981f1121de, not an additional recovery.",
                    "gaps": ["Grouped fixture has no stagger. No isolated E1/COL price on gfx942."]},
        "derived_from": ["graph/patterns/uso2-keep-start-count.json (recovery-pattern/1)"],
    },
    {
        "id": "graph-core-col-transpose-issue-lag",
        "label": "Column-only USO on 10132 -> interleave M tiles and halve B phase spacing",
        "kind": "performance", "unpriced": True,
        "trigger": {"edit": None, "event": "USO=2 after E1g: only eight M tiles supply K starts",
                    "node_ids": ["USO", "StaggerUMapping", "K_START_SPREAD"],
                    "edge_ids": ["clamp:USO2->StaggerUMapping", "der:StaggerUMapping->K_START_SPREAD"]},
        "requirement": ["col"], "needs": [],
        "compensation": {"edit": "set(WorkGroupMapping=1,strideShift=1)", "replaces_trigger": False,
                         "node_ids": ["WorkGroupMapping", "strideShift", "CONCURRENCY_WINDOW",
                                      "SHARED_OPERAND_REUSE", "TIME"],
                         "edge_ids": ["der:WorkGroupMapping->CONCURRENCY_WINDOW", "der:strideShift->SU_eff",
                                      "der:CONCURRENCY_WINDOW->SHARED_OPERAND_REUSE", "perf:SHARED_OPERAND_REUSE->TIME"]},
        "expected_recovery": {
            "sign": "historical prediction only: faster than E1g, parity vs stagger-on",
            "magnitude": "Twice the B issue bytes -> halve phase spacing and interleave. Equal weighted lag "
                         "predicted P/A 0%, P/E -5.612% (2722efdab34); no such price in graph-core.",
            "regime": {"arch": "gfx1201", "problem": "f16 TN 1024x8192x4096, batch=GSU=1", "M_tiles": 8}},
        "handoff_guard": {"uid": "366143595750346751", "index": 10132, "shape": [1024, 8192, 4096],
                          "word_pair": ["01200001", "08010001"],
                          "note": "One dense static universal-argument launch, beta zero, no overrides or epilogue."},
        "costs": {"device_instructions_added": 0, "workspace_bytes": 0, "extra_launches": 0, "packing_bytes": 0,
                  "host": "two existing fields; +1552 B .text vs E1g, host latency unmeasured; inherits C++ ABI change"},
        "evidence": [],
        "qualification": qualification(
            "Direct packet comparison: patch vs E1g -5.061%, but vs stagger-on +0.562% [0.308, 0.786]. "
            "Fails containment in +/-0.479 pp. Replicated columns matched bytewise, not arbitrary E1g D.",
            ["data/codex_col_transpose_gates.csv:22-27", "data/codex_col_transpose_summary.csv:38-47",
             "data/codex_col_transpose_sensitivity.csv:29", "graph/edits/codex-col-transpose-issue-lag.json"],
            patch_vs_E1g_pct=-5.061257, patch_vs_E1g_interval_pct=[-5.245298, -4.837419],
            patch_vs_on_pct=0.561974, patch_vs_on_interval_pct=[0.307805, 0.786306], null_sd_pp=0.479227),
        "verification": {"source": HANDOFF_REFRESH,
                         "result": "f64e8be3839 and 7a02125b068 on gfx1201: 31/31 CPU tests per build, "
                                   "all 26 archived arms reproduced on each. "
                                   "5/5 patched cells preserved columns. Both words 01200001/08010001 on "
                                   "the target, four unchanged controls. Historical parity still failed."},
        "limits": ["Do not enable. Failure of containment does not prove loss above the floor.",
                   "Shift alone has the same first word but WGM8 (08010008). Do not credit a match by "
                   "final_action, output digest or first word alone."],
        "handoff": {"status": "Experiment only. No enable. Requires E1g 156bbf1b7e8, including its C++ rebuild.",
                    "commits": ["080b8934a5a", "7a02125b068"], "patch_series": ["pt/handoff-col-transpose-r9"],
                    "note": ["handoff/col-transpose.md"], "gaps": ["One changed pin; no separate shift-only timing."]},
        "derived_from": ["graph/patterns/col-transpose-issue-lag.json (recovery-pattern/1)"],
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
                                     "ContractionSolution.cpp:partialTileSize), e.g. one tile on "
                                     "304 workers allocates 9961472 B "
                                     "(data/feature_enable_p2_measured_gfx942.csv:45); the model's "
                                     "2 x MT0 x MT1 x ws_bpe per inside boundary is TRAFFIC, not "
                                     "allocation (Codex 09:05)",
                  "code": "new persistent code object; no tensor repack",
                  "numerics": "split tiles can reduce in a different order; no USO guarantee"},
        "evidence": [(None, "sk_sk3", "feature-enable P2 static Stream-K vs incumbent")],
        "qualification": qualification(
            "Separate P3 results: six guarded static Stream-K picks over the same grid incumbent. "
            "No dynamic picks. Both strict validations passed on 69 measured arm rows, not USO bits.",
            FEATURE_SOURCES + ["notes/feature-enable.md:1273-1294"],
            gfx942_cells=[11, 12, 15], gfx942_vs_grid_pct=[-86.02, -42.07, -26.19],
            gfx942_guard_floor_pp=[6.96, 9.01, 3.05], gfx950_cells=[11, 25, 26],
            gfx950_vs_grid_pct=[-63.38, -38.14, -38.66], gfx950_guard_floor_pp=[1.00, 1.00, 1.11]),
        "limits": ["Not deployed. Recheck workspace, grid, compiled identities and strict validation per pin.",
                   "No v5 result on gfx942 cell 20. No transfer to USO or a different architecture."],
        "handoff": {"status": "Incumbent logic edits only, not a product series or stale solution selection.",
                    "commits": [], "patch_series": None, "note": ["handoff/feature-enable-p3-work-stealing.md"],
                    "edit_records": ["graph/edits/feature-enable-p3-sk3-static-streamk.json"],
                    "gaps": ["No library-wide enable."]},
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
            "sign": "+ in the balanced-queue model; capped synthetic imbalance can reverse this",
            "magnitude": "ws_probe_us / t_Q with t_Q the predicted queue-arm time",
            "regime": {"assignment": "DynamicWorkQueue; Hybrid defaults to static without a dynamic request"}},
        "costs": {"workspace_bytes": 0, "extra_launches": 0,
                  "scope": "Increment vs queue only. New code object and queue probes. Dynamic partials "
                           "on split tiles; gfx950 S0 incremental device time +0.34 to +0.81 us.",
                  "numerics": "strict validation, not a USO claim"},
        "evidence": [("ws_QA", "ws_SA", "codex-ws triads (S vs Q through A)")],
        "qualification": qualification(
            "P3 stealing vs queue: 0/23 production wins, six clear losses, 16 means inside the floor, "
            "one unresolved. Synthetic cap 14/15 wins are not production recoveries.",
            FEATURE_SOURCES + ["data/feature_enable_p3_fingerprint_measured.csv:2-4",
                               "data/feature_enable_p3_devtime_gfx950.csv:2-161", "notes/feature-enable.md:1273-1364"],
            production_pairs=23, wins=0, losses=6, inside_mean=16, unresolved=1,
            synthetic_caps=[14, 15, 16], synthetic_S_Q_pct=[-15.94, -31.58, -0.11]),
        "limits": ["Keep the incumbent. The six guarded P3 choices were static Stream-K, not stealing.",
                   "Verify effective assignment. Profiled transfers do not certify every timed launch."],
        "handoff": {"status": "negative result, complete",
                    "commits": [], "patch_series": None,
                    "note": ["handoff/feature-enable-p3-work-stealing.md"], "gaps": []},
        "derived_from": ["graph/patterns/feature-enable-p3-ws-enable.json "
                         "(graph-recovery-pattern/1)", "notes/codex-ws.md"],
    },
    {
        "id": "graph-core-cell38-dtv-swizzle",
        "label": "Classic swizzle + Stream-K -> restore MI-scaled K step and partial start",
        "kind": "correctness", "unpriced": True,
        "trigger": {"edit": "add_node(StreamK)", "node_ids": ["StreamK", "GlobalSplitU"],
                    "edge_ids": ["clamp:StreamK->GlobalSplitU"],
                    "condition": "GSU=0 on classic pre-shuffled DirectToVgpr operands"},
        "requirement": ["none"], "needs": [],
        "compensation": {"edit": None, "rule": "Multiply the classic K advance and Stream-K start by "
                                                "MatrixInstM for A or MatrixInstN for B.",
                         "node_ids": ["DirectToVgprA", "DirectToVgprB", "MatrixInstM", "MatrixInstN"],
                         "edge_ids": []},
        "expected_recovery": {"sign": "correctness only", "magnitude": "Match incumbent offsets and strict "
                              "norms, not a timing prediction. See the codegen edge in the source edit.",
                              "regime": {"advance": "K > DepthU", "start": "split tiles", "layout": "classic MI"}},
        "costs": {"device_instructions_added": 0, "packing_bytes_added": 0, "workspace_bytes_added": 0,
                  "scope": "Two A immediates changed on cell 38. Split variants still use 950272 B."},
        "evidence": [],
        "qualification": qualification(
            "gfx942 cell 38, bf16 TN 16x7424, swizzled A. All three Stream-K arms failed strict norms "
            "at K=512/1024/65536 before the fix, passed after. K=256 passed both. No guarded win after fixing.",
            ["graph/edits/feature-enable-p3-cell38-dtv-swizzle.json:measurement",
             "notes/codex-review-2.md:2276-2305", "data/feature_enable_p3_measured_gfx942.csv:33-35"],
            K=[512, 1024, 65536], before_norm=[0.71339, 0.918258, 1.00372],
            after_norm=[1.55083e-6, 8.42918e-7, 0.00019338],
            K65536_arms=["static", "queue", "stealing"], K65536_vs_grid_pct=[1.686, 0.189, 0.386],
            guard_floor_pp=[2.39, 2.39, 2.82]),
        "verification": {"source": HANDOFF_REFRESH,
                         "result": "ee0657f88a4 gfx942: 53 CPU tests, 5 parent failures. On four serialized "
                                   "solutions x four K, 16/16 strict HPL and separately 16/16 per duplicate "
                                   "axis; 96/96 within-arm relaunches matched. Equal normalized packets "
                                   "on the dynamic arms do not identify their different UIDs or code."},
        "limits": ["Strict norms are not bitwise equivalence. No valid pre-fix timing or stagger-on control.",
                   "B and MI32 are CPU-only coverage. Raw historical K-sweep logs are not in git."],
        "handoff": {"status": "Standalone correctness fix, not a Stream-K enable.",
                    "commits": ["f0345c9ecef", "ee0657f88a4"], "patch_series": ["pt/handoff-cell38-dtv-swizzle"],
                    "note": ["handoff/feature-enable-p3-cell38-dtv-swizzle.md"],
                    "gaps": ["B and MI32 CPU only; no cross-arm equality or uneven-split guarantee."]},
        "derived_from": ["graph/patterns/feature-enable-p3-cell38-dtv-swizzle.json (graph-recovery-pattern/1)",
                         "graph/edits/feature-enable-p3-cell38-dtv-swizzle.json:edges"],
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
        "compensation": {"edit": None, "rule": "restore the setProblem USO mode and key or each member's mode",
                         "node_ids": ["USO", "ROW_UNIFORM", "COL_UNIFORM"], "edge_ids": []},
        "needs": [], "unpriced": True,
        "expected_recovery": {"sign": "correctness only", "magnitude": "fresh-object behavior; no latency claim",
                              "regime": {"preference": "return to -1 on a reused C++ object"}},
        "costs": {"host": "two saved integers per single object; vector and O(group size) copy for groups",
                  "device_instructions_added": 0, "workspace_bytes": 0, "packing_bytes": 0, "extra_launches": 0},
        "evidence": [],
        "qualification": qualification(
            "gfx1201: single-object reset restored fresh default bytes and key on 12/12 discriminating "
            "cases. Grouped state returned to [1,2].", ["notes/uso-column-mode.md:800-831"],
            discriminating_cases=12, single_cases=12, grouped_modes=[1, 2]),
        "verification": {"source": "graph/edits/codex-handoff-qualification.json:measured_delta; " + HANDOFF_REFRESH,
                         "result": "12/12 single cases discriminated again on the clean E1g build. "
                                   "Reproduced on all three gfx1201 tips, 43/43 tuning-store tests each. "
                                   "Grouped preference reset checks state, not D bytes."},
        "limits": ["Grouped state is not grouped GPU equivalence. No performance claim."],
        "handoff": {"status": "Common correctness prerequisite after mode 2.",
                    "commits": ["054fadc91aa", "3d1da8200b1"], "patch_series": HOST_SERIES,
                    "note": ["handoff/column-mode.md"], "gaps": []},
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
               "measured_recovery_use": ("catalogue only; not priced" if p.get("kind") == "correctness"
                                         or p["trigger"].get("edit") is None else
                                         "reported only; pattern_lookup ranks by the graph's own "
                                         "prediction on the cell"),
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
