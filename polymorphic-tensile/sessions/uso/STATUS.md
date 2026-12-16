# uso session status

Phase: RESEARCH

## Done
- **Q1 answered** (source): USO is an existing, publicly exposed hipBLASLt mode
  (`HIPBLASLT_MATMUL_DESC_UNIFORM_SUMMATION_ORDER_EXT=105`, handle setter, ext GemmPreference).
  Documented contract (hipblaslt.h:442) = row AND column equivalence, within-run. One shared gate
  at selection + launch (ContractionSolution.cpp:7122-7369). On gfx1201 it acts purely by clamping
  StaggerU/Mapping/StrideShift to 0 (:1705-1710).
- **Q3 static half**: complete 19-token refusal taxonomy with cites. Split-K per se does not break
  equivalence; *atomic* split-K (GA 0/1 with GSU>1) does. No clause refuses on DepthU / tile size /
  WGM / LocalSplitU / epilogue dtype.
- **Q3 analytical half**: extracted origami::select_staggerU's 8 closed-form stagger-free
  conditions (origami.cpp:618-829). Batched GEMMs never stagger; the out_staggerU<=2 exit explains
  the measured 16-token uniformity from source. SUM 0=M, 1=N confirms the row/col mechanism.
- **Q2 answered, measured** via new `bench/gfx1201/rowcol_equivalence_harness.cpp`:
  - 780-algo sweep (4096x2048x4096 f16 TN): USO off -> **every** solution breaks exactly one axis
    (589 col, 191 row); none breaks both, none safe on both. USO on -> 780/780 uniform both axes.
  - 8/8 dtype x layout cells: same partition; USO on = 100% uniform. USO **refuses nothing**.
  - Layout picks the broken axis (TN -> columns; TT -> rows).
  - Shape grid: 16 tokens already uniform without USO; >=512 tokens the column clause fails on
    150/150 solutions for every LLM projection shape.
- Repo's RowUniformity gtest suite on gfx1201: 108 passed, 0 failed, 45 skipped.

## Next
- Queued on the GPU lock (another session holds it; cooperating via gpu-lock.sh rather than
  interleaving, since their sweep is timing-sensitive):
  `uso_mechanism.sh control` (decides whether StaggerU is the WHOLE mechanism - currently the one
  open question), then `threshold`, then `mapping` causality.
- Then Q4 perf: `bench/gfx1201/uso_perf_ab.sh` (ABBA + measured noise floor).
- Then Q5: combine with su0-retune's SU0 cost (geomean +6.8%/+7.9%; +14-20% at 16-128 tokens,
  ~0% at >=2048) and propose the policy.

## Blockers
- None hard. GPU is held by another session's timing-sensitive sweep; my work is queued on the
  shared lock and will run when it releases.

## Last-updated
2026-12-15T20:05:00-06:00

Summary:
- Phase RESEARCH. Q1, Q2 and both halves of Q3 answered; Q4/Q5 queued on the shared GPU lock.
- Headline: USO already exists and its documented contract IS this phase's row/column target.
- Measured: with USO off every gfx1201 solution breaks exactly one axis; with USO on, none does.
- USO refuses nothing on gfx1201, so its only cost is the StaggerU=0 clamp (ties to su0-retune).
- Emerging Q5 insight: USO is most expensive exactly where it is least needed (small token counts).
