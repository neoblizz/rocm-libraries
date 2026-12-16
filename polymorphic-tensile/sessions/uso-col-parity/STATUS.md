# STATUS: uso-col-parity

Phase: BENCH

## Done
- Read spec, project notes (uso-column-mode, uso-fp8-r2 §6, graph-delta, codex-remap-r2), reviewer `pt/codex-review-2` rounds 15 and 17.
- ORCHESTRATOR.md acknowledged: 06:20 (graph is the deliverable: graph-edit records under `graph/edits/`, graph-derived prediction before measuring) and 06:29 (every fix in two forms: patch series on `pt/handoff-<fix>` + handoff note, and a recovery pattern under `graph/patterns/`).
- Attribution (notes/uso-col-parity.md §1-2): of the five active column repairs, three fp8 kv-512 cells are class *over* (S 8 -> 16, +1.1..+1.7%). Two f16 10132 cells are class *under* (S 16/32 -> 8, +6.9/+8.3%), a structural wall, since S <= tiles0 for any column-safe order.
- Edit E1 (node StaggerU := ceil_pow2(S_ship) under uso=2 when that is below S_col): `tools/uso_col_parity.py` (selfcheck 0 failed; population: fires on 2,723 / 250,104 gfx1201 entries, all inside class over). Host rule in `ContractionSolution.cpp:1712-1758`, gtest `UsoColumnOnlyKeepsTheShippedStartCount` passes on the E1 library and fails on the merged one.
- Predictions committed before timing: notes/uso-col-parity.md §4, `graph/edits/uso-col-parity-e1-keep-start-count.json`, `graph/patterns/uso2-keep-start-count.json`.
- Merged uso=2 host libraries snapshotted (COL arm) before the E1 rebuild.
- Launch words: 40/40 (10 cells x OFF/COL/E1/OFFc) equal the committed predictions; one kernel per cell across arms. Column gates: COL and E1 uniform on all 10 timed solutions; D digests gate128 OFF=COL=E1, 10132 COL=E1, no non-finite outputs.
- Task 4 done (`989bc3fea55`): reviewer `codex_review_repeats --boundaries` 0 failed (10 at base), `codex_review_slots` 0 malformed strict (8 at base); mutation test 86/86, predictor 35/35, gate mutations 20/20; published summaries byte-identical.
- ORCHESTRATOR 06:42 (codex-review-2: S counts vs multiplicities, static population, E1/COL arithmetic) acknowledged and applied as annotations before scoring (note §3-§4, record `annotations`).
- Process-per-slot ABBA (hipblaslt-bench, 4 reps) scored: identical-launch controls miss their floor (gate128 E1/OFF -2.01%, 10132 kv2048 E1/COL +2.52%), so this method cannot resolve 1-2% effects; the predeclared fp8 rejection rule fires on it (recorded, not discarded).
- In-process method (uso-fp8-r2 harness; OFF ON X NUL palindromes inside one process, e1 and col libraries, alternating order): runner + fail-closed reducer committed before scoring (`16ae5b23a78`); probes: all 20 (cell, library) launch words equal the predictions. 3-rep scoring done; a 9+9-rep diagnostic on 10132 kv2048 showed the 3-rep A/A underestimates process-to-process spread (no library effect, z = -0.49), so all cells are being extended to 9 reps (decided after the 3-rep scoring; both reported).
- Reviewer round 63 (`[uso-col-parity] 46c50f5723a`: report accepted 24/30 damaged archives) fixed at `c74c061e9c1`: reviewer `codex_review_e1reader.py` now 0/30 accepted, positive passes; summary byte-identical; inproc test 55/55.

## Next
- Score the 9-rep in-process run; notes §6 measured-vs-predicted with both methods and floors; fill the graph records (edit + pattern).
- Patch series `pt/handoff-uso2-start-count` + handoff note; finalize.

## Blockers
- None.

## Last-updated
2026-12-16T07:17:31-08:00

Summary:
Phase BENCH: predictions committed (908e3dc289a) before E1 (d8dfa72072e); all launch words and column gates match predictions.
In-process timing (method committed 16ae5b23a78 before scoring) extending to 9 reps/library after a diagnostic showed 3 reps underestimate the A/A floor.
Reviewer round 63 fixed (c74c061e9c1): report now rejects 30/30 damaged archives (was 24/30 accepted). Task 4 done (989bc3fea55).
Next: score 9-rep run, notes §6 + graph records, handoff series pt/handoff-uso2-start-count, finalize.
