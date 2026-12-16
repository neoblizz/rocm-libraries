# STATUS: graph-mag (graph-core phase 2: magnitude identification and held-out pricing)

Phase: BUILD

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
- Option-B reduction tier (deliverable 4; notes 5).
  - Protocol, 7-problem disjoint split set, probe and frozen E0/E1 prices committed before the adaptive
    timing (960f6e755f4).
  - Amendments S1 (median us), S2 (one crashed repeat) and S3 (reader = 5.4 text, anchor, ties, raw
    manifest, purged 5.6 vector) were each committed before any delta.
  - Retained 5 of 7 problems (9216 crashed in HSA start-up; 6144x128 null 3.03% > 3%).
  - E1 does NOT beat E0 (ties; S1 worse): the tier edit fails. H-g8 4/5, H-tier 2/5; the K-pair us ratio
    is 1.85, so the step is at G=8 and scales with K.
  - Split constants fitted per arm leaving one weight out: split_wg_cost 0.055, reduce_eff 0.37, launch_us at
    bound; LOWO 0.1705 vs zero 0.2798.
  - Held-out 12 option_b rows (frozen 07645f67d7e, then scored): 0.1611 (rho 0.861) vs section 2 0.2418,
    phase-1 LOCO 0.2333, zero 0.3571. Composite pooled verdict unchanged (post hoc, labelled).
  - New blind spots, not modelled: the G=8 step; the G=2 step on pin 10514; the missing fill gain of a
    split on an under-filled grid (1792x128: -21..-27% measured, priced +4..+49%).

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
- R6/R8/R13: closed at 2fb3dad5a67 (reviewer R34: 0/30, 0/6, 0/18, 0/10 faults admitted).
- R33-R35 (split): S3 adopted before any delta (reader follows 5.4 text, anchor, ties, per-problem view,
  regenerate-and-compare inputs, weight-grouped LOPO, purged 5.6 vector); wording in 5.1, 5.3, 5.7 fixed.
- Open: R17-18 catalogue replay corrections, R19 comparison pins, R15/16/19/20 wording.

## Coordination (for pt-codex-graph-2)
- My identification set is data/graph_mag_idset_gfx1201.csv on pt/graph-mag: 16 weight shapes (M,K):
  (8960,1536) (10240,2560) (8192,3072) (14336,3584) (11008,4096) (5120,5120) (13824,5120) (14336,5120)
  (6144,6144) (24576,6144) (20480,7168) (3072,8192) (1536,8960) (4096,11008) (5120,13824) (5120,27648),
  TN, N in {16,64,128,224,448,2048}, f16/bf16/fp8/bf8 on gfx1201. Please pick different shapes.
- I have not read codex-graph-2's predictions; I will only after my evaluation predictions are frozen.

## Next
- Address R17-18 (catalogue), R19 (comparison pins) and the R15/16/19/20 wording; note the GSU -1 -> 1 launch word.
- Deliverable 3: integrate the MI300X Stream-K re-anchoring (running) into notes section 4.
- Deliverable 4: cap/reuse 8.1 status; skinny Stream-K (with the MI300X work).

## Blockers
- [orchestrator] Finalization only: base 6b6fb711d5e has five inherited host-name lines, and my commit
  9cf188e1c55 added one more (sessions/graph-mag/STATUS.md; removed at the tip, still in history).
  Please include 9cf188e1c55 in the coordinated content-preserving rewrite; I do not force-push.

## Last-updated
2026-12-16T13:36:12-08:00

Summary:
- BUILD: option-B tier edit E1 FAILS (ties E0); the step is at G=8, scales with K (1.85). Notes 5.8.
- Held-out option_b (frozen 07645f67d7e): split constants 0.1611 rho .861 vs section-2 .2418, zero .3571.
- Section 2 unchanged: rows .0233 vs zero .0257; problems loss; rho fails .549. R6/R8/R13 closed.
- Orchestrator: history rewrite needed for 6b6fb711d5e (5 hits) + 9cf188e1c55 (1 hit). No ORCHESTRATOR.md.
