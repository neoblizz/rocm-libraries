# su0-retune

Phase: BENCH

## Done
- Task 0 VERIFIED (CPU + HW). Also verified 0/13928 gfx1201 solutions reach the runtime
  auto-stagger path, so a logic-side conversion has full coverage.
- Task 1 / E3 DONE: the channel-camping mechanism does NOT exist on gfx1201. Shipped SU=32 is
  12.6-12.8% SLOWER than SU=0 at K=8192/16384 (15.5-18.7% on min_us), monotonic in stagger amount,
  flat within +-1% at K<=4096. Origami's numMT_K>64 refusal is correct and understates the
  benefit. Class-0 null control passes. Stride sweep: origami's 128B shift recovers 5.4% of the
  10.3% cost, but SU=0 beats every stride by a further 5.2%.
- Task 1 / E1 DONE: StaggerU is run-to-run deterministic in every arm of every experiment. It DOES
  break row uniformity, graded with the stagger amount (16 / 8 / 1 distinct rows of 4096 for
  SU 32 / 8 / 0 on solution 10555, first diff at a macro-tile boundary) but only for some
  solutions. So the honest justification for removal is row uniformity + shape/solution stability,
  NOT run-to-run determinism.
- Task 4(a) DONE: candidate library built from converted logic. 309 files both sides with
  identical name sets, ALL 152 .co code objects byte-identical, 143/155 .dat metadata changed.
  Whole-library proof that the conversion changes zero device code.
- Noise floor 0.68% (mean_us); claims require mean_us and min_us to agree in sign.
- Tools committed: su0_convert.py, su0_sweep.py, su0_analyze.py, su0_e2_report.py,
  su0_compensate.py, make_{e2,e3,fairpair}_jobs.py, run_e2.sh.

## Next
- E2 at 917/1572 runs, resumable, currently queued behind the sibling batch-invariance session
  on the GPU lock (working as intended; this session released it deliberately).
- Then Task 4(b) fairpair A/B (jobs generated, 332 shapes x 2 libraries), Task 3 compensation
  search on whatever strata actually regress, Task 5 final report.

## Blockers
- none (GPU is shared with the batch-invariance session; both are interleaving via gpu-lock.sh)

## Last-updated
2026-12-15T14:39:51-08:00

Summary:
- Headline: on gfx1201 StaggerU COSTS up to 13-19% at long K and is flat elsewhere, so removal is a win, not a regression to compensate.
- Whole-library proof: converting all 13195 StaggerU fields leaves all 152 device code objects byte-identical.
- E1: stagger is run-to-run deterministic; it breaks row uniformity (16/8/1 row groups for SU 32/8/0), solution-dependent.
- E2 at 917/1572 and resumable; fairpair A/B of the two built libraries is queued next.
- No blockers; GPU is being shared fairly with the sibling session.
