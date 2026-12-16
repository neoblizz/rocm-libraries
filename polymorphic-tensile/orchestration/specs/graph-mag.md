# Spec: @NAME@ - graph-core phase 2: magnitude identification and held-out pricing (2026-12-16)

## Why
Phase 1 (pt/graph-core, merged into polymorphic-tensile by the orchestrator at ~11:55 PST) delivered the graph (80 nodes, 208 signed edges, edit algebra, pattern lookup) with held-out rank accuracy LOCO rho 0.549 (structure) / 0.552 (anchored) over 893 rows, but held-out MAGNITUDE does not beat predicting zero pooled (median |log| 0.0312 vs zero 0.0257). Its su_removal fold prices stagger camping with priors that are not identified. The graph must predict magnitudes, not only ranks, before features can be enabled without retuning (end goal gfx1260). Read first: notes/graph-core.md (esp. sections 7.6, 8.1, 11 and the Verdict in sessions/graph-core/STATUS.md), graph/eval/, tools/graph_core_scoreboard.py, and the independent Codex back-test in sessions/codex-graph/STATUS.md (its signed-interval model beat zero narrowly: n720 .016905 vs .017027).

## Deliverables
1. Disjoint identification set (notes/graph-core.md sec 11 step 5). Predeclare (commit before measuring) a set of problems no evaluation menu uses, spread across memory/transition/compute bands and t16/t128 token bands, on incumbent kernels only. Measure stagger removal there (local gfx1201, gpu-lock, noise floors measured, not assumed). Fit only kappa_camp, rho0, I0 on that set.
2. Freeze su_removal predictions with the graph_core_freeze.py pattern, then score against zero on the existing 893-row evaluation. Report rho and median |log| vs zero per family. If the graph still does not beat zero, make the graph report a rank and leave the price unset (abstain) outside identified bands; that is an acceptable, honest outcome.
3. Re-anchor t_fixed_us, sk_*, kappa_camp on a small guarded set (step 4); check ws_probe_us, launch_us, split_wg_cost for identification first. MI300X Stream-K re-anchoring may use the allowed MI300X hosts only.
4. Fix the known blind spots where data allows: cap/reuse path (8.1), window proxy vs real residency on WGP RDNA, option-B reduction tier, skinny Stream-K. Each as a graph edit with a frozen prediction.
5. Keep graph JSON schema stable (a later visualization phase reads it). Update the scoreboard and the recovery-pattern catalogue; every case-study pattern keeps its handoff guard evaluated separately.

## Coordination
pt-codex-graph-2 (Codex) does an independent magnitude model in parallel; do not read its predictions before your own are frozen and committed, then compare. pt-codex-review-3 is the adversarial reviewer.

## Success criterion
Held-out median |log| below the zero baseline pooled (or honest per-band abstention that beats zero where it prices), rho not worse than 0.549, all predictions frozen before measurement.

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
