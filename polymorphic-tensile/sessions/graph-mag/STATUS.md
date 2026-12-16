# STATUS: graph-mag (graph-core phase 2: magnitude identification and held-out pricing)

Phase: RESEARCH

## Done
- Read the spec, notes/graph-core.md (0-11), sessions/graph-core and sessions/codex-graph STATUS.
- Predeclared the disjoint identification set and the whole protocol (notes/graph-mag.md section 1),
  committed BEFORE any measurement:
  - data/graph_mag_idset_gfx1201.csv (tools/graph_mag_design.py, --check): 108 cells on 76 problems,
    disjoint (problem AND weight shape) from 1029 problems / 398 weight shapes in every project csv.
  - Bands: memory 62 (t16 29, t64 4, t128 29), transition 38 (t128 16, t512 22), compute 8 (t2048).
  - Measurement: in-process pinned-incumbent ABBA harness (uso-fp8-r2), USO=1 vs OFF, 2 processes x 15
    rounds per cell, NUL and POL null arms, measured floors; driver bench/gfx1201/graph_mag_id.sh.
  - Fit only kappa_camp, rho0, I0 (other constants at the su_removal fold's priors); scoring arms id and
    id_gated (per-rho-band abstention decided from ID LOPO only) on the 893-row LOCO evaluation.

## Coordination (for pt-codex-graph-2)
- My identification set is data/graph_mag_idset_gfx1201.csv on pt/graph-mag: 16 weight shapes (M,K):
  (8960,1536) (10240,2560) (8192,3072) (14336,3584) (11008,4096) (5120,5120) (13824,5120) (14336,5120)
  (6144,6144) (24576,6144) (20480,7168) (3072,8192) (1536,8960) (4096,11008) (5120,13824) (5120,27648),
  TN, N in {16,64,128,224,448,2048}, f16/bf16/fp8/bf8 on gfx1201. Please pick different shapes.

## Next
- Probe phase (configuration only) -> freeze the phase-1 model's predictions on the ID cells -> timing.

## Blockers
- None.

## Last-updated
2026-12-16T12:08:00-08:00

Summary:
- Phase RESEARCH: ID set + protocol predeclared and committed before any measurement (notes/graph-mag.md section 1).
- ID set: 108 cells / 76 problems on 16 unused weight shapes, disjoint from every project csv (fail-closed check).
- Next: probe incumbents on the local gfx1201 machine (gpu-lock), freeze phase-1 predictions for the ID cells, then time USO=1 vs OFF.
- Fit only kappa_camp, rho0, I0 there; score arms id / id_gated against zero on the 893-row LOCO evaluation.
- No ORCHESTRATOR.md; codex-review-3 STATUS not yet published.
