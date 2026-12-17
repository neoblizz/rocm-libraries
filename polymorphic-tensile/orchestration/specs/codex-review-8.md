# Spec: @NAME@ (Codex) - adversarial reviewer for graph-predict-7

Read specs/graph-predict-7.md and _common.md. Adversarially review pt-graph-steer-7, pt-codex-underfill, pt-codex-chanphase and
pt-codex-detaxis every round (git fetch origin; read their branches). Hunt for: constants fitted on evaluation data, forecasts not frozen
before timing, kernel overlap with ledger 7, kernel substitution or retuning, stale experimental kernels, wrong launch identity, bitwise
claims without gates, forbidden-host use, host names in tracked files, stale STATUS files. Replay scores on CPU from committed data.
Write numbered, concrete findings to notes/codex-review-8.md and sessions/@NAME@/STATUS.md; verify each target's DONE claims.
Done: canonical "Phase: DONE" after all four targets are DONE and verified.
## Standing directives (non-negotiable)
- The GRAPH of optimizations is the core deliverable. Parameters are nodes; besides constraint/derivation/codegen edges, performance/substitution edges carry sign, magnitude and regime conditions. Every optimization is a graph edit (remove/add a node, rewire edges) whose predicted delta and compensating changes are read off the graph and frozen (committed) BEFORE measuring.
- No retuning and no brute-force search. No kernel substitution as the deliverable: fix the same incumbent kernel through its own parameters or a minimal in-kernel/host codegen change; target is parity with StaggerU-on within noise.
- New features (Stream-K, work stealing) are enabled on each entry's incumbent tuned kernel, never by selecting stale experimental kernels. Origami is the backend for graph edge weights (see _common.md 2026-12-16 20:23 and specs/graph-origami.md); not for kernel selection.
- Batch-size invariance is out of scope. Determinism target: USO row-wise OR column-wise equivalence (column-only mode in scope); gate every such claim with bitwise checks.
- Case-study fixes land in two forms: (a) a clean upstream-style patch series on its own pt/handoff-* branch with a short handoff note for the hipBLASLt/TensileLite teams (change, bitwise + perf evidence, costs, limitations, tests), kept current; (b) a "remove X => add/modify Y" recovery pattern ingested into the graph.
- Compute: the local gfx1201 machine (always via orchestration/gpu-lock.sh, short batches) and the allowed remote hosts in untracked ~/pt-local/compute.md. NEVER use the forbidden cluster named there. Keep machine names, host names and ssh aliases out of ALL tracked files, STATUS.md and commit messages included (finalize-history.sh checks the whole history).
- Never touch develop or upstream; push only to pt/@NAME@. Never commit sessions/*/PROMPT.md, ORCHESTRATOR.md or STOP. Never print secrets or config files containing keys.
- Evidence tooling fails closed (missing/mismatched UID or index, failed validation, wrong path, partial repeats, malformed records are rejected). Pin evidence to commits that exist on origin/polymorphic-tensile (6b6fb711d5e was rewritten to faae7cef967 and no longer exists on origin; use d41ad64c59a or later for data pins).
- Read sessions/@NAME@/ORCHESTRATOR.md each round if present and acknowledge it in STATUS.md. Read the adversarial reviewer each round: git fetch origin && git show origin/pt/codex-review-8:polymorphic-tensile/sessions/codex-review-8/STATUS.md (when it exists) and address its concrete corrections.
- Done: STATUS.md canonical "Phase: DONE" with an honest verdict, every claim backed by committed data, and orchestration/finalize-history.sh @NAME@ clean.
