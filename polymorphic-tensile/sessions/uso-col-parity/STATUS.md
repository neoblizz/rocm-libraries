# STATUS: uso-col-parity

Phase: BUILD

## Done
- Read spec, project notes (uso-column-mode, uso-fp8-r2 §6, graph-delta, codex-remap-r2), reviewer `pt/codex-review-2` rounds 15 and 17.
- ORCHESTRATOR.md acknowledged: 06:20 (graph is the deliverable: graph-edit records under `graph/edits/`, graph-derived prediction before measuring) and 06:29 (every fix in two forms: patch series on `pt/handoff-<fix>` + handoff note, and a recovery pattern under `graph/patterns/`).
- Attribution (notes/uso-col-parity.md §1-2): of the five active column repairs, three fp8 kv-512 cells are class *over* (S 8 -> 16, +1.1..+1.7%). Two f16 10132 cells are class *under* (S 16/32 -> 8, +6.9/+8.3%), a structural wall, since S <= tiles0 for any column-safe order.
- Edit E1 (node StaggerU := ceil_pow2(S_ship) under uso=2 when that is below S_col): `tools/uso_col_parity.py` (selfcheck 0 failed; population: fires on 2,723 / 250,104 gfx1201 entries, all inside class over). Host rule in `ContractionSolution.cpp:1712-1758`, gtest `UsoColumnOnlyKeepsTheShippedStartCount` passes on the E1 library and fails on the merged one.
- Predictions committed before timing: notes/uso-col-parity.md §4, `graph/edits/uso-col-parity-e1-keep-start-count.json`, `graph/patterns/uso2-keep-start-count.json`.
- Merged uso=2 host libraries snapshotted (COL arm) before the E1 rebuild.

## Next
- Probe launch words (OFF/COL/E1) on every timed cell; ABBA timing OFF/COL/E1 + cross-library A/A under gpu-lock; bitwise column gates on every timed solution.
- Tool hardening (reviewer rounds 15/17) in progress in a subagent; review, run mutation tests, commit.
- Patch series `pt/handoff-uso2-start-count` + handoff note after measurement; fill measured fields of the graph records.

## Blockers
- None.

## Last-updated
2026-12-16T06:35:00-08:00

Summary:
Phase BUILD: predictions + graph-edit record committed before timing; E1 implemented (host only), gtest passes.
E1 = keep the shipped K-start count under uso=2 (StaggerU := ceil_pow2(S_ship)); fires on 1.09% of gfx1201 entries, class over only.
Predicted: fp8 kv-512 and 10555@512 pins back to within the A/A floor of StaggerU-on; 10132 unchanged (wall S <= tiles0 = 8); gate128 identical words/D.
Next: launch-word probes, ABBA timing with A/A floor, bitwise column gates; tool hardening; handoff series.
