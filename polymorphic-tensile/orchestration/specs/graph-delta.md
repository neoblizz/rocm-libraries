# Spec: graph-delta (round 2) - predicted performance deltas from graph structure, no origami in the active path

## Decision in force
origami is a REFERENCE ONLY, not in the active path (notes/decisions.md, 2026-12-15 22:10). Derive predicted deltas from
graph structure and problem regime. Use origami only as a labelled comparison baseline, or if the graph math hits a wall
(then say so explicitly). Standing directive: every optimization is a graph edit with a predicted delta from structure;
NO RETUNING / brute-force search; GPU only validates predictions. Batch-size invariance is out of scope.

## Read first
Repo AGENTS.md/CLAUDE.md files and polymorphic-tensile/notes/*, especially notes/decisions.md,
notes/graph-edit-procedure.md (+ tools/graph_edit.py), notes/uniform-summation-order.md, notes/su0-retune.md,
notes/param-graph.md, graph/param-graph.json.

## Starting point (phase 3 findings to build on)
- notes/graph-edit-procedure.md: stratification is reliable; magnitude prediction is weak (3 of 5 strata held, low-occupancy
  biased low, saturated-longK falsified). The diversified shortlist (qe_tw + du_mt0) + guard reached +5.35% vs brute +0.34%
  on the worst small-batch set (85% of recovery). du_mt0 was hand-found/fitted on a 10-shape corpus; qe_tw was chosen from
  ~6 candidates on that corpus. StaggerU has zero codegen edges in the v1 graph, so the substitution trait was named by hand.
- 13,406 gfx1201 entries previously treated as safe (origami "Class 1", numMT_K > 64) are low-occupancy or transition and
  are the riskiest; V1 showed occupancy, not numMT_K, governs the stagger's value.
- notes/uniform-summation-order.md: USO-mandatory == StaggerU clamped to 0 at launch; cost concentrates in the 128-512
  token band (+24.1% geomean at 128, +4.1% at 512); below 128 tokens equivalence already holds without USO; the per-GEMM
  policy hands that band to compensation.

## Tasks
1. Define a PERFORMANCE / SUBSTITUTION edge type in the graph: for an edit (node removed/clamped), an edge from the edited
   node to a candidate compensating parameter (or kernel trait), carrying a SIGN and a MAGNITUDE derived analytically from
   structure and regime (occupancy = tiles / CU along the short free dimension, K depth in DepthU tiles, tail-wave fill,
   tiles per CU, bytes per K-step, cache-line/channel geometry from public hardware constants). Write the derivation
   (formulas, assumptions, units) in notes/graph-delta.md. Extend graph/param-graph.json (or add graph/graph-delta.json)
   and tools/graph_delta.py. Recover missing structural edges the v1 graph misses where needed (see
   tools/streamk_graph_edit.py policy-edges for the predicate-guard problem).
2. Replace origami-dependent or hand-found ranking/stratification with this model: predicted delta of the edit per entry,
   and predicted delta of each candidate substitute, producing a shortlist and guard decision. State every constant's
   provenance. Compare against the phase-3 procedure and (labelled) origami as baselines.
3. Validate offline by leave-one-shape-out (and leave-one-regime-out) against recorded enumerations
   (~/pt-data/su0-retune/task3/candidates.csv and any committed results CSVs), reporting fraction of achievable gain,
   worst entry, and calibration of predicted vs measured deltas.
4. Apply to USO-mandatory on gfx1201, specifically (a) the 128-512 token band handed off by pt-uso and (b) the 13,406
   risky entries. Produce data/graph_delta_uso_gfx1201.csv with predictions, shortlists and guard decisions.
5. Minimal GPU A/B under polymorphic-tensile/orchestration/gpu-lock.sh only to check stated predictions (short resumable
   batches, gpu_busy_check.sh first, ABBA, >= 4 repeats, measured noise floor). Report predicted vs measured honestly.
6. Write notes/graph-delta.md: model, derivations, validation, application results, what is still open, and whether the
   graph math hit a wall anywhere.

## Coordination
pt-uso-fp8 owns USO correctness gaps (mixed fp8/bf8 strata) and end-to-end per-GEMM policy validation. Share findings via
notes (read branch pt/uso-fp8 read-only with git fetch). Do not duplicate its work.

## GPU etiquette
Every GPU command via gpu-lock.sh, short batches (<= ~10 min), release between batches. Reuse ~/pt-build/gfx1201/release
read-only; own build dir if needed. Raw data to ~/pt-data/graph-delta/.

## Done criteria
Tasks complete or explicitly blocked; committed and pushed to pt/graph-delta; STATUS.md canonical line "Phase: DONE".
