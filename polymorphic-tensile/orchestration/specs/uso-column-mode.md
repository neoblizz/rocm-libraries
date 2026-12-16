# @NAME@: column-only USO mode on the same incumbent kernel, to StaggerU-on parity (gfx1201)

Builds directly on merged pt/graph-delta (read notes/graph-delta.md, tools/graph_delta.py, graph/graph-delta.json, data/graph_delta_samekernel_gfx1201.csv first).

## Context
graph-delta found the mechanism node K_START_SPREAD: StaggerU is the spread mechanism and its driver (StaggerUMapping, a runtime internal arg) indexes one free axis, so a free-index driver breaks only the output axis it indexes. With the stagger on and the driver on free0, 0/80 solutions were column(token)-non-uniform vs 76/80 shipped. The one-axis configuration is unreachable through the shipped uso attribute and needs a NEW mode value. The heuristic resolves mapping 0 on all eight LLM cells.

## Reviewer corrections to apply first (from pt/codex-review)
- Only 18/23 timing cells are at or below the published +2.04% noise floor, not 22/23 (five retained repeats exceed it). Correct notes/graph-delta.md and any summary that says 22/23.
- The four pinned timing solutions are not in the original 20-index correctness sample. Run the column-equivalence bitwise gate on exactly the pinned solutions used for timing.
- Check the reviewer's predeclared checks (14336/128/4096 idx 10660; 28672/512/8192 idx 10555; 4096/512/4096 idx 10555) and report against them.

## Tasks
1. Implement the column-only USO mode as a new mode value: the minimal host/attribute change in hipBLASLt that keeps StaggerU on and forces the column(token)-preserving StaggerUMapping on the same incumbent kernel. Express it as a graph edit (rewire the K_START_SPREAD driver edge) with predicted per-cell deltas before measuring.
2. Bitwise gates: column-wise equivalence across token counts and run-to-run, on every timed solution; report row-wise status for the record. No claim without the gate.
3. Parity: ABBA vs StaggerU-on on the graph-delta strata with measured noise floor. Target: within noise of StaggerU-on. Where a cell misses, explain it from the graph and propose the next minimal edit; do not retune.
4. Option B (two-sided-safe): GSU with GlobalSplitUCoalesced=0 (summation-index driver). Do the scoped device-library build with one solution regenerated at GSU>1, everything else held, as a controlled test with predicted delta and both-axis bitwise gates. pt-codex-remap independently pursues two-sided equivalence via panel remap; don't duplicate it; compare designs in your notes.

## Done criteria
Mode implemented and committed with bitwise-gated column equivalence, parity table vs SU-on with noise floor, option B measured (or a precise documented failure), reviewer corrections addressed. Then Phase: DONE.

## Standing directives (non-negotiable)
- Every optimization is a graph edit (remove/add a node, rewire edges) with a predicted delta derived from graph structure, written down BEFORE measuring.
- No retuning and no brute-force search. No kernel substitution as the deliverable: fix the same incumbent kernel through its own parameters or a minimal in-kernel/host codegen change.
- Origami is a reference only.
- Batch-size invariance is out of scope. Determinism target: USO row-wise OR column-wise equivalence; a column-only USO mode is in scope. Gate every such claim with bitwise checks.
- Always take gpu-lock (orchestration/gpu-lock.sh) for any GPU use; keep GPU batches short, the GPU is shared with other sessions.
- Keep host names and ssh aliases out of tracked files (use ~/pt-local/compute.md, untracked). Never print secrets.
- Never touch develop or upstream. Commit and push only to your own pt/@NAME@ branch.
- Read the adversarial reviewer's findings: git fetch origin && git show origin/pt/codex-review:polymorphic-tensile/sessions/codex-review/STATUS.md (and any review notes on that branch). Address every concrete correction that concerns your work, in STATUS.md.
