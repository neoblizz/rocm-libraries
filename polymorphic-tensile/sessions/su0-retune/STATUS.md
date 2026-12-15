# su0-retune

Phase: BENCH

## Done
- Read phase-1 results (staggeru.md, baseline-gfx1201.md) and harness docs.
- Task 0(a) VERIFIED, extended beyond phase 1: six TensileLite variants differing only in
  StaggerU/StaggerUStride/StaggerUMapping produce byte-identical .s, .o, .hsaco AND linked .co.
  Four of them have distinct generator cache keys, so this is four independent generations, not a
  cache collapse. Baseline-against-itself control passes. Difference is confined to
  TensileLibrary.yaml (staggerU / staggerUMapping / staggerStrideShift / name / UID).
- Task 0(b) VERIFIED on hardware: TENSILE_DISABLE_STAGGERU=1 == TENSILE_FIXED_STAGGERU=0 (bit
  identical), both differ from baseline, FIXED=8 gives a third value; all with the same selected
  solution (10421) and no rebuild. Every arm is bit-identical across 3 repeats and across
  processes => StaggerU is run-to-run deterministic, confirming staggeru.md section 2.2 on HW.
- notes/su0-retune.md created with Task 0 results.

## Next
- Task 1: E1 (remaining parts: row-uniformity probe, K sensitivity) and E3 (camping mechanism,
  numMT_K=64 boundary, stride-shift sweep, Class-0 null controls). Short batches under the GPU lock.

## Blockers
- none

## Last-updated
2026-12-15T13:31:17-08:00

Summary:
- Task 0 complete and VERIFIED on both sides; phase-1 headline survives, no replanning needed.
- New detail: StaggerUStride and StaggerUMapping are also codegen-inert, not just StaggerU.
- HW: stagger env vars change output deterministically without changing kernel selection => clean A/B lever for E2.
- StaggerU confirmed run-to-run deterministic on hardware (3 repeats x 5 arms, all stable).
- Next: Task 1 = experiments E1 + E3 under the GPU lock.
