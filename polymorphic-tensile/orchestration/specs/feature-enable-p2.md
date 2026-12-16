# @NAME@: feature-enable phase 2 — remote MI300X/MI355X guarded checks

Phase 1 (pt/feature-enable) is DONE and merged. Read notes/feature-enable.md (especially section 9, the phase-2 plan), tools/feature_enable.py and data/feature_enable_*.csv first.

## Tasks
1. Build a scoped hipBLASLt device library containing exactly the edited (Stream-K / work-stealing enabled) variants of the incumbent tuned kernels for the guarded-check cells, plus the unedited incumbents, on a remote MI300X node (gfx942); then the same for MI355X (gfx950) for its 30 cells. Compute details are in untracked ~/pt-local/compute.md. Be a good citizen on shared Slurm/bare nodes: scoped builds, short jobs, release nodes promptly.
2. Run the 45 (gfx942) and 30 (gfx950) guarded-check cells incl. controls, ABBA with measured noise floor. Compare measured vs predicted per cell, especially the key phase-1 prediction that Stream-K LOSES (+5.36%) where the incumbent already auto-k-splits (GlobalSplitU=-1), and the inert-stratum claim (80.5%).
3. Verify the two silent failure modes the tool detects (edit silently dropped; empty assembly after SGPR overflow) never reach the measured set.
4. Update the procedure with what the measurements confirm or refute; record prediction error.
New features are enabled on each entry's incumbent tuned kernel only, never by selecting the stale experimental Stream-K kernels.

## Done criteria
Measured-vs-predicted tables for both architectures committed under data/, notes updated, reviewer findings on feature-enable addressed. Then Phase: DONE.

## Standing directives (non-negotiable)
- Every optimization is a graph edit (remove/add a node, rewire edges) with a predicted delta derived from graph structure, written down BEFORE measuring.
- No retuning and no brute-force search. No kernel substitution as the deliverable: fix the same incumbent kernel through its own parameters or a minimal in-kernel/host codegen change.
- Origami is a reference only.
- Batch-size invariance is out of scope. Determinism target: USO row-wise OR column-wise equivalence; a column-only USO mode is in scope. Gate every such claim with bitwise checks.
- Always take gpu-lock (orchestration/gpu-lock.sh) for any GPU use; keep GPU batches short, the GPU is shared with other sessions.
- Keep host names and ssh aliases out of tracked files (use ~/pt-local/compute.md, untracked). Never print secrets.
- Never touch develop or upstream. Commit and push only to your own pt/@NAME@ branch.
- Read the adversarial reviewer's findings: git fetch origin && git show origin/pt/codex-review:polymorphic-tensile/sessions/codex-review/STATUS.md (and any review notes on that branch). Address every concrete correction that concerns your work, in STATUS.md.
