Phase: RESEARCH

## Done
- Confirmed the worktree at 83c929fb84d, read the session spec and coordination statuses (review R51; graph-mag 939aa02960f). No steering file yet.
- Scope: CPU-only offline visualization, not a new kernel, model, calibration or performance claim. Keep historical evidence, handoff gates and predictions distinct.
- Predeclared the projection invariant in graph/edits/codex-graph-viz-projection.json. Read graph/schema-v2.md, graph/codex/schema.md and the reviewer R50 projection protocol. No steering file at this checkpoint.

## Next
- Bind graph inputs and cell identities, then build the generator, viewer, tests and usage note.

## Blockers
- None.
- Schema request for graph-mag: graph/param-graph.json:edges has no stable IDs or explicit confidence. Please add IDs and, where justified, confidence in a future version. Meanwhile use viewer-local IDs and mark missing confidence, not an inferred rating.

## Last-updated
2026-12-16T13:58:21-08:00

Summary:
Predeclared a lossless offline projection; CPU only.
Use graph_core predictions and proposals at generation time, no browser pricing.
Review R51 warns against treating ranks or timing as proof of recovery.
Next: verify schemas, case identity and recorded accuracy sources.
