# su0-retune

Phase: BENCH

## Done
- Task 0 VERIFIED (CPU + HW); 0/13928 gfx1201 solutions reach the runtime auto-stagger path.
- Task 1 / E3 DONE: camping mechanism absent on gfx1201. Shipped SU=32 is 12.6-12.8% SLOWER than
  SU=0 at numMT_K 128/256 (15.5-18.7% on min_us), monotonic in stagger amount, flat within +-1%
  at numMT_K<=64. Origami's numMT_K>64 refusal is correct and understates the benefit. Class-0
  null control passes. Best stride (origami's 128B) still loses to SU=0 by 5.2%.
- Task 1 / E1 DONE: run-to-run deterministic in every arm; row uniformity IS broken by the
  stagger, graded 16/8/1 distinct rows for SU 32/8/0, but only for some solutions.
- Task 2 / E2 DONE (262 shapes, 2 repeats): aggregate geomean +0.42% +- 0.41%, INSIDE 2 sigma of
  zero; reproducible wins vs regressions balanced 24 vs 22; no predictor of which is which (the
  narrow-N hypothesis was tested and rejected, r=+0.013). Per-shape noise is 4.35% sd here, not
  the 0.68% big-shape floor, and the report now measures and states that itself.
- Task 4(a) DONE: candidate library built; all 152 .co code objects byte-identical to the shipped
  build, identical file-name sets, 143/155 metadata files changed. Whole-library proof.
- Deliverables committed: notes/su0-retune.md (through Task 2 + 4a), tools/su0_convert.py,
  data/su0_decisions_gfx1201.csv, bench/gfx1201/{su0_sweep,su0_analyze,su0_e2_report,
  su0_compensate,make_e2_jobs,make_e3_jobs,make_fairpair_jobs,run_e2}.py|sh, row_uniformity
  harness, and compact result CSVs under bench/gfx1201/results/.

## Next
- IN FLIGHT (chain3): Task 4(b) fairpair A/B of the two built libraries -- LLM traffic set first
  (420 runs), then the stratified benchset (1328), then Task 3 candidate enumeration.
- Then Task 5 final report + Proposed-changes section.

## Blockers
- none. The GPU is heavily contended with the sibling batch-invariance session; all stages are
  resumable and release the lock between <=280s batches, so contention costs wall-clock, not data.

## Last-updated
2026-12-15T14:56:19-08:00

Summary:
- Headline: on gfx1201 StaggerU costs 12.6-12.8% at long K and is statistically indistinguishable from free elsewhere.
- So removal is a win, not a regression to compensate; no selective policy is justified (no predictor exists).
- Whole-library proof: converting all 13195 StaggerU fields leaves every device code object byte-identical.
- E2 done (no detectable aggregate change); fairpair A/B of the two built libraries now running, LLM set first.
- No blockers; GPU shared fairly with the sibling session, all sweeps resumable.
