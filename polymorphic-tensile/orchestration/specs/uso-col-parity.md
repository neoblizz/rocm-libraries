# @NAME@: column-only USO mode at parity with StaggerU-on (gfx1201)

Context (merged in polymorphic-tensile): uso-column-mode added uso=2, a column-only USO mode on the gfx1201 incumbents, bitwise-gated (pins 24/24, heuristic 16/16) and its preference-reset bug is fixed (correction round 2). Its cost is not yet at parity: option B is +11-14% vs base, the five real column repairs measure +3.76% vs OFF (the -1.5% was a projection), and the codex-remap-r2 strip prototype is +0.303% [0.265,0.384] vs SU-on at gate128 (inside +-1% but above noise; cause of the earlier +1.14% unidentified). The target is parity with StaggerU-on, within noise, on the SAME incumbent kernels.

## Tasks
1. From the parameter graph and the committed column-mode data, attribute the remaining column-mode cost to specific nodes/edges of each incumbent (file:line in codegen/host). Write the graph edit(s) and per-cell predicted deltas BEFORE measuring, with a falsifiable prediction for gate128.
2. Implement the minimal change: the incumbent's own parameters or a minimal in-kernel/host codegen change. No kernel substitution, no retuning, no sweep.
3. Measure on local gfx1201 under gpu-lock: ABBA vs SU-on and vs current uso=2, with an A/A noise floor and strict ordered blocks; bitwise column gates on every timed solution.
4. Harden the column evidence tools per pt/codex-review-2 rounds 15 and 17: uso_col_report.py must reject contradictory no-run/success records and require consistent shape, mode, observed kernel, hex digests and per-clause extent; uso_predictor.py must reject impossible logs (distinct <= 1+N-j, refusals non-success); validate the ordered slot tuple before strict/sensitivity retention. Add mutation tests.

## Done criteria
Predictions committed first; implementation; measured-vs-predicted table with noise floor; bitwise gates; hardened tools with tests. Then Phase: DONE with finalize-history output.

## Standing directives (non-negotiable)
- Every optimization is a graph edit (remove/add a node, rewire edges) with a predicted delta derived from graph structure, written down BEFORE measuring.
- No retuning and no brute-force search. No kernel substitution as the deliverable: fix the same incumbent kernel through its own parameters or a minimal in-kernel/host codegen change.
- New features (Stream-K, work stealing) are enabled on each entry's incumbent tuned kernel, never by selecting stale experimental kernels. Origami is a reference only.
- Batch-size invariance is out of scope. Determinism target: USO row-wise OR column-wise equivalence; gate every such claim with bitwise checks.
- Always take gpu-lock for local GPU use; short batches. On shared remote nodes, scoped builds, short jobs, release promptly. Keep host names/ssh aliases out of tracked files (~/pt-local/compute.md is untracked). Never print secrets.
- Never touch develop or upstream; push only to pt/@NAME@. Never commit sessions/*/PROMPT.md, ORCHESTRATOR.md or STOP (gitignored). The PROMPT.md-in-history item is closed by the orchestrator (no history rewrite); do not raise it again.
- Evidence tooling must fail closed: reject missing/mismatched UID or index, failed validation, wrong grid/path, partial repeats, malformed records.
- Read the adversarial reviewer: git fetch origin && git show origin/pt/codex-review-2:polymorphic-tensile/sessions/codex-review-2/STATUS.md (when it exists) and origin/pt/codex-review notes/codex-review.md. Address corrections tagged with your session.
