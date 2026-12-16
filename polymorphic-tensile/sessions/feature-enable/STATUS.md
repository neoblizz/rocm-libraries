# feature-enable session status

Phase: RESEARCH

## Done
- Read repo + project AGENTS/CLAUDE, polymorphic-tensile/notes/{decisions,graph-edit-procedure,streamk-graph-edit,param-graph,param-streamk-policy}.md.
- Read pt/graph-delta notes/graph-delta.md read-only via `git fetch origin pt/graph-delta` (case (a) source).
- No ORCHESTRATOR.md present at session start.

## Next
- Formalize the feature-enablement procedure (notes/feature-enable.md) + tools/feature_enable.py.
- Derive Stream-K forced closure on an *incumbent grid-based* solution (file:line).
- CPU codegen A/B: incumbent vs StreamK/Hybrid variant of the SAME solution, gfx942 + gfx950 samples.
- Prediction tables data/feature_enable_streamk_{gfx942,gfx950}.csv + guarded-check design.

## Blockers
(none)

## Last-updated
2026-12-15T22:45:00-08:00

Summary:
- Phase RESEARCH, phase 1 (CPU-only analysis) just started.
- Orientation complete; superseding decision (22:37) understood: edit the INCUMBENT tuned kernel, not experimental Stream-K rows.
- Next deliverable: notes/feature-enable.md + tools/feature_enable.py.
- No GPU used; none planned in phase 1.
- No blockers.
