# streamk-graph-edit (case study 2: Stream-K / work stealing on gfx942) — ANALYSIS ONLY

Phase: WRITEUP

## Done
- Tasks 1-6 drafted in notes/streamk-graph-edit.md (semantics with file:line; graph view;
  corpus comparison; CPU asm A/B; predicted deltas; validation plan).
- tools/streamk_corpus.py (reachability by library row + Stream-K use per tuned size entry,
  by shape regime), tools/streamk_graph_edit.py (+ graph/streamk-graph-edit.json),
  tools/streamk_asm_probe.py (CPU-only asm A/B of the policy edit).
- data/streamk_entry_regimes.csv (gfx942 304-CU profile, gfx942_228cu, gfx950, gfx1250).
- No GPU used, local or remote.

## Next
- Re-read the note end to end for citation accuracy; finalize-history.sh; push; set Phase: DONE.

## Blockers
- none (ORCHESTRATOR.md not present as of this checkpoint)

## Last-updated
2026-12-15

Summary:
- Work stealing is NOT the first-order gfx942 edit: it is +44 instructions, 0 VGPR/LDS, and needs a
  dynamic/hybrid assignment gfx942 does not ship.
- The binding constraints are dispatch-layer, not tuning parameters: PerfMetric=ExperimentalStreamK
  hides 35k gfx942 Stream-K solutions, and origami select_hybrid_mode returns static for non-gfx950.
- gfx942_228cu ships reachable Stream-K and its tuner picks it for 58% of size entries; the 304-CU
  profile picks it for 0.10%. gfx950: 95%+.
- Deliverables committed and pushed to pt/streamk-graph-edit.
- Phase: WRITEUP
