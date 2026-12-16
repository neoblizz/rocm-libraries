# STATUS: uso-column-mode

Phase: BENCH

## Done
- Reviewer corrections (pt/codex-review): 18/23 (not 22/23) applied to notes/graph-delta.md; the four pinned timing solutions (10660, 10555, 9950, 10614) are now bitwise-gated; predeclared checks recorded (notes/uso-column-mode.md §0).
- uso=2 column-only mode implemented in hipBLASLt host code (StaggerU and stride shift kept, mapping forced to 0, gate admits mapping-0 stagger), with unit tests; own build; device library byte-identical to baseline (309/309 files).
- Args probe: col = same kernel, only mapping bits change, mapping 0: 16/16 heuristic cells (null rewire), 12/12 pins (= map0).
- Bitwise gates: col column-uniform 24/24 pinned runs + 16/16 heuristic, run-to-run identical, D(col)==D(map0) 24/24, D(col)==D(base) 16/16; rows break as predicted.
- Heuristic ABBA done: col at parity on 15/16 cells (one tiny-kernel noise cell under re-test); uso1 +23% (SLOT) / +16% (STRICT).
- Option B: scoped build shows GSU 1->g regenerates a byte-identical code object; both-axis bitwise gate passes at g=4/8/16.
- Option B timing (2 cells): no g at parity; g=4 is -17%/-33% vs uso1 (+11.5..+22% vs base); g=8/16 fall off a cliff (+79..+134% vs base) that the cost model missed. The factor-2 traffic correction was committed before the data was read.
- ORCHESTRATOR.md acknowledged (entries 00:07 to 01:06). Done: grouped [2,1]/[1,2] dominance fix + test; uso_predictor accepts col0; testing_matmul counts only promised axes; ext doc/CLI help/int tuning-cache key; timestamped corrections (option B factor 2, universal exclusion dropped, P2 scope, S ratio not a time delta, P4 row break possible not guaranteed, graph-delta 135/175 + su_stride default + 4096/512 null SD); gate summary requires all repeats; 2SE bands labelled noise diagnostics; build diff one level down; §5.3 .dat diff corrected; P5(d) bits marked untested.

## Next
- Finish pin ABBA; install the resume/UID fix in uso_col_bench.sh after it; rebuild and unit-test the uncommitted library fixes, then commit; b8rt axis gate; parity table; finalize-history.

## Blockers
None. History cleanup of PROMPT.md (tracked in bc22ec7b5f4, untracked in bc7b4815f29) is left to the orchestrator; no force-push done.

## Last-updated
2026-12-16T01:10:55-08:00

Summary:
Phase BENCH: uso=2 column-only mode implemented; unit tests pass; device lib identical.
Bitwise column gate passes on every timed solution (pins 24/24, heuristic 16/16), StaggerU on.
Heuristic cells: col == base launch and bits; timing in-noise on 15/16, uso1 +16-23%.
Option B: same code object; both-axis gate passes; best g=4 is +11..22% vs base, -17/-33% vs uso1.
ORCHESTRATOR.md acknowledged; review items addressed in notes and scripts; pin timing running.
