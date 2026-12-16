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

## Next
- ABBA timing OFF/COL/E1 + cross-library A/A (running under gpu-lock); score with `tools/uso_col_parity.py report`.
- Patch series `pt/handoff-uso2-start-count` + handoff note after measurement; fill measured fields of the graph records.

## Blockers
- None.

## Last-updated
2026-12-16T06:45:40-08:00

Summary:
Phase BENCH: predictions committed (908e3dc289a) before E1 (d8dfa72072e); 40/40 launch words and all column gates match predictions.
E1 = keep the shipped K-start count under uso=2; fires on 2,723 of 250,104 gfx1201 entries (static estimate), class over only.
Task 4 done (989bc3fea55): reviewer checkers 0 failures; 86 mutation cases. Reviewer 06:42 annotations applied before scoring.
Next: score ABBA timing vs predictions, graph records, handoff series pt/handoff-uso2-start-count, finalize.
