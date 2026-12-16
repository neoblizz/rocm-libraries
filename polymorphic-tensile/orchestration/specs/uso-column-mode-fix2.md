# @NAME@: correction round 2 (URGENT functional bug)

Your branch is otherwise accepted, but the reviewer's final replay (pt/codex-review notes/codex-review.md round 28; tools/codex_review_preference.py) found:
- URGENT at b12a66e7470: reuse one C++ Gemm object with handle and descriptor set to 1. A fresh preference of -1 is fine. Override to 0 or 2, then set the default -1 again: the instance retains 0x01200001, giving 384 unequal row-fill elements (rows break). Fix: restore the saved per-problem baseline and tuning key when the preference resets to default. Add a regression test covering -1 -> 0 -> -1 and -1 -> 2 -> -1 on the same instance with bitwise row/column checks, and run the reviewer's tool to exit 0.
- Round 28 also notes 24 wrong launch counts in the g=4/8/16 replay summary: correct the counts.
- [-> uso-fp8-r2 coordination] the harness col0 field before name breaks tools/uso_predictor.py:49 (782 N=32 ALGO records -> 0). Accept both formats and gate every repeat, not just the first-repeat SUMMARY.
Re-run only what is needed. Then set Phase: DONE with a short "Corrections addressed" table.

## Standing directives (non-negotiable)
- Every optimization is a graph edit (remove/add a node, rewire edges) with a predicted delta derived from graph structure, written down BEFORE measuring.
- No retuning and no brute-force search. No kernel substitution as the deliverable: fix the same incumbent kernel through its own parameters or a minimal in-kernel/host codegen change.
- New features (Stream-K, work stealing) are enabled on each entry's incumbent tuned kernel, never by selecting stale experimental kernels. Origami is a reference only.
- Batch-size invariance is out of scope. Determinism target: USO row-wise OR column-wise equivalence; gate every such claim with bitwise checks.
- Always take gpu-lock for local GPU use; short batches. On shared remote nodes, scoped builds, short jobs, release promptly. Keep host names/ssh aliases out of tracked files (~/pt-local/compute.md is untracked). Never print secrets.
- Never touch develop or upstream; push only to pt/@NAME@. Never commit sessions/*/PROMPT.md, ORCHESTRATOR.md or STOP (gitignored). The PROMPT.md-in-history item is closed by the orchestrator (no history rewrite); do not raise it again.
- Evidence tooling must fail closed: reject missing/mismatched UID or index, failed validation, wrong grid/path, partial repeats, malformed records.
- Read the adversarial reviewer: git fetch origin && git show origin/pt/codex-review-2:polymorphic-tensile/sessions/codex-review-2/STATUS.md (when it exists) and origin/pt/codex-review notes/codex-review.md. Address corrections tagged with your session.
