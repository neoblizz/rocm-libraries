# uso session status

Phase: RESEARCH

## Done
- **Q1 answered** from source: USO is an existing, publicly exposed hipBLASLt mode
  (`HIPBLASLT_MATMUL_DESC_UNIFORM_SUMMATION_ORDER_EXT=105`, handle setter, ext GemmPreference).
  Documented contract (hipblaslt.h:442) = row AND column equivalence, within-run. One shared gate
  at selection + launch (`uniformSummationOrderLaunchObstacle`, ContractionSolution.cpp:7122-7369).
  Acts on gfx1201 purely by clamping StaggerU/Mapping/StrideShift to 0 (:1705-1710).
- **Q3 static half**: complete 19-token refusal taxonomy with line cites. Split-K per se does not
  break equivalence; *atomic* split-K (GA 0/1 with GSU>1) does. No clause refuses on DepthU /
  tile size / WGM / LocalSplitU / epilogue dtype.
- **Q2 answered, measured**: new `bench/gfx1201/rowcol_equivalence_harness.cpp` (+ build and sweep
  scripts) tests both clauses explicitly, all layouts/dtypes, USO on/off, every algo.
  - Full 780-algo sweep (4096x2048x4096 f16 TN): with USO off **every** solution breaks exactly
    one axis (589 col, 191 row); none breaks both, none is safe on both. With USO on: 780/780
    uniform on both axes.
  - 8/8 dtype x layout cells: same partition; USO on = 100% uniform both axes.
  - USO **refuses nothing** on gfx1201 (refused count identical off vs on, every cell).
  - Layout picks the broken axis (TN -> columns 150/150; TT -> rows ~130/150), via StaggerUMapping.
  - Shape grid: at 16 tokens everything is already uniform without USO; at >=512 tokens the
    column clause fails on 150/150 solutions for every LLM projection shape.
- Repo's own RowUniformity gtest suite run on gfx1201: 108 passed, 0 failed, 45 skipped.
- Harnesses, sweep drivers and result CSVs committed; notes/uniform-summation-order.md written.

## Next
- Q3 causal confirmation: pin StaggerUMapping via TENSILE_FIXED_STAGGERU_MAPPING (clamp sits after
  the env override, ContractionSolution.cpp:1698-1710) and show mapping 0 vs 1 swaps the broken axis.
- Q4 perf: `bench/gfx1201/uso_perf_ab.sh` written (ABBA + measured noise floor, hipblaslt-bench
  --uniform_summation_order). Needs the GPU.
- Q5: relate USO cost to su0-retune's 7-20% small-batch SU0 cost and propose the combined policy.

## Blockers
- GPU currently in use by ANOTHER TENANT (hipblaslt-bench solution-index sweeps, not this session).
  Holding off on GPU work per the shared-machine rule; will retry. Not a hard blocker.

## Last-updated
2026-12-15T19:35:00-06:00

Summary:
- Phase RESEARCH. Q1, Q2 and the static half of Q3 are answered; Q4/Q5 need GPU time.
- Headline: USO already exists and its documented contract IS this phase's row/column target.
- Measured: with USO off every gfx1201 solution breaks exactly one axis; with USO on, none does.
- USO refuses no solution on gfx1201, so its only cost is the StaggerU=0 clamp (ties to su0-retune).
- Blocked only on shared-GPU contention from another tenant; perf A/B script is ready to run.
