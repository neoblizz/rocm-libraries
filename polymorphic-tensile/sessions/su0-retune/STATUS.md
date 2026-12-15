# su0-retune

Phase: BENCH

## Done
- Task 0 VERIFIED (CPU + HW). Task 4(a) DONE: converted library builds; all 152 .co code objects
  byte-identical to the shipped build (whole-library proof the conversion changes no device code).
- Task 1 / E3: on a saturated M=N=4096 square GEMM, the stagger COSTS 12.6-12.8% at numMT_K>=128
  and is flat at numMT_K<=64. Class-0 null control passes.
- Task 1 / E1: stagger is run-to-run deterministic; it does break row uniformity (16/8/1 distinct
  rows for SU 32/8/0), solution-dependent.
- Task 2 / E2: no detectable aggregate change (+0.42% +- 0.41%, inside 2 sigma) over 111 Class 2/3
  shapes; reproducible wins/regressions balanced; no predictor (narrow-N hypothesis rejected).
- Task 4(b) MAJOR CORRECTION: on real LLM traffic, removing StaggerU COSTS 7-20%, concentrated at
  small batch (M=16 +17%, M=128 +20%, M=512 +7%, M=2048 -0.3%, M=8192 +1.4%). Confirmed as a true
  stagger effect, not a build artifact: two-library fairpair +6.81% vs same-binary env lever
  +7.92%, per-shape correlation r=+0.892, same solution selected in all 70 groups.
  => The spec's goal (blanket SU=0 with no regression) is NOT achievable on gfx1201 as specified.
     E3's "removal is free" framing was over-generalised from one saturated regime and is corrected
     in notes/su0-retune.md.
- data/su0_decisions_gfx1201.csv now carries regime-dependent decisions, not one blanket rule.

## Next
- Task 3 (running): enumerate candidate solutions for the 10 worst LLM regressors to see whether a
  replacement recovers the loss, and at what measurement cost vs brute force.
- Task 5 final report + Proposed-changes section.

## Blockers
- none. GPU shared with the sibling batch-invariance session; all sweeps resumable.

## Last-updated
2026-12-15T15:30:48-08:00

Summary:
- CORRECTION: removing StaggerU is NOT free on gfx1201 -- it costs 7-20% on small-batch LLM inference shapes.
- Verified as a real stagger effect (two-library fairpair vs same-binary env lever agree at r=0.892, no selection change).
- StaggerU is regime-dependent: costs 12.8% on saturated square GEMMs, worth 7-20% at low batch occupancy, neutral in between.
- Whole-library proof stands: converting all 13195 StaggerU fields leaves every device code object byte-identical.
- Task 3 (compensation search for the regressing shapes) running; then the final report.
