# batch-invariance

Phase: BENCH

## Done
- Tooling: invariance_harness.cpp (pin solution, per-row hashes, --uso, --list, --time, --policy),
  invariance_sweep.sh (resumable), make_h1h4_plan.py, analyze_invariance.py, policy_ab.sh,
  analyze_ab.py, policy_table.sh, h3_autogsu_probe.sh, pin_ab.sh, tools/sig_parse.py.
- H1 VERIFIED (stronger than stated): a pinned solution is batch-invariant across M=1..8192 even
  with the shipped StaggerU=32 live. Cause is structural: StaggerUMapping=0 takes WorkGroup0
  (KernelWriterAssembly.py:8532) = the tile coordinate along the output-feature axis, and the
  stagger clamp uses ceil(K/DepthU) -- neither depends on M.
- H2 VERIFIED: with uniform summation order on, 33 experiments spanning DepthU 16..256 and
  macro-tiles 16x16..256x256 all give the identical row hash. Macro-tile and DepthU are NOT in
  the summation-order signature. Signature written up in notes/batch-invariance.md section 4.
- H3: no StreamK and no LocalSplitU on gfx1201 f16 (all 782 solutions TPSN/LSU=1). GSU=-1 (auto)
  is M-dependent BY CONSTRUCTION (calculateAutoGSU uses numWGs, which includes the token
  dimension: ContractionSolution.cpp:1732-1760, getNumWorkGroups :1430) -- verified in code, and
  predicted to fire on the small-output shapes (llama3-*-kv, N=1024). Not yet triggered in a
  measurement; h3_autogsu_probe.sh is written and queued.
- H4 VERIFIED: M=1 and M=3 always take the handwritten wvSplitK path, a class of its own; it is
  the ONLY remaining break once USO is on (baseline-uso is bit-identical for all M=16..8192).
- Policy prototype works end to end: --uso 1 --policy gives one row hash for every M, 1..8192.
- Noise floor measured (40 cells, per-M band: 0.7-2.6% at M in {1,16,512,1000,2048,8192},
  but 14-25% at M in {3,100,128}).
- notes/batch-invariance.md drafted (sections 0-5 and 7-10 complete; 6 awaits the A/B).

## Next
- Finish the policy A/B (running in background, ~214 of 420 ABBA cells done), fill section 6.
- Run h3_autogsu_probe.sh on llama3-8b-kv to turn the H3 auto-GSU clause into a measured result.
- Run policy_table.sh (policy table + end-to-end invariance check over all 14 shapes).
- Run pin_ab.sh (the pin-one-solution-per-(N,K) policy variant, which pays no StaggerU cost).

## Blockers
- none

## Last-updated
2026-12-15

Summary:
- Phase: BENCH. H1/H2/H4 resolved and verified; H3 verified in code, measurement queued.
- Key correction: StaggerU does NOT break batch invariance; kernel selection does.
- The invariant class is huge (any Cijk with GSU=1), so the policy is a filter, not a pinned table.
- Interim A/B: policy costs ~1.65x at M=1-3 (avoiding wvSplitK), ~1.2x at M=16-128, ~1.02-1.06x at M>=512.
- All work committed and pushed to pt/batch-invariance.
