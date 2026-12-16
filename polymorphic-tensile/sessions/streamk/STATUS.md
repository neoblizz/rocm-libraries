# streamk-graph-edit (case study 2: Stream-K / work stealing on gfx942) — ANALYSIS ONLY

Phase: RESEARCH

## Done
- Read project scaffold, notes/decisions.md, notes/param-graph.md §6, notes/param-streamk-policy.md, spec.

## Next
- Task 1: Stream-K / WorkQueueStealing semantics with file:line.

## Blockers
- none

## Last-updated
2026-12-15

Summary:
- Mode: ANALYSIS-ONLY, no GPU (local or remote) this phase.
- Branch pt/streamk-graph-edit; deliverable notes/streamk-graph-edit.md + CPU tools.
- Prior art already established: WorkQueueStealing exists in the generator, ships 0 everywhere.
- gfx942 ships 22% Stream-K, all StaticGrid => stealing inapplicable without a policy rewire.
- Phase: RESEARCH
