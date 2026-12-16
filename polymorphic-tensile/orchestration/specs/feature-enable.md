# Spec: feature-enable - a reusable procedure for safely enabling a new feature across mature shipped libraries

## Decisions in force (notes/decisions.md)
- Standing directive: every optimization is a graph edit (remove/add node, rewire edges) with a predicted delta from
  structure; NO RETUNING / brute-force search; GPU only validates predictions.
- origami is a REFERENCE ONLY, not in the active path.
- Kernel substitution is rejected; work within the SAME kernel/solution.
- 22:37: the Stream-K conclusion "select the existing ~35K experimental gfx942 Stream-K solutions" is rejected. Those
  kernels were tuned long ago and do not compare with the actively tuned grid-based library; experimental flags are useless.
- Batch-size (across-M) invariance is out of scope.

## Read first
Repo AGENTS.md/CLAUDE.md files and polymorphic-tensile/notes/*, especially notes/decisions.md, notes/graph-edit-procedure.md
(+ tools/graph_edit.py), notes/streamk-graph-edit.md (+ tools/streamk_*.py, graph/streamk-graph-edit.json),
notes/param-graph.md, notes/param-streamk-policy.md, notes/graph-delta.md if present (branch pt/graph-delta, read-only via
git fetch), graph/param-graph.json.

## Goal
Define a reusable FEATURE-ENABLEMENT procedure framed as graph edits. For each shipped size entry, take the INCUMBENT tuned
kernel (keep its MacroTile, DepthU, and other tuned parameters) and apply the feature as an edit to that SAME kernel.
- For Stream-K: add the Stream-K node and rewire WorkAssignment StaticGrid -> StreamK / Hybrid, then derive the forced
  closure: new code objects, workspace / partials buffer, fixup kernels, GSU interaction, validity constraints, host
  dispatch requirements.
- Predict the per-entry delta from structure: primarily tail-wave / tile quantization versus CU count, plus fixup and
  partial-tile cost, occupancy, and K depth.
- Enable only where the predicted win is confirmed by a guarded short check; keep the incumbent elsewhere.
- No flags, no stale-kernel selection, no retuning, no brute force.

## Worked cases
(a) StaggerU removal / USO-mandatory on gfx1201: express it in the same procedure as a same-kernel edit. Cross-reference
    pt/graph-delta (branch pt/graph-delta, notes/graph-delta.md) and do NOT duplicate its work.
(b) Stream-K addition on gfx942 (MI300X) and gfx950 (MI355X): the main worked case. For each shipped entry's incumbent
    grid-based solution, derive the StreamK/Hybrid variant of that same solution, check it generates (CPU codegen), and
    predict the delta.

## Phase 1 (this phase): analysis, CPU codegen/asm checks, prediction tables
1. Formalize the procedure: notes/feature-enable.md with pseudocode, and tools/feature_enable.py implementing it
   (inputs: arch, feature/edit, shipped logic; outputs: per-entry incumbent, edited variant descriptor, forced closure,
   predicted delta and band, enable/keep decision pending the guarded check).
2. Forced closure for Stream-K on the incumbent: which parameters change or are forced (GSU -> 0, accumulation/partials,
   persistent settings, XCC mapping, etc.), citing file:line; whether the variant is valid for that incumbent.
3. CPU codegen/asm checks: generate the incumbent and its Stream-K/Hybrid variant with the TensileLite generator on CPU for a
   representative sample of gfx942 and gfx950 incumbents; report code-object differences (instructions, VGPR/SGPR, fixup),
   and failures/rejections with reasons.
4. Prediction tables: per regime (tiles/CU, tail-wave fill, K iterations, tile size) the predicted delta with provenance
   for every constant; data/feature_enable_streamk_<arch>.csv for gfx942 and gfx950. Include the guarded-check design:
   the minimal set of entries whose measurement would confirm or refute each regime prediction.
5. Express case (a) in the procedure and cite pt/graph-delta's findings.
6. Write the phase-2 plan (below).

## Phase 2 (later): remote validation on MI300X / MI355X
Only after phase 1 is DONE. You may proceed to phase 2 yourself if your predictions are concrete and the guarded-check set is
defined; otherwise stop at Phase: DONE for phase 1 and say so. Remote hosts are listed only in the untracked
~/pt-local/compute.md; they need the VPN; use Slurm where present; check GPU usage first; be a good citizen on shared
machines. Phase 2 runs only the guarded short checks of the predictions, never sweeps. Do not put host names in tracked files.
The local GPU is shared with pt-graph-delta and pt-uso-fp8; phase 1 should be CPU-only.

## Deliverables
notes/feature-enable.md, tools/feature_enable.py, prediction tables under data/, CPU codegen check scripts and compact results.

## Done criteria
Phase 1 complete or explicitly blocked; committed and pushed to pt/feature-enable; STATUS.md canonical line "Phase: DONE"
(state whether phase 2 was started).
