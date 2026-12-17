# STATUS: graph-reuse (graph-core phase 4: K-start spread reuse node, split background K-dependence, held-out pattern proposals)

Phase: RESEARCH

## Done
- Read the spec, notes/graph-mag-2.md, notes/codex-struct.md, notes/codex-review-4.md R68/R69 and sessions/graph-mag-2/STATUS.md.
- No ORCHESTRATOR.md yet. Reviewer branch pt/codex-review-5 does not exist yet.

## Next
- Read graph_core.py (reuse, camping, split terms), the E split, the codex-struct cap/split data and graph/patterns.
- Predeclare the identification set (non-E, kernel-disjoint) and the protocol before fitting anything.

## Blockers
- None.

## Last-updated
2026-12-16T19:55:45-08:00

Summary:
- Phase RESEARCH: reading phase-3 results and tooling.
- D1 reuse node, D2 split K-dependence, D3 held-out pattern proposals, D4 tests/notes: not started.
- Key fact: the cap hurts on codex-struct's non-E pins (+1.9..+27%) but helps on 10555 K8192 (-8.7/-11.3%).
- No protocol frozen yet; nothing measured.
- No steering file; reviewer round five not yet published.
