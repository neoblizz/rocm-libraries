# @NAME@: independent design, column-only USO at parity with StaggerU-on (Codex parallel track)

Context: same as specs/uso-col-parity.md (read it). pt-uso-col-parity (Claude) attacks the same target; you produce an INDEPENDENT design so the designs can diverge. Do not read or copy pt/uso-col-parity until your own design and predictions are committed. Your own prior work in notes/codex-remap-r2.md (strip prepack, +0.303% at gate128) is context; per-call packing was rejected, so look for an in-kernel or host codegen edit on the incumbent that removes the residual rather than a prepack.

## Tasks
1. Derive, from hipBLASLt/TensileLite source and the merged data, which graph nodes/edges carry the column-mode cost on the gfx1201 incumbents; state the edit and predicted deltas per cell before measuring.
2. Implement the minimal change on the same incumbent kernels; prove the observed kernel/path at runtime.
3. Measure locally under gpu-lock (short batches; the GPU is shared with other pt-* sessions), ABBA vs SU-on with A/A floor and fail-closed tooling; bitwise column gates.
4. Once both designs are committed, write a short comparison against pt/uso-col-parity.

## Done criteria
Design + predictions committed first, then implementation, measured table, comparison. Then Phase: DONE with finalize-history output.

## Standing directives (non-negotiable)
- Every optimization is a graph edit (remove/add a node, rewire edges) with a predicted delta derived from graph structure, written down BEFORE measuring.
- No retuning and no brute-force search. No kernel substitution as the deliverable: fix the same incumbent kernel through its own parameters or a minimal in-kernel/host codegen change.
- New features (Stream-K, work stealing) are enabled on each entry's incumbent tuned kernel, never by selecting stale experimental kernels. Origami is a reference only.
- Batch-size invariance is out of scope. Determinism target: USO row-wise OR column-wise equivalence; gate every such claim with bitwise checks.
- Always take gpu-lock for local GPU use; short batches. On shared remote nodes, scoped builds, short jobs, release promptly. Keep host names/ssh aliases out of tracked files (~/pt-local/compute.md is untracked). Never print secrets.
- Never touch develop or upstream; push only to pt/@NAME@. Never commit sessions/*/PROMPT.md, ORCHESTRATOR.md or STOP (gitignored). The PROMPT.md-in-history item is closed by the orchestrator (no history rewrite); do not raise it again.
- Evidence tooling must fail closed: reject missing/mismatched UID or index, failed validation, wrong grid/path, partial repeats, malformed records.
- Read the adversarial reviewer: git fetch origin && git show origin/pt/codex-review-2:polymorphic-tensile/sessions/codex-review-2/STATUS.md (when it exists) and origin/pt/codex-review notes/codex-review.md. Address corrections tagged with your session.
