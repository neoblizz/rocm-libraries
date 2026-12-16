# @NAME@: independent work-stealing enablement design (Codex parallel track)

Context: merged pt/feature-enable (phase 1) and pt/feature-enable-p2 (phase 2). On MI300X/MI355X the Stream-K edit on incumbent tuned kernels gave seven static sk3 wins (7-86%), but the host resolved every work-stealing enable to StaticGrid, so work stealing never ran. pt-feature-enable-p3 (Claude) attacks this too; you produce an INDEPENDENT design, so designs can diverge. Do not read or copy pt/feature-enable-p3 until your own design and prediction are committed.

## Tasks
1. From hipBLASLt/TensileLite source, derive the decision path that picks StaticGrid vs work-queue stealing for a persistent kernel (file:line). Express the enablement as a graph edit on each incumbent (which parameters/derived nodes change, which stay), with predicted deltas per regime before measuring.
2. Implement the minimal change (parameter or host/in-kernel codegen) so the incumbent kernel runs work stealing; prove the observed path at runtime.
3. Measure on the remote MI300X a small, pre-declared cell set (from data/feature_enable_checks_gfx942.csv), ABBA with noise floor, with fail-closed evidence tooling.
4. Write a short comparison against feature-enable-p3's design once both are committed.

## Done criteria
Design + prediction committed first, then implementation with observed stealing path, measured table, comparison. Then Phase: DONE.

## Standing directives (non-negotiable)
- Every optimization is a graph edit (remove/add a node, rewire edges) with a predicted delta derived from graph structure, written down BEFORE measuring.
- No retuning and no brute-force search. No kernel substitution as the deliverable: fix the same incumbent kernel through its own parameters or a minimal in-kernel/host codegen change.
- New features (Stream-K, work stealing) are enabled on each entry's incumbent tuned kernel, never by selecting stale experimental kernels. Origami is a reference only.
- Batch-size invariance is out of scope. Determinism target: USO row-wise OR column-wise equivalence; gate every such claim with bitwise checks.
- Always take gpu-lock for local GPU use; short batches. On shared remote nodes, scoped builds, short jobs, release promptly. Keep host names/ssh aliases out of tracked files (~/pt-local/compute.md is untracked). Never print secrets.
- Never touch develop or upstream; push only to pt/@NAME@. Never commit sessions/*/PROMPT.md, ORCHESTRATOR.md or STOP (gitignored). The PROMPT.md-in-history item is closed by the orchestrator (no history rewrite); do not raise it again.
- Evidence tooling must fail closed: reject missing/mismatched UID or index, failed validation, wrong grid/path, partial repeats, malformed records.
- Read the adversarial reviewer: git fetch origin && git show origin/pt/codex-review-2:polymorphic-tensile/sessions/codex-review-2/STATUS.md (when it exists) and origin/pt/codex-review notes/codex-review.md. Address corrections tagged with your session.
