# uso session status

Phase: RESEARCH

## Done
- **Q1 answered** (source, cited): USO is an existing, publicly exposed hipBLASLt mode
  (`HIPBLASLT_MATMUL_DESC_UNIFORM_SUMMATION_ORDER_EXT=105`, handle setter, ext GemmPreference).
  Documented contract (hipblaslt.h:442) = row AND column equivalence, within-run. One shared gate
  at selection + launch (ContractionSolution.cpp:7122-7369). Acts on gfx1201 purely by clamping
  StaggerU/Mapping/StrideShift to 0 (:1705-1710) and steering the Stream-K grid.
- **Q2 answered** (measured): with USO off, **every** gfx1201 solution breaks exactly one axis
  (780/780 at 4096x2048x4096; 589 col / 191 row; none breaks both, none safe on both). With USO on,
  100% uniform on both axes in all 8 dtype x layout cells. USO **refuses nothing** on gfx1201.
  Layout picks the axis (TN -> columns, TT -> rows). 16 tokens already uniform without USO;
  >=256 tokens fully broken.
- **Q3 answered** (source + measured): 19-token refusal taxonomy; origami's 8 stagger-free
  conditions; consolidated per-parameter verdict table. Control experiment proves **StaggerU is the
  whole mechanism** on gfx1201 (TENSILE_FIXED_STAGGERU=0 with the mode OFF reproduces USO-on
  exactly). Causal test: mapping 0 breaks rows only, mapping 1 columns only, first difference on the
  staggered axis's macro-tile boundary. **Closed-form predictor** (breaks iff stagger issued AND
  mapping matches AND ceil(N/MT_N) >= 2) scores **180/180**.
- Repo's RowUniformity gtest suite on gfx1201: 108 passed, 0 failed, 45 skipped.
- All harnesses, drivers, analysis scripts and result CSVs committed and pushed.

## Next
- Q4 perf A/B running (adaptive timing, ABBA, measured noise floor ~1%). Interim, llama3-8b-q:
  **+34% at 128 tokens, +2.5% at 512, +0.6% at 2048, +0.4% at 8192** - cost falls as token count
  rises, i.e. USO is most expensive exactly where it is least needed.
- Then `uso_gate_coverage.sh` for the fp8/int8 benchset strata (gate question only).
- Then Q5: combined policy, tying to su0-retune's SU0 cost.

## Blockers
- None.

## Last-updated
2026-12-15T21:30:00-06:00

Summary:
- Phase RESEARCH. Q1, Q2, Q3 fully answered and committed; Q4 measuring; Q5 next.
- Headline: USO already exists and its documented contract IS this phase's row/column target.
- With USO off every gfx1201 solution breaks one axis; with USO on, none. USO refuses nothing.
- StaggerU proven to be the whole mechanism; equivalence is now predictable in closed form.
- Emerging Q5 result: USO costs +34% at 128 tokens but ~0.4% at 8192, and buys nothing below 128.
