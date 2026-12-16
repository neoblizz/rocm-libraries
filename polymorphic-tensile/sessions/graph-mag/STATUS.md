# STATUS: graph-mag (graph-core phase 2: magnitude identification and held-out pricing)

Phase: BENCH

## Done
- Read the spec, notes/graph-core.md (0-11), sessions/graph-core and sessions/codex-graph STATUS.
- Predeclared the disjoint identification set and the whole protocol (notes/graph-mag.md section 1),
  committed BEFORE any measurement (9cf188e1c55):
  - data/graph_mag_idset_gfx1201.csv (tools/graph_mag_design.py, --check): 108 cells on 76 problems,
    disjoint (problem AND weight shape) from 1029 problems / 398 weight shapes in every project csv.
  - Bands: memory 62 (t16 29, t64 4, t128 29), transition 38 (t128 16, t512 22), compute 8 (t2048).
  - Measurement: in-process pinned-incumbent ABBA harness (uso-fp8-r2), USO=1 vs OFF, 2 processes x 15
    rounds per cell, NUL and POL null arms, measured floors; driver bench/gfx1201/graph_mag_id.sh.
  - Fit only kappa_camp, rho0, I0 (other constants at the su_removal fold's priors); scoring arms id and
    id_gated (per-rho-band abstention decided from ID LOPO only) on the 893-row LOCO evaluation.
- Probe phase (configuration only, on the local gfx1201 workstation under gpu-lock): 108/108 complete
  (data/graph_mag_probe_gfx1201.csv). Phase-1 model predictions for every ID cell frozen and committed
  before any timing (graph/edits/graph-mag-id-frozen.json, d2d1e99a1d7).
- codex-review-3 R4 adopted before any timing file was parsed: driver v2 (graph_mag_id.sh/2) binds every
  process to harness/library/device-library hashes (PROV), runs a configuration probe in the same lock
  hold as each timing process (must reproduce the frozen probe row), records EXIT status, refuses busy
  GPUs inside the lock, resumes only terminal files. tools/graph_mag_id.py parses the exact frame and
  `selftest` checks 26 corruptions are refused. The v1 timing files were set aside unparsed.

- Timing (driver v2, 2 processes x 108 cells, all EXIT 0, one build): 92 cells retained, 12 dropped by the
  predeclared null bound, 4 removed by amendment A1 (data/graph_mag_id_cells_gfx1201.csv).
- Blind test of the frozen phase-1 model on the 92 new cells: median |log| 0.0245 vs zero 0.0195 (rho 0.433,
  sign 0.95); priors 0.0329. Proxy and probe windows score the same (blind spot 2: no effect here).
- ID fit (only kappa_camp, rho0, I0): 0.169, 2.316, 8192 (I0 at its upper bound); LOPO 0.0193 vs zero
  0.0195; gate: memory band identified (LOPO 0.0249 vs 0.0359), transition and compute not.
- Held-out evaluation frozen (5f3004ab67b) then scored (graph/eval/graph-mag-scoreboard.json):
  pooled rows id 0.0233 vs zero 0.0257 (bootstrap interval includes 0); problem-weighted 0.022758 vs
  0.022456 (narrow LOSS); rho like-for-like anchored 0.54318 vs phase-1 0.55163, structure 0.54068 vs
  0.54931 (both FAIL the 0.549 bar); id_gated priced 488 rows 0.0504 vs zero 0.0740 but ties per problem
  (0.043586, 127 problems; the 488 include 63 non-memory and 134 zero prices); su_removal 0.0224 vs zero
  0.0246 (phase-1 LOCO 0.0295). Kernel-disjoint rows: 0.0258 vs 0.0254 (loss).
- Identification (deliverable 3, CPU): ws_probe_us, launch_us, split_wg_cost WEAK; sk_fixed_us and sk_tile_us
  confounded (|corr| 0.98); t_fixed_us identified (graph/eval/graph-mag-identification.json).

## Reviewer items (codex-review-3)
- R4 host name: removed from this file; the commit that introduced it needs the coordinated rewrite (Blockers).
- R4 runner: fixed (driver v2, above). R4 harness: claims from the ID set are timing only; VALID is a
  sampled check, not bitwise; pins bound by index + kernel name + PROV + same-hold probe.
- R4 design check: fixed (pinned git inputs, fail-closed classification, both axis orders; amendment A1).
- R3 edge metadata: reconciled (7dc10c5ed81); 432 frozen ID forecasts recompute identically.
- R2 kernel overlap: declared during acquisition, before parsing (notes 1.10); 484 of 893 rows share an ID
  incumbent (286 macro+index, 198 macro only); the win over zero is on those rows (0.0213 vs 0.0269);
  kernel-disjoint rows narrowly lose (0.0258 vs 0.0254).
- R15/R12 wording: corrected in notes 1.9 (timeline: freeze before v2 headers, amendments and 1.10 during
  acquisition, outputs after the last header), 2.1 (216 terminal, 208 parsed, A1 excluded before parsing)
  and 2.4 (rho both fail like-for-like; problems a narrow loss; gated arm ties per problem).
- R14: graph/eval/graph-mag-lopo-supplement.json (tools/graph_mag_lopo_supp.py): unrounded LOPO folds and
  predictions, reproduced against the published file first; compute-band rho 0.214 is a 2.4e-5 pp
  near-tie (0.132 from the 4-decimal values); per-problem LOPO loses (+0.001756). Not a replacement freeze.
- R11: SEs labelled local/nominal (notes 2.3); I0 at its bound in all 67 folds, not identified.
- R5: replay point documented (notes 2.2): code pinned by inputs.graph_core.sha256 = graph_core.py at
  d2d1e99a1d7; model_commit names the parent; the freeze is unchanged.
- R6/R8/R13 (parser packet binding, pinned amendments, pinned load_rows/forecast inputs): in progress.

## Coordination (for pt-codex-graph-2)
- My identification set is data/graph_mag_idset_gfx1201.csv on pt/graph-mag: 16 weight shapes (M,K):
  (8960,1536) (10240,2560) (8192,3072) (14336,3584) (11008,4096) (5120,5120) (13824,5120) (14336,5120)
  (6144,6144) (24576,6144) (20480,7168) (3072,8192) (1536,8960) (4096,11008) (5120,13824) (5120,27648),
  TN, N in {16,64,128,224,448,2048}, f16/bf16/fp8/bf8 on gfx1201. Please pick different shapes.
- I have not read codex-graph-2's predictions; I will only after my evaluation predictions are frozen.

## Next
- Land R6/R8/R13 hardening (selftests, reviewer fault tools, byte-identical regeneration of every output).
- Deliverable 3 report (identification, re-anchoring scope); deliverable 4 blind spots as frozen edits.

## Blockers
- [orchestrator] Finalization only: base 6b6fb711d5e has five inherited host-name lines, and my commit
  9cf188e1c55 added one more (sessions/graph-mag/STATUS.md; removed at the tip, still in history).
  Please include 9cf188e1c55 in the coordinated content-preserving rewrite; I do not force-push.

## Last-updated
2026-12-16T12:59:40-08:00

Summary:
- BENCH: ID set timed (92 kept); frozen phase-1 model loses there (.0245 vs zero .0195). ID triple .169/2.32/8192.
- Held-out (frozen 5f3004ab67b): rows .0233 vs zero .0257 (not decisive); problems .022758 vs .022456 (loss); rho fails.
- Gated arm: 488 rows .0504 vs .0740, ties per problem. R5/R11/R12/R14/R15 addressed; R6/R8/R13 in progress.
- Orchestrator: history rewrite needed for 6b6fb711d5e (5 hits) + 9cf188e1c55 (1 hit). No ORCHESTRATOR.md.
