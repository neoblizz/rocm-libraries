# uso session status

Phase: RESEARCH

## Done
- Read spec, decisions.md, repo/component AGENTS+CLAUDE guidance.
- **Q1 answered from source**: USO is an existing, publicly exposed hipBLASLt mode
  (`HIPBLASLT_MATMUL_DESC_UNIFORM_SUMMATION_ORDER_EXT=105`, handle setter, ext GemmPreference).
  Its documented contract (hipblaslt.h:442) is exactly row AND column equivalence, within-run.
  Enforced by one shared gate at selection + launch (`uniformSummationOrderLaunchObstacle`,
  ContractionSolution.cpp:7122-7369). Forces StaggerU/Mapping/StrideShift to 0 (:1705-1710)
  and steers the Stream-K grid.
- **Q3 (static half) answered**: full 19-token refusal taxonomy extracted with line cites.
  Key result: split-K per se does not break row equivalence; *atomic* split-K (GA 0/1 with GSU>1) does.
  No clause refuses on DepthU / tile size / WGM / LocalSplitU / epilogue dtype.
- Wrote notes/uniform-summation-order.md (Q1 + Q3-static).

## Next
- Q2 column half: no column-uniformity harness exists anywhere (only row_uniformity_harness.cpp).
  Build one; this is the main gap.
- Use TENSILE_DB bit 0x400000 refusal tally + HIPBLASLT_USO_BYPASS_REFUSALS (existing diagnostics)
  rather than writing a new sweep, to enumerate what USO refuses on gfx1201.
- Q4/Q5: perf cost of USO-on selection vs baseline; relate to su0-retune 7-20% small-batch cost.

## Blockers
- None.

## Last-updated
2026-12-15T18:40:00-06:00

Summary:
- Phase RESEARCH. Q1 + static half of Q3 answered from source with file:line cites; notes committed.
- Major finding: USO already exists and its documented contract IS this phase's row/column target.
- USO does not exclude StaggerU solutions; it clamps StaggerU to 0 at launch -> USO cost ~= SU0 cost.
- Gap: the column half of the contract has never been measured here; no column harness exists.
- Next: build column-uniformity harness, run existing USO refusal-tally diagnostic on gfx1201.
