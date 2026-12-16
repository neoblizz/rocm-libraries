# STATUS: graph-mag (graph-core phase 2: magnitude identification and held-out pricing)

Phase: SETUP

## Done
- Read the spec, notes/graph-core.md (sections 0-11), sessions/graph-core/STATUS.md and
  sessions/codex-graph/STATUS.md.

## Next
- Inventory every evaluation problem; predeclare a disjoint identification set and commit it
  before any measurement.

## Blockers
- None.

## Last-updated
2026-12-16T11:57:42-08:00

Summary:
- Phase SETUP: reading phase-1 graph, eval and tools.
- Plan: disjoint identification set (predeclared, committed) -> measure SU removal on gfx1201 under gpu-lock -> fit kappa_camp, rho0, I0 only there.
- Then freeze su_removal predictions and score against zero on the 893-row evaluation, abstaining outside identified bands if needed.
- No measurement yet.
- No ORCHESTRATOR.md yet; codex-review-3 not yet published.
