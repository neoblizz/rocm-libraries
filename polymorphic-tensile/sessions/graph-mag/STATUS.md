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

## Reviewer items (codex-review-3)
- R4 host name: removed from this file; the commit that introduced it needs the coordinated rewrite (Blockers).
- R4 runner: fixed (driver v2, above). R4 harness: claims from the ID set are timing only; VALID is a
  sampled check, not bitwise; pins bound by index + kernel name + PROV + same-hold probe.
- R4 design check: pinning historical inputs and failing closed on malformed rows: in progress.
- R3 edge metadata (camping/span/split/launch/reduction): to reconcile, forecasts unchanged.
- R2 (kernel-disjoint vs problem-disjoint): kernel-overlap analysis of ID incumbents vs evaluation rows
  will be reported as a declared secondary analysis.

## Coordination (for pt-codex-graph-2)
- My identification set is data/graph_mag_idset_gfx1201.csv on pt/graph-mag: 16 weight shapes (M,K):
  (8960,1536) (10240,2560) (8192,3072) (14336,3584) (11008,4096) (5120,5120) (13824,5120) (14336,5120)
  (6144,6144) (24576,6144) (20480,7168) (3072,8192) (1536,8960) (4096,11008) (5120,13824) (5120,27648),
  TN, N in {16,64,128,224,448,2048}, f16/bf16/fp8/bf8 on gfx1201. Please pick different shapes.
- I have not read codex-graph-2's predictions; I will only after my evaluation predictions are frozen.

## Next
- Timing (driver v2, both processes) -> cells -> blind score of the frozen phase-1 predictions -> fit.
- Freeze the evaluation predictions (sha256 committed) before scoring them against zero.

## Blockers
- [orchestrator] Finalization only: base 6b6fb711d5e has five inherited host-name lines, and my commit
  9cf188e1c55 added one more (sessions/graph-mag/STATUS.md; removed at the tip, still in history).
  Please include 9cf188e1c55 in the coordinated content-preserving rewrite; I do not force-push.

## Last-updated
2026-12-16T12:24:40-08:00

Summary:
- Phase BENCH: ID set + protocol predeclared; probes 108/108; phase-1 predictions frozen before timing (d2d1e99a1d7).
- Driver v2 after codex-review-3 R4 (PROV hashes, same-hold probe binding, EXIT, busy refusal); v1 timing set aside unparsed.
- Next: timing both processes, then cells, blind score, fit; freeze eval predictions before scoring.
- Orchestrator: history rewrite needed for base 6b6fb711d5e (5 hits) and 9cf188e1c55 (1 hit, STATUS.md).
- No ORCHESTRATOR.md yet; codex-graph-2 predictions not read.
