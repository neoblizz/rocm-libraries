# STATUS: uso-column-mode

Phase: DONE

## Done
- Reviewer corrections: 18/23 (not 22/23) in notes/graph-delta.md, plus a pointer there to the later corrections (135/175 flips, su_stride default, 4096/512/4096 is a loss, not parity). The four pinned timing solutions are bitwise-gated. The three predeclared checks are reported per rep with null and mean/min sign (notes/uso-column-mode.md §4.2).
- Task 1, the column-only mode `uniform_summation_order = 2`: host and attribute change in hipBLASLt, expressed as the StaggerUMapping-driver rewire (StaggerU and stride shift kept, mapping forced to 0). Device library byte-identical (309/309).
- Review follow-ups:
  - Grouped GEMM resolves from its most restrictive member.
  - The grouped C launch cache keys on the effective mode.
  - The tuning-cache key stores the int mode (0..2).
  - Strict uniform-check counting is limited to the promised axes, in the bench and in gtest.
  - CLI and ext docs updated.
- Unit tests: 171 passed on the final build (aux, tuning store/cache, uniform check, row-uniformity incl. UsoColumnOnlyKeepsStaggerOnMappingZero and UsoGroupedMixedModesTwoSidedDominates, grouped matmul/reuse).
- Task 2, bitwise gates on every timed solution (exact repeat IDs and pinned algo required):
  - col is column-uniform 24/24 on the pins and 16/16 heuristic, and run-to-run identical.
  - D(col)==D(map0) 24/24; D(col)==D(base) 16/16.
  - Rows are reported for the record: they can break but are not guaranteed to.
- Task 3, ABBA parity with noise floor:
  - Heuristic cells: col is the same launch as base; timing in-noise on 15/16, and kv/128 is unresolved by timing (null SD ~20%). uso1 costs +16% to +24%.
  - Pins: col faster on 6, in-noise on 3, slower on 3 (idx 10555 at 512 tokens: +3% to +12%).
  - The misses are explained from the graph (spread vs shared-panel reuse), with the next minimal edit (S cap) proposed but not run.
- Task 4, option B:
  - The scoped build makes the same code object at GSU 4/8/16, and both axes are bitwise uniform.
  - Timing: g=4 is +11% to +14% vs base and -14% to -33% vs uso1. g=8 and g=16 hit a cliff the model missed.
  - The factor-2 traffic correction was committed before the data was read.
  - The b8rt bytes were closed independently by pt/codex-review round 20.
  - P6 (GSUC=1 at g=4): launch, CPU and gate predictions held; the timing prediction was falsified (in-noise). The residual gap at g=4 equals the reduction traffic r(4).
  - Compared with pt/codex-remap; no duplication.
- ORCHESTRATOR.md acknowledged; every entry through 2026-12-16T01:40 addressed in notes, scripts or library code, or explicitly scoped (notes §5.8).
- finalize-history output (`polymorphic-tensile/orchestration/finalize-history.sh uso-column-mode`, report mode, no --fix):
  `pt/uso-column-mode tip=07c75f1a175 contains_old_base=no host_hits_in_history=0`

## Next
- None for this session. Open follow-ups, recorded in the notes and not run:
  - S-cap rule for mode 2 on 512-token mapping-1 pins (§4.3).
  - g=2 for option B (§5.7).
  - Per-kernel split of the g>=8 cliff on a host with a working profiler (§5.4).

## Blockers
- None. Still for the orchestrator: commit bc22ec7b5f4 tracked the launch PROMPT.md, which has account identifiers. It was untracked in bc7b4815f29, but its history needs the orchestrator's cleanup. No force-push was done.

## Last-updated
2026-12-16T01:46:20-08:00

Summary:
Phase DONE: uso=2 column-only mode committed in hipBLASLt; 171 unit tests pass; device library identical.
Column clause bitwise-gated on every timed solution (pins 24/24, heuristic 16/16), StaggerU kept on.
Heuristic: col == base launch; pins: 6 faster, 3 in-noise, 3 slower (idx 10555 at 512 tokens, +3..+12%).
Option B: same code object, both axes uniform; best g=4 is +11..14% vs base (= reduction cost), -14..-33% vs uso1.
Reviewer and orchestrator items addressed; finalize-history: no old base, 0 host hits.
