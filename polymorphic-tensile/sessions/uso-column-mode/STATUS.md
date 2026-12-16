# STATUS: uso-column-mode

Phase: BENCH

## Done
- Reviewer corrections (pt/codex-review): 18/23 (not 22/23) applied to notes/graph-delta.md; the four pinned timing solutions (10660, 10555, 9950, 10614) are now bitwise-gated; predeclared checks recorded (notes/uso-column-mode.md §0).
- uso=2 column-only mode implemented in hipBLASLt host code (StaggerU and stride shift kept, mapping forced to 0, gate admits mapping-0 stagger), with unit tests; own build; device library byte-identical to baseline (309/309 files).
- Args probe: col = same kernel, only mapping bits change, mapping 0: 16/16 heuristic cells (null rewire), 12/12 pins (= map0).
- Bitwise gates: col column-uniform 24/24 pinned runs + 16/16 heuristic, run-to-run identical, D(col)==D(map0) 24/24, D(col)==D(base) 16/16; rows break as predicted.
- Heuristic ABBA done: col at parity on 15/16 cells (one tiny-kernel noise cell under re-test); uso1 +23% (SLOT) / +16% (STRICT).
- Option B: scoped build shows GSU 1->g regenerates a byte-identical code object; both-axis bitwise gate passes at g=4/8/16.

## Next
- Pin ABBA, option B ABBA, extra reps on small-kernel cells; parity table; write-up; finalize-history.

## Blockers
None. (ORCHESTRATOR.md not present at this checkpoint.)

## Last-updated
2026-12-16T00:59:07-08:00

Summary:
Phase BENCH: uso=2 column-only mode implemented + committed; unit tests pass; device lib identical.
Bitwise column gate passes on every timed solution (pins 24/24, heuristic 16/16), StaggerU on.
Heuristic cells: col == base launch and bits (null rewire); timing at parity on 15/16, uso1 +16-23%.
Option B: GSU 1->g is runtime-only (same code object); both-axis gate passes; timing running.
Reviewer corrections applied (18/23; pinned solutions gated; predeclared checks pending timing).
