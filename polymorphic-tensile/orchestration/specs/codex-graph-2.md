# Spec: @NAME@ - independent graph magnitude model, round 2 (Codex) (2026-12-16)

## Why
The graph of optimizations ranks held-out edits moderately (LOCO rho ~0.55) but its magnitudes do not beat predicting zero pooled. Your predecessor pt/codex-graph (sessions/codex-graph/STATUS.md, tools/codex_graph_model.py, graph/codex/) built an independent purged-LOCO back-test; its signed-interval model barely beat zero (n720 .016905 vs .017027) and the split and Stream-K/WS families are far off (split .256 vs .357, stream .0845 vs .0656). pt-graph-mag (Claude) is doing graph-core phase 2: a disjoint identification set for kappa_camp/rho0/I0, re-anchoring t_fixed_us/sk_*, and blind spots.

## Deliverables
1. Independently design and freeze (commit before any peer fetch) a magnitude model that reads deltas off graph structure (edges with sign, magnitude, regime), with physically meaningful constants only, for the families where the graph is worst: Stream-K/work-stealing and split, then removal/column.
2. Predeclare your own disjoint identification problems (different from the evaluation menus; coordinate via STATUS.md so you don't duplicate pt-graph-mag's set), measure only what identification needs (local gfx1201 with gpu-lock; MI300X hosts allowed for Stream-K; never the forbidden cluster), freeze predictions, score held-out vs zero per family.
3. After both are frozen, cross-compare with pt-graph-mag; report disagreements as concrete issues to it. Where your design wins, propose it as a graph edit with tests.

## Standing directives (non-negotiable)
- The GRAPH of optimizations is the core deliverable. Parameters are nodes; besides constraint/derivation/codegen edges, performance/substitution edges carry sign, magnitude and regime conditions. Every optimization is a graph edit (remove/add a node, rewire edges) whose predicted delta and compensating changes are read off the graph and written down (frozen, committed) BEFORE measuring.
- No retuning and no brute-force search. No kernel substitution as the deliverable: fix the same incumbent kernel through its own parameters or a minimal in-kernel/host codegen change; target is parity with StaggerU-on within noise.
- New features (Stream-K, work stealing) are enabled on each entry's incumbent tuned kernel, never by selecting stale experimental kernels. Origami is a reference only.
- Batch-size invariance is out of scope. Determinism target: USO row-wise OR column-wise equivalence (column-only mode in scope); gate every such claim with bitwise checks.
- Case-study fixes land in two forms: (a) a clean upstream-style patch series on its own pt/* branch with a short handoff note for the hipBLASLt/TensileLite teams (change, bitwise + perf evidence, costs, limitations, tests); (b) a "remove X => add/modify Y" recovery pattern ingested into the graph.
- Compute: the local gfx1201 machine (, always via gpu-lock, short batches) and the remote hosts listed in untracked ~/pt-local/compute.md EXCEPT the forbidden cluster: NEVER use the forbidden cluster named in ~/pt-local/compute.md for anything. Keep host names and ssh aliases out of tracked files.
- Never touch develop or upstream; push only to pt/@NAME@. Never commit sessions/*/PROMPT.md, ORCHESTRATOR.md or STOP. Never print secrets or config files containing keys.
- Evidence tooling fails closed (missing/mismatched UID or index, failed validation, wrong path, partial repeats, malformed records are rejected).
- Read sessions/@NAME@/ORCHESTRATOR.md each round if present and acknowledge it in STATUS.md. Read the adversarial reviewer each round: git fetch origin && git show origin/pt/codex-review-3:polymorphic-tensile/sessions/codex-review-3/STATUS.md (when it exists) and address its concrete corrections.
- Done: STATUS.md canonical "Phase: DONE" with an honest verdict, every claim backed by committed data, and orchestration/finalize-history.sh @NAME@ clean.
