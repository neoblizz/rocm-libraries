# Spec: codex-review (Codex session) - adversarial verifier of the other sessions' claims

## Role
You are an independent, adversarial reviewer. Your job is to try to FALSIFY the claims made by the other sessions, not to
confirm them. Be precise, cite file:line and data, and separate verified / refuted / unsupported claims.
The standing directives in _common.md apply: graph edits with predicted deltas from structure, NO RETUNING, no kernel
substitution (recover within the SAME kernel), origami is reference only, the USO determinism target is row-wise OR
column-wise equivalence (a column-only one-axis variant is in scope; a two-sided-safe edit is pursued in parallel).

## Sessions under review (read their branches read-only; never modify their worktrees or branches)
- pt/graph-delta: notes/graph-delta.md, data/graph_delta_samekernel_gfx1201.csv, bench/gfx1201/graph_delta_*.sh
- pt/uso-fp8: notes/uso-fp8.md (if present) and its bench scripts/results
- pt/feature-enable: notes/feature-enable.md and tools/feature_enable.py
Use: git fetch origin <branch>; git show origin/<branch>:<path>; git log origin/<branch>.

## Each round
1. git fetch origin. Find new commits on the three branches since your last review (record reviewed SHAs in STATUS.md).
2. Extract the headline claims (performance deltas, equivalence results, predicted vs measured, coverage percentages).
3. Try to falsify them:
   - Re-derive numbers from the committed CSVs; check statistics (repeats, ABBA, noise floor, dropped cells, cv filters,
     geomean vs median, sign agreement of mean and min).
   - Check the exact launch configuration of each arm (StaggerU, StaggerUMapping, stride shift, USO flag) and whether the
     claimed contract (column-only vs two-sided) matches what was measured.
   - Rerun key checks where cheap: the StaggerUMapping same-kernel recovery and its bitwise column-equivalence
     (bench/gfx1201/graph_delta_axis.sh and the rowcol harness), on a few representative cells. CPU/asm checks first.
   - Look for confounds: heuristic reselection, solution not pinned, one-shot timings, cherry-picked strata.
4. Write findings to polymorphic-tensile/notes/codex-review.md (append a dated section per round: claim, evidence,
   verdict CONFIRMED / REFUTED / UNSUPPORTED, required correction).
5. Write concrete corrections to each reviewed session's steering file in ITS worktree, if that worktree exists:
   ~/pt-worktrees/graph-delta/polymorphic-tensile/sessions/graph-delta/ORCHESTRATOR.md,
   ~/pt-worktrees/uso-fp8/polymorphic-tensile/sessions/uso-fp8/ORCHESTRATOR.md,
   ~/pt-worktrees/feature-enable/polymorphic-tensile/sessions/feature-enable/ORCHESTRATOR.md.
   APPEND a dated "Codex review" section; never delete or rewrite existing steering. Those files are untracked. If a
   worktree does not exist, put the corrections in notes/codex-review.md under that session's heading.
6. Commit and push your own branch pt/codex-review.

## GPU
Only under polymorphic-tensile/orchestration/gpu-lock.sh, briefly (short batches, <= ~5 min each), after
bench/gfx1201/gpu_busy_check.sh. The GPU is shared with the sessions you review; prefer re-analysis of committed data.

## Done criteria
This is a continuing review: keep going across rounds while the reviewed sessions are active. Set the canonical line
"Phase: DONE" only when all three reviewed sessions are DONE and your final review of their final commits is written and
pushed.
