# streamk-graph-edit (case study 2: Stream-K / work stealing on gfx942) — ANALYSIS ONLY

Phase: DONE

## Done
- Tasks 1-6 complete in `notes/streamk-graph-edit.md`:
  1. Stream-K / WorkQueueStealing semantics with file:line (policy spellings, the three work
     assignments, the steal algorithm, fixup/partials/workspace, host dispatch, arch guards,
     GSU exclusion, USO interaction).
  2. Graph view: 45 constraint + 12 derivation edges the v1 graph build misses (predicate-guarded
     rejects), a new dispatch layer (7 nodes), and the edit expressed as node/edge operations.
     `graph/streamk-graph-edit.json`.
  3. Corpus comparison gfx942 / gfx950 / gfx1250 / gfx1201, by library row and by tuned size entry
     in shape regimes. `data/streamk_entry_regimes.csv`.
  4. CPU asm A/B on 9 real shipped kernels (8 gfx942 + 1 gfx950): WorkQueueStealing = exactly
     +44 instructions, 0 VGPR, 0 LDS, SGPR within +-4; Hybrid costs +6.5..+12.9 % instructions.
  5. Predicted deltas per regime with an explicit upper bound on stealing's gain (1/ceil(T/G)),
     compensatory selection rules in increasing cost order, and an incumbent guard.
  6. Validation plan: 3 CPU tier-1 tests (two already executed) and 5 targeted MI300X tier-2 arms,
     each with the outcome that would falsify it.
- Tools: `tools/streamk_corpus.py`, `tools/streamk_graph_edit.py`, `tools/streamk_asm_probe.py`.
- No GPU used, local or remote. Raw asm and large intermediates in ~/pt-data/streamk/ (not git).
- `finalize-history.sh streamk`: `pt/streamk tip=9ff2344b099 contains_old_base=no
  host_hits_in_history=0`; branch is based on current origin/polymorphic-tensile.
- ORCHESTRATOR.md was not present at any checkpoint.

## Next
- Orchestrator review of the analysis, then (if approved) tier-2 MI300X validation: start with
  test 4 (existing Stream-K kernels vs data-parallel, no code change), not with work stealing.

## Blockers
- none

## Last-updated
2026-12-15

Summary:
- Work stealing is NOT the first-order gfx942 edit: +44 instructions, no occupancy change, and it
  needs a dynamic/hybrid assignment gfx942 does not ship.
- The binding constraints are dispatch-layer, not tuning parameters: PerfMetric=ExperimentalStreamK
  hides 35 373 gfx942 Stream-K solutions, and origami select_hybrid_mode returns static off gfx950.
- gfx942_228cu already selects Stream-K for 58 % of its tuned size entries (85 % at many-tiles/
  long-K); the 304-CU profile selects it for 0.10 %, though it ships 22 418 reachable candidates.
- Deliverables committed and pushed to pt/streamk-graph-edit; history clean, no host names.
- Phase: DONE
