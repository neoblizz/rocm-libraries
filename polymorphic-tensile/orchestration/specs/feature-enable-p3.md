# @NAME@: feature-enable phase 3 — make work stealing actually run on incumbents, and harden the guard (Claude track)

Read merged notes/feature-enable.md (phase 1 + phase 2 sections), sessions/feature-enable-p2/STATUS.md, and the reviewer's final findings (pt/codex-review notes/codex-review.md round 33).

Phase 2 facts: on MI300X (34 cells) and MI355X (13 cells), seven sk3 enables won 7-86%, all inside frozen bounds; NO work stealing ever ran (the host resolved every enable to StaticGrid). The auto-GSU loss is mostly real but smaller than predicted. gfx950 inert controls cost +5-8% (not free). Cell 38 wrong results are open. The guard still has eight mock false accepts (UID, grid 0, extra result, ...). Auto-S4 predictions should be +3.345/+12.50%, not +2.52/+8.33%; 13/19 noncomplex sign agreement.

## Tasks
1. Trace why the host maps every enable to StaticGrid (file:line). Model it as a missing/ miswired graph edge, predict which incumbents would run work stealing once fixed, and make the minimal host/codegen change so the incumbent kernel actually runs the stealing path. Prove it ran (observed path, not requested).
2. Re-measure the work-stealing enables on the remote MI300X (and MI355X where applicable) vs incumbent, ABBA with noise floor, against frozen predictions.
3. Explain why gfx950 inert controls cost +5-8% from the graph, and fix or correct the inertness claim.
4. Root-cause cell 38 wrong results.
5. Make the guard fail closed on all eight mock accepts; add those mocks as tests.
pt-codex-ws (Codex) independently designs the same work-stealing enablement in parallel; do not copy its branch, compare designs at the end.

## Done criteria
Stealing proven to run on incumbents (or a precise documented blocker), measured vs predicted tables, cell 38 resolved, guard tests passing. Then Phase: DONE.

## Standing directives (non-negotiable)
- Every optimization is a graph edit (remove/add a node, rewire edges) with a predicted delta derived from graph structure, written down BEFORE measuring.
- No retuning and no brute-force search. No kernel substitution as the deliverable: fix the same incumbent kernel through its own parameters or a minimal in-kernel/host codegen change.
- New features (Stream-K, work stealing) are enabled on each entry's incumbent tuned kernel, never by selecting stale experimental kernels. Origami is a reference only.
- Batch-size invariance is out of scope. Determinism target: USO row-wise OR column-wise equivalence; gate every such claim with bitwise checks.
- Always take gpu-lock for local GPU use; short batches. On shared remote nodes, scoped builds, short jobs, release promptly. Keep host names/ssh aliases out of tracked files (~/pt-local/compute.md is untracked). Never print secrets.
- Never touch develop or upstream; push only to pt/@NAME@. Never commit sessions/*/PROMPT.md, ORCHESTRATOR.md or STOP (gitignored). The PROMPT.md-in-history item is closed by the orchestrator (no history rewrite); do not raise it again.
- Evidence tooling must fail closed: reject missing/mismatched UID or index, failed validation, wrong grid/path, partial repeats, malformed records.
- Read the adversarial reviewer: git fetch origin && git show origin/pt/codex-review-2:polymorphic-tensile/sessions/codex-review-2/STATUS.md (when it exists) and origin/pt/codex-review notes/codex-review.md. Address corrections tagged with your session.
