# Spec: uso-fp8 (round 2) - close the USO gaps: mixed fp8/bf8 strata and end-to-end per-GEMM policy validation

## Decision in force
origami is a REFERENCE ONLY, not in the active path (notes/decisions.md, 2026-12-15 22:10). Prefer derivations from graph
structure; label any origami use as a comparison. Standing directive: graph edits with predicted deltas from structure;
NO RETUNING. Batch-size (across-M) invariance is out of scope; the determinism target is row/column equivalence via USO.

## Read first
Repo AGENTS.md/CLAUDE.md files and polymorphic-tensile/notes/*, especially notes/decisions.md,
notes/graph-edit-procedure.md (+ tools/graph_edit.py), notes/uniform-summation-order.md, notes/su0-retune.md,
notes/param-graph.md, graph/param-graph.json.

## Starting point
notes/uniform-summation-order.md (branch pt/uniform-summation-order, merged): USO already exists and its contract is the
row/column target; it refuses nothing on gfx1201 for f16/bf16/f32/f64/int8; without it every gfx1201 solution breaks one
axis, with it none does; cost +5.87% geomean, peak +24.1% at 128 tokens; proposed per-GEMM policy enables USO only where
the closed-form rule says equivalence would break (roughly tokens >= 128 for TN nn.Linear). Residual gaps: mixed fp8/bf8
strata unmeasured (288 of 550 benchset rows); the policy is a proposal, not validated end to end; 128-token cost
divergence vs su0-retune unreconciled.

## Tasks
1. Mixed fp8/bf8 strata: determine the correct hipblaslt-bench / API mapping for fp8 (F8) and bf8 (B8) inputs and outputs,
   including mixed combinations and scaling, cite file:line. Extend the row/column uniformity harness to these dtypes.
   Check: does the USO gate refuse anything for these dtypes on gfx1201? Does USO deliver row and column equivalence there?
   Which parameters break it? CPU/source analysis first, GPU confirmation second.
2. Cost of USO on the fp8/bf8 strata, ABBA with measured noise floor, by token band.
3. End-to-end per-GEMM policy validation: implement the proposed policy as a runnable configuration (e.g. a wrapper or
   bench driver that sets the USO descriptor attribute per GEMM from the predictor, using graph-structure rules rather than
   origami where possible) and validate end to end on the baseline LLM shape set: correctness (row/column equivalence holds
   wherever required) and perf cost versus always-off and always-on. State predictions before measuring.
4. If cheap, reconcile the 128-token cost divergence between uso (+24%) and su0-retune (+14%) by checking shape sets and
   timing methods.
5. Write notes/uso-fp8.md with results, verified vs measured vs hypothesis, and remaining gaps.

## Coordination
pt-graph-delta owns the predicted-delta model and compensation for the 128-512 token band and the 13,406 risky entries.
Share findings via notes (read branch pt/graph-delta read-only with git fetch). Do not duplicate compensation work.

## GPU etiquette
Every GPU command via polymorphic-tensile/orchestration/gpu-lock.sh, short resumable batches, bench/gfx1201/gpu_busy_check.sh
first. The GPU is shared with pt-graph-delta. Reuse ~/pt-build/gfx1201/release read-only. Raw data to ~/pt-data/uso-fp8/.

## Done criteria
Tasks complete or explicitly blocked; committed and pushed to pt/uso-fp8; STATUS.md canonical line "Phase: DONE".
