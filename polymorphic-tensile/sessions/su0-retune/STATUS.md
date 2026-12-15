# su0-retune

Phase: BENCH

## Done
- Task 0 VERIFIED (CPU: 6 variants byte-identical .s/.o/.hsaco/.co from distinct cache keys;
  HW: stagger env vars change output deterministically without changing kernel selection).
- Verified: 0 of 13928 gfx1201 solutions reach the runtime auto-stagger path, so the logic-side
  StaggerU is authoritative and a YAML conversion has full coverage.
- Noise floor: 0.68% (mean_us) / 1.91% (min_us) from identical-arm pairs.
- Task 1 / E3 DONE. Shipped SU=32 is 12.6-12.8% SLOWER than SU=0 at K=8192/16384 (15.5-18.7% on
  min_us), monotonic in stagger amount, flat within +-1% at K<=4096. Camping mechanism absent on
  RDNA4. Origami's numMT_K>64 refusal is correct and understates the benefit => Class 1 (30.6%)
  is a win to convert. Class-0 null control passes, validating the 26.2% exclusion. Stride sweep:
  origami's 128B shift recovers 5.4% of the 10.3% cost, but SU=0 beats every stride by 5.2% more.
- tools/su0_convert.py written (behaviour matched to upstream PR 17802's diff) and applied: 162
  gfx1201 logic files converted in place, 13195 StaggerU + 13231 Stride + 5378 Mapping + 12793
  shift fields zeroed, 13734 name tokens -> _SU0_SUM0_SUS0, zero residual non-zero stagger,
  --verify passes (KernelNameMin multiset unchanged).
- E2 report tool has a measurement-quality filter; needed because 21.7% of E2 runs have cv>20%
  (many benchset shapes run in 15-30 us and are launch-overhead bound on this box). An unfiltered
  first pass showed impossible +719% "regressions" that were single stalled runs, not stagger.

## Next
- IN FLIGHT: E2 sweep (~760/1572 runs) and the SU=0 candidate build (~/pt-build/su0-retune).
- Then: E1 row-uniformity probe (reuse clients/tests RowUniformity_pre_checkin with/without
  TENSILE_DISABLE_STAGGERU), Task 3 compensation search, Task 4 fairpair A/B, Task 5 report.

## Blockers
- none

## Last-updated
2026-12-15T14:10:05-08:00

Summary:
- E3 reverses the premise: on gfx1201 StaggerU COSTS up to 13-19% at long K and is flat elsewhere.
- Removal is therefore expected to be a net win, not a regression needing compensation.
- Candidate gfx1201 logic converted to SU=0 (verify clean); candidate library building now.
- E2 (550-shape library-wide A/B) ~half done; quality filter added after diagnosing stalled runs.
- Next: finish E2, E1 row-uniformity, then the fairpair A/B of the converted library.
