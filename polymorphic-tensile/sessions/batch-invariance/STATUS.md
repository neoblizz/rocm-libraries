# batch-invariance

Phase: RESEARCH

## Done
- Read phase-1 notes (staggeru, baseline-gfx1201, param-graph) + hipBLASLt USO code path.
- Key code finding: hipBLASLt already ships a uniform-summation-order (USO) mode
  (HIPBLASLT_MATMUL_DESC_UNIFORM_SUMMATION_ORDER_EXT), and it clamps the resolved StaggerU to 0
  (ContractionSolution.cpp:7322-7334). USO = row uniformity WITHIN one launch, not across M.
- New tool: bench/gfx1201/invariance_harness.cpp (+ build script) -- pinned solution index,
  per-row hashes for arbitrary rows, --uso, --list (valid solutions per problem), --time.
  Builds and runs; reproduces phase-1 row0 hashes exactly (M=128 -> ce67fd19...).
- Smoke result: at M=128 USO keeps the same solution (10613) but changes every row hash
  => direct evidence the shipped StaggerU=32 is what moves the bits.
- tools/sig_parse.py: parses solution names into summation-order signature fields.
- Enumerated gfx1201 f16 TN solutions for K=N=4096: ~780 valid per M; only 12 distinct
  signatures, and the ONLY varying fields are DepthU {16,32,64,128,192,256} and GSU {1,-1(auto),8}.
  MI=16x16x1, LSU=1, TPS=None, IU=1, WS=32 for all.

## Next
- Build the resumable plan-driven sweep runner; run H1 (pinned solution x many M x stagger on/off).
- Then H2 (DepthU pairs), H3 (GSU auto/8), H4 (wvSplitK M=1).

## Blockers
- none

## Last-updated
2026-12-15

Summary:
- Phase: RESEARCH. Harness built and validated against phase-1 hashes.
- hipBLASLt already has a uniform-summation-order mode that forces StaggerU=0; it is the natural hook.
- gfx1201 f16 solution space has only 12 summation-order signatures; DepthU and GSU are the only varying fields.
- Next: run H1/H2 experiments under the GPU lock in short batches.
- Nothing pushed yet.
