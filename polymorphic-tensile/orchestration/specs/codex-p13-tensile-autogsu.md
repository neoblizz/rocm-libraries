# @NAME@ (relaunch): resolve automatic GSU for exact keys in the planner

Your Track A scope closed at `baa1a6eb514` (DONE). This relaunch reopens the session for **one gated product
change**. Set Phase to `AUTO-GSU` in STATUS. Everything in the original Track A spec
(`orchestration/specs/codex-p13-tensile.md`) still applies: branch `pt/p13-tensile`, merge-only history,
CONTRACT ownership, confidentiality, disk rules, CPU only.

## Why

Review-13 R255: **none of E1c's 113 timing-rule wins can pass through the stock planner and verifier** for the
measured GSU edit. Every win the verifier admits (31 GA3 removals and 1 GA3 addition) is an incumbent with
`GlobalSplitU: -1` (automatic). `OptGraph/enumerate.py:_candidates` refuses those: "Runtime calculateAutoGSU
requires launch hardware and problem". For an exact key, however, the hardware and the problem *are* known. The
North Star edit, "turn split-K off where the tuned choice is wrong at that size", is therefore unreachable for
auto-split incumbents today. (Track C's E2 currently works around this by specializing its planner input auto -> 2.
That is a test scaffold, not product behavior.)

## Task

For an incumbent with `GlobalSplitU == -1` on an exact problem key, resolve the runtime split exactly as
`ContractionSolution::calculateAutoGSU` (`tensilelite/src/ContractionSolution.cpp`, from line 1815 at
`04ea93860a3`) does for the bound hardware profile. Then propose the GSU edit from that resolved value, exactly as
for an explicit split: removal to 1 when it is > 1, addition to 2 when it is 1.

1. **Exactness.** Port the function to Python step by step: `getNumWorkGroups`, both GSU limits,
   WorkgroupNumberCheck, GlobalSplitUCheckMinK, the MBSK synchronizer check, the launch-grid limit and the final
   clamp. Cite every constant by file:line. If any input is not determined by the logic, the exact key and the
   hardware profile (for example grouped GEMM, Stream-K, an unknown CU count or an unbound synchronizer
   constant), keep today's "unresolved" behavior for that case.
2. **Ground truth.** The E1b witnesses at `ba0e25cf448:polymorphic-tensile/graph/codex-sweep12p/e1b-freeze.json`
   (`rows[i].witness[S|T].stages[].launch`) imply the runtime split of every exposed auto-split row: S global X
   over T global X when T runs GSU 1. Your resolved value must equal it on every such row. These rows are unit-test
   fixtures only, never evidence for a performance claim. Add edge cases too: zero workgroups, MBSK not fitting,
   the grid limit, small K and batch > 1.
3. **Contract.** No schema change. `from` carries the resolved integer. Record the derivation where the CONTRACT
   already allows provenance (for example `derived_changes`, or a documented existing field) so that the record
   distinguishes a resolved-automatic split from an explicit one and logical edit IDs stay stable and unique.
   - Explicit-split outputs must stay byte-identical (rerun the M3 dry runs).
   - Show that B and C accept the new records unchanged: run the integrated CLI on a real gfx942 logic file, and
     on the eight E2 exact inputs *without* specialization. The stock planner must now emit the same GSU 2 -> 1
     edits that E2's specialized inputs produced; byte-compare them except for the provenance marker.
4. **Safety.** Verification still gates every delivery, so new candidates cannot ship without measured wins.
   State the behavior change for auto-split incumbents in the README and in CONTRACT terms; do not edit CONTRACT
   yourself (steering does).
5. **Tests.** Add masked CPU tests to your suite. Post the merge candidate in STATUS Next. Review-13 gates it, then
   steering merges.

## Deadlines

- "Not feasible" with the reason by 14:30 (for example, an input that cannot be bound exactly).
- Merge candidate by 15:30; DONE with a clean history audit by 17:30.
