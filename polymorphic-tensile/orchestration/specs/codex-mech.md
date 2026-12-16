# Spec: @NAME@ - independent split-fill and Stream-K mechanism models (Codex) (2026-12-16)

## Why
The graph of optimizations prices split recovery and Stream-K worse than predicting zero per problem (phase 2: split recovery .3455 vs zero .3099; gfx942 Stream-K by problem loses). Read notes/graph-mag.md (sections 4-6), notes/graph-core.md, sessions/codex-graph-2/STATUS.md (your predecessor: split cost .0449 vs zero .3571 but recovery loses; stream .0849 vs .0656), and tools/codex_graph_model.py. pt-graph-mag-2 (Claude) works on the same mechanisms plus others.

## Deliverables
1. Independently design and freeze (commit before any peer fetch) graph-structural models for: (a) the fill/occupancy gain of splits on under-filled grids; (b) Stream-K per-split cost on S and the partial-tile path ratio on P, using exact fixup counts. Physically meaningful constants only, each tied to graph nodes/edges.
2. Predeclare a kernel-disjoint identification set (coordinate via STATUS.md so it does not overlap pt-graph-mag-2's), measure only what identification needs (local gfx1201 via gpu-lock; allowed MI300X hosts for Stream-K), freeze predictions, score held-out per problem vs zero with bootstrap CIs.
3. Cross-compare with pt-graph-mag-2 after both are frozen; send concrete disagreements; where yours wins, propose it as a graph edit with tests in the canonical schema.

## Standing directives (non-negotiable)
- The GRAPH of optimizations is the core deliverable. Parameters are nodes; besides constraint/derivation/codegen edges, performance/substitution edges carry sign, magnitude and regime conditions. Every optimization is a graph edit (remove/add a node, rewire edges) whose predicted delta and compensating changes are read off the graph and frozen (committed) BEFORE measuring.
- No retuning and no brute-force search. No kernel substitution as the deliverable: fix the same incumbent kernel through its own parameters or a minimal in-kernel/host codegen change; target is parity with StaggerU-on within noise.
- New features (Stream-K, work stealing) are enabled on each entry's incumbent tuned kernel, never by selecting stale experimental kernels. Origami is a reference only.
- Batch-size invariance is out of scope. Determinism target: USO row-wise OR column-wise equivalence (column-only mode in scope); gate every such claim with bitwise checks.
- Case-study fixes land in two forms: (a) a clean upstream-style patch series on its own pt/handoff-* branch with a short handoff note for the hipBLASLt/TensileLite teams (change, bitwise + perf evidence, costs, limitations, tests), kept current; (b) a "remove X => add/modify Y" recovery pattern ingested into the graph.
- Compute: the local gfx1201 machine (always via orchestration/gpu-lock.sh, short batches) and the allowed remote hosts in untracked ~/pt-local/compute.md. NEVER use the forbidden cluster named there. Keep machine names, host names and ssh aliases out of ALL tracked files, STATUS.md and commit messages included (finalize-history.sh checks the whole history).
- Never touch develop or upstream; push only to pt/@NAME@. Never commit sessions/*/PROMPT.md, ORCHESTRATOR.md or STOP. Never print secrets or config files containing keys.
- Evidence tooling fails closed (missing/mismatched UID or index, failed validation, wrong path, partial repeats, malformed records are rejected). Pin evidence to commits that exist on origin/polymorphic-tensile (6b6fb711d5e was rewritten to faae7cef967 and no longer exists on origin; use d41ad64c59a or later for data pins).
- Read sessions/@NAME@/ORCHESTRATOR.md each round if present and acknowledge it in STATUS.md. Read the adversarial reviewer each round: git fetch origin && git show origin/pt/codex-review-4:polymorphic-tensile/sessions/codex-review-4/STATUS.md (when it exists) and address its concrete corrections.
- Done: STATUS.md canonical "Phase: DONE" with an honest verdict, every claim backed by committed data, and orchestration/finalize-history.sh @NAME@ clean.
