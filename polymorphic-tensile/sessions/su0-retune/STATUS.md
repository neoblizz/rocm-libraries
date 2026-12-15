# su0-retune

Phase: BENCH

## Done
- Task 0 VERIFIED both sides (CPU: 6 variants byte-identical .s/.o/.hsaco/.co with distinct cache
  keys; HW: stagger env vars change output deterministically without changing kernel selection).
- Extra verified finding: no gfx1201 shipped solution (0 of 13928) hits the runtime auto-stagger
  path in ContractionSolution.cpp:1624 (needs persistent+StreamK+WGM==0), so the logic-side
  StaggerU is authoritative and a YAML conversion has full coverage.
- Noise floor measured: identical arms differ <=0.68% on mean_us, <=1.91% on min_us. mean_us is
  the primary metric; a result counts only if both metrics agree in sign and clear ~1%.
- Task 1 / E3 DONE (36 jobs x 7 repeats, ~8 min GPU, solution pinned to 10421 so the kernel is
  held fixed). HEADLINE: the channel-camping mechanism does NOT exist on gfx1201. Shipped SU=32
  is 12.6-12.8% SLOWER (mean_us; 15.5-18.7% on min_us) than SU=0 at K=8192 and K=16384, monotonic
  in the stagger amount, and flat (within +-1%) at K=1024/2048/4096. Origami's "no stagger above
  numMT_K 64" rule is correct and understates the benefit, so Class 1 (30.6%) is a WIN to convert,
  not a risk. Class-0 null control passes (+0.60%/-0.39%), validating the 26.2% exclusion.
  Stride sweep: origami's 128B shift recovers 5.4% of the 10.3% the stagger costs, but SU=0 still
  beats every stride by a further 5.2%.
- notes/su0-retune.md written up through E3; tools and compact CSVs committed under bench/gfx1201/.

## Next
- E1 remainder (row-uniformity probe) then Task 2 = E2: 550-shape library-wide A/B via
  TENSILE_DISABLE_STAGGERU=1, per-class and per-stratum deltas.

## Blockers
- none

## Last-updated
2026-12-15T13:47:05-08:00

Summary:
- E3 result reverses the premise of the retune: on gfx1201 StaggerU COSTS up to 13-19% at long K and is flat elsewhere.
- So removing StaggerU is expected to be a net win, not a regression to be compensated.
- Class-0 (26.2%) clamp model validated on HW; Class-1 (30.6%) origami exclusion validated and is a win.
- Noise floor 0.7% (mean_us); every claim requires mean_us and min_us to agree in sign.
- Next: E2, the 550-shape library-wide A/B, to test whether E3 generalises beyond one tile/dtype.
