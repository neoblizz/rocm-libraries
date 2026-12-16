# Spec: @NAME@ - interactive viewer for the graph of optimizations (Codex) (2026-12-16)

## Why
The graph of optimizations (graph/graph-v2.json, schema in graph/schema-v2.md, recovery patterns, edit records under graph/edits/) is the core deliverable. The user wants to see and explore it: nodes, edge types, recovery patterns, edit propagation and predicted deltas. See orchestration/specs/graph-core.md, section "Future phase: visualization", which this session now builds.

## Deliverables
1. tools/graph_viz/: a generator that reads the canonical graph JSON (and the documented codex mapping) and writes ONE self-contained static HTML file. No external CDNs, remote fonts, hosted services, telemetry or uploads; every library is vendored or inline. It opens locally from disk.
2. The viewer shows: nodes coloured/shaped by kind (tuning parameter, runtime/internal arg, feature/mode, mechanism, regime variable); edges by type (constraint, derivation, codegen, performance/substitution labelled with sign and magnitude, plus provenance and confidence on hover); recovery patterns ("remove X => add/modify Y") with measured recovery, costs and handoff guards; regime filters (occupancy, K depth, batch/token count, dtype, arch); search by node id.
3. "Apply edit" mode: choose remove node / add node / rewire edge (e.g. remove StaggerU, add USO column mode, enable work stealing) and highlight propagation over constraint/derivation edges, the predicted delta and its held-out accuracy where known (show abstention when the graph leaves a price unset), and the compensating changes / recovery pattern the graph proposes. Predicted deltas must come from the repo's own graph code (export them at generation time from the existing edit algebra / pattern_lookup), never re-implemented ad hoc in JavaScript.
4. Tests: schema round-trip, every node/edge id rendered, an edit replay that matches the Python edit algebra's output on the recorded case studies, and a check that the HTML has no external URLs. A short notes/graph-viz.md with usage and a screenshot-free description.
5. Fail closed on unknown schema versions. Do not change the canonical schema; if a field is missing, document it and propose the schema change in STATUS.md for pt-graph-mag.

CPU only; no GPU or remote compute needed. Coordinate with pt-graph-mag (which may update graph JSON) by reading its branch; rebuild against the latest merged polymorphic-tensile.

## Standing directives (non-negotiable)
- The graph is the core deliverable; every optimization is a graph edit with a graph-derived predicted delta.
- No retuning, no brute-force search, no kernel substitution; Origami is a reference only.
- Never touch develop or upstream; push only to pt/@NAME@. Never commit sessions/*/PROMPT.md, ORCHESTRATOR.md or STOP. Keep host names, ssh aliases and machine names out of tracked files. Never print secrets. No internal data leaves the machine.
- Read sessions/@NAME@/ORCHESTRATOR.md each round if present and acknowledge it. Read origin/pt/codex-review-3 sessions/codex-review-3/STATUS.md for corrections.
- Done: STATUS.md canonical "Phase: DONE", tests passing, finalize-history.sh @NAME@ clean.
