# STATUS: uso-column-mode

Phase: BUILD

## Done
- Reviewer corrections: 18/23 (not 22/23) applied to notes/graph-delta.md; predeclared checks recorded (notes/uso-column-mode.md §0).
- Implemented uso=2 column-only mode in hipBLASLt (host only): StaggerU kept, mapping forced to 0, gate admits mapping-0 stagger under mode 2; unit test added. Commit 2f5fb23f55e.
- Predictions P1-P5 committed before any measurement (notes/uso-column-mode.md §2, §5).
- Structural finding: on this build GSU 1->g is a runtime edit on the same code object (splitGSU=False masks GSU in kernel keys), correcting graph-delta §3.

## Next
- Finish own build (~/pt-build/uso-column-mode), unit tests, args probe, bitwise gates, ABBA parity, option B scoped build + test.

## Blockers
None.

## Last-updated
2026-12-16T00:11:07-08:00

Summary:
Phase BUILD: uso=2 column-only mode implemented and committed; full gfx1201 build running.
Predictions written before measuring (P1 null rewire = 0 exactly on heuristic cells; P2 = map0 gain on pins).
Option B predicted NOT to reach parity (+~20% best at g=8 on down128) but beat uso1.
Reviewer 18/23 correction applied.
