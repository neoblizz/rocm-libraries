# @NAME@: uso-fp8 round 2 — close the unmeasured strata

Round 1 (pt/uso-fp8) is DONE and merged. Read its STATUS (sessions/uso-fp8/STATUS.md), notes and tools/logic_dtype_map.py first.

## Tasks
1. Measure the USO cost on the strata round 1 did not: f8/f8 and bf8/bf8 pairs, and the 128/512/2048/8192 token bands, ABBA with measured noise floor. State a predicted cost per stratum from the graph before measuring.
2. Resolve the per-GEMM policy cost half: design the three-arm comparison with enough repeats (or a robust statistic chosen in advance) to resolve a few-point difference given the heavy tail; report the geomean only if resolved.
3. Re-validate the corrected rule axis_extent > MT_min_along_axis on the new dtypes with bitwise column/row gates.
4. Coordinate: pt-uso-column-mode implements a column-only USO mode; where relevant, report what that mode would cost on fp8 strata (prediction only, unless its build is available on its branch).

## Done criteria
Strata table complete with noise floors, policy cost resolved or a precise documented reason, rule validated on new dtypes. Then Phase: DONE.

## Standing directives (non-negotiable)
- Every optimization is a graph edit (remove/add a node, rewire edges) with a predicted delta derived from graph structure, written down BEFORE measuring.
- No retuning and no brute-force search. No kernel substitution as the deliverable: fix the same incumbent kernel through its own parameters or a minimal in-kernel/host codegen change.
- Origami is a reference only.
- Batch-size invariance is out of scope. Determinism target: USO row-wise OR column-wise equivalence; a column-only USO mode is in scope. Gate every such claim with bitwise checks.
- Always take gpu-lock (orchestration/gpu-lock.sh) for any GPU use; keep GPU batches short, the GPU is shared with other sessions.
- Keep host names and ssh aliases out of tracked files (use ~/pt-local/compute.md, untracked). Never print secrets.
- Never touch develop or upstream. Commit and push only to your own pt/@NAME@ branch.
- Read the adversarial reviewer's findings: git fetch origin && git show origin/pt/codex-review:polymorphic-tensile/sessions/codex-review/STATUS.md (and any review notes on that branch). Address every concrete correction that concerns your work, in STATUS.md.
