# feature-enable session status

Phase: RESEARCH

## Done
- Read repo + project AGENTS/CLAUDE and polymorphic-tensile/notes/*; read pt/graph-delta read-only. No ORCHESTRATOR.md.
- tools/feature_enable.py: `closure` (forced closure + kernel name/arg diff), `codegen` (CPU A/B on
  incumbents), `predict` (whole-library stratification + two-ended delta bound), `checks` (guarded-check set).
- Forced closure derived empirically on a shipped gfx942 data-parallel incumbent: 8/9/10 derived params change
  (sk3/sk5/sk5_ws); MacroTile, DepthU, ThreadTile, LDS layout, prefetch and GRVW are untouched.
  Found that `_PersistentLoop` is CACHED in the shipped solution and must be invalidated or the edit errors
  (ExecutionPolicy.py:61-62).
- Prediction tables written: data/feature_enable_streamk_gfx942.csv (454 regime rows, 38.5 M entries),
  data/feature_enable_streamk_gfx950.csv (72 rows, 22.9 k entries). Check set: data/feature_enable_checks_gfx942.csv.
- Key correction found and applied: 89% of gfx942 incumbents ship `GlobalSplitU = -1` (auto). Transcribing
  `calculateAutoGSU` (ContractionSolution.cpp:1732-1806) moved 6.04 M entries out of "Stream-K k-split wins"
  into "the incumbent already k-splits" -- candidates fell from 6.32 M to 280 k (0.73% of the library).
- notes/feature-enable.md drafted (tables being filled from the finished runs).

## Next
- Finish the codegen sweep table + readings; fill the note's table placeholders; regenerate the check set.
- Commit and push; then decide on phase 2 (remote) vs stop at Phase: DONE for phase 1.

## Blockers
(none)

## Last-updated
2026-12-15T23:35:00-08:00

Summary:
- Phase RESEARCH; phase 1 (CPU-only) nearly complete, no GPU used.
- Headline: ~79.6% of gfx942 entries are provably inert (host keeps data-parallel); after the auto-GSU
  correction only 0.73% are candidates, and the guarded-check set is ~36 cells.
- gfx950 is already 94.85% Stream-K: the procedure has almost nothing to do there (52 candidates).
- CPU codegen confirms the edit keeps VGPR/LDS (no occupancy change) and found a real validity limit:
  complex datatypes reject Stream-K under MIArchVgpr (Solution.py:4359-4362).
- No blockers.
