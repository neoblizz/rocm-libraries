# STATUS: graph-mag-2 (graph-core phase 3: kernel-disjoint magnitude and the four named mechanisms)

Phase: SETUP

## Done
- Read the spec, notes/graph-mag.md (all sections, esp. 6), sessions/graph-mag/STATUS.md, notes/graph-viz.md,
  sessions/codex-graph-viz/STATUS.md (schema requests), graph/schema-v2.md, the codex-review-3 close-out (R71-72).
- Branch based on origin/polymorphic-tensile 9b1cc2fa33a. Pin commit d41ad64c59a is on origin/polymorphic-tensile;
  6b6fb711d5e is not (housekeeping item 0).
- No ORCHESTRATOR.md present. origin/pt/codex-review-4 and origin/pt/codex-mech do not exist yet.

## Next
- D0 housekeeping: repin tools/graph_mag_design.py to d41ad64c59a (MANIFEST_SHA verified); viewer schema requests
  (edge IDs + confidence in param-graph.json, schema version in graph-core-p3-frozen.json, structured
  partial/unpriced flag + mechanism edge IDs from predict); graph/schema-v2.md; rebuild viewer, tests pass.
- D1 kernel-disjoint held-out split, predeclared and committed before scoring.
- D2 four mechanism edits, each frozen before measurement.

## Blockers
- None.

## Last-updated
2026-12-16T15:56:07-08:00

Summary:
- SETUP: spec and phase-2 record read; no steering file; reviewer and codex-mech branches not on origin yet.
- Next: D0 housekeeping (repin, schema v2 IDs/confidence/version, structured unpriced flags, viewer rebuild).
- Then: D1 kernel-disjoint split (predeclared), D2 four mechanism edits frozen before measurement.
- Compute: local gfx1201 via gpu-lock only; MI300X for Stream-K via allowed hosts only.
- No results yet.
