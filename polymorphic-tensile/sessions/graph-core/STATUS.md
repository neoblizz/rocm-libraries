# STATUS: graph-core

Phase: BUILD

## Done
- Session started; read _common.md, specs/graph-core.md, notes/decisions.md and the full reading list
  (param-graph, graph-edit-procedure, graph-delta, su0-retune, uniform-summation-order, uso-column-mode,
  uso-fp8-r2, codex-remap, codex-remap-r2, feature-enable, codex-ws, streamk-graph-edit, codex-review)
  and catalogued every committed data/*.csv and bench/gfx1201/results/*.csv that carries a measured edit.
- ORCHESTRATOR.md read and acknowledged (2026-12-16 06:29 addition: recovery patterns in graph/patterns/*.json,
  pattern lookup in tools/graph_core.py, product-team handoff inventory, held-out success = the graph PROPOSES
  the "remove X => add/modify Y" pattern; 06:33 codex-review-2 baselines: occ_roof +0.475 is legacy-reported only
  (reproduced pooled +0.760 / ratio +0.510, |log| 0.946), 3/5 scorecard is qualitative, V1/V1b duplicate cell kept
  in one fold, E3 null inverted for removal, codex-review-2 swizzled-a edit is validation-only).

## Next
- tools/graph_core.py (load v1+overlays, edit algebra, forced closure, delta model, compensation, pattern lookup).
- graph/schema-v2.md, graph/graph-v2.json, graph/patterns/*.json, graph/measurements.csv (with file:row).
- Calibrate few constants; LOCO + LOSO held-out evaluation; notes/graph-core.md incl. handoff inventory.

## Blockers
- None.

## Last-updated
2026-12-16T06:38:36-08:00

Summary:
- Phase BUILD: reading done; ORCHESTRATOR.md (06:29 patterns + handoff, 06:33 baselines) acknowledged.
- Deliverables: graph/schema-v2.md, graph/graph-v2.json, graph/patterns/, graph/measurements.csv, tools/graph_core.py, notes/graph-core.md.
- Baselines to beat are labelled legacy: occ_roof +0.475 (not reproducible as held-out), phase-3 strata qualitative.
- No GPU use planned.
- Next checkpoint: measurements.csv + schema committed.
