# Spec: graph-edit-procedure (StaggerU line, phase 3; session pt-staggeru)

## Standing framing
Every optimization is a GRAPH EDIT: remove a node, add a node, or rewire edges of the tuning-parameter graph, with a
PREDICTED performance delta derived from the graph structure rather than brute-force search. NO RETUNING. GPU
measurements only validate specific predictions.
Scope: batch-size (across-M) invariance is out of scope. The determinism target is row-wise/column-wise equivalence via
USO (uniform summation order). See notes/decisions.md.

## Read first
Repo AGENTS.md/CLAUDE.md files, polymorphic-tensile/notes/* (especially notes/su0-retune.md Task 3 "compensation",
notes/staggeru.md, notes/param-graph.md, graph/param-graph.json, and notes/batch-invariance.md as reference for USO
behaviour), graph/param-graph.json, tools/param_graph_query.py, bench/gfx1201/su0_compensate.py, tools/su0_convert.py.

## Coordination with pt-uso
pt-uso owns USO row/column-equivalence correctness and the perf cost of USO itself (notes/uniform-summation-order.md,
branch pt/uniform-summation-order). You own the reusable graph-edit procedure and the compensation for USO-mandatory /
StaggerU-off. Do not redo pt-uso's correctness work; read its branch read-only (git fetch origin pt/uniform-summation-order;
git show FETCH_HEAD:polymorphic-tensile/notes/uniform-summation-order.md) and cite it. Share the GPU politely.

## Part (a): formalize the procedure
Formalize the algorithm that produced su0-retune's analytical top-3 selection into a reusable, documented procedure:
- polymorphic-tensile/notes/graph-edit-procedure.md with pseudocode, and
- polymorphic-tensile/tools/graph_edit.py implementing it (inputs: arch, logic files or entry set, the edit; outputs:
  per-entry predicted replacement candidates, predicted delta, and the guard decision).
The procedure must cover:
1. How parameters map to kernel traits: graph nodes (parameters, runtime args, solution identities) and edges
   (constraints, derivations, codegen coupling, trait/performance effects). Say which edges are causal/structural versus
   mere co-occurrence: su0-retune found the empirical WGM co-occurrence edge was NOT a useful substitution signal
   (median winner rank ~550/780), while tile geometry (DepthU descending, then MacroTile0 ascending) was (median rank 24).
2. Candidate generation: which existing solutions (or runtime-arg settings) are reachable neighbours after the edit.
3. Scoring and traversal: how candidates are ranked from graph structure, with the predicted-delta model.
4. Incumbent guard: keep the incumbent unless a candidate is predicted (and later validated) better; su0-retune showed
   this caps the downside (its guard arm went from +16.09% to +6.28% on the worst-case set).
5. Predicted delta: an explicit prediction per entry/stratum, so validation compares measurement to prediction.
Express "remove StaggerU" and "USO-mandatory" as graph edits (remove/clamp the StaggerU node and its edges, rewire the
selection edges that depended on it) and describe how the same procedure generalizes to other edits (e.g. adding a node
such as work-stealing), so pt-streamk can reuse it.
Back-test the procedure offline against su0-retune's recorded compensation data (bench/gfx1201/results, data/) if
available, reporting the fraction of achievable gain captured versus brute force, without new GPU sweeps.

## Part (b): apply to USO-mandatory / StaggerU-off on gfx1201
Derive compensatory parameter settings without retuning: pick existing solutions or runtime args such as
WorkGroupMapping, based on the procedure's predictions. Produce a decisions table
(polymorphic-tensile/data/graph_edit_uso_gfx1201.csv) with predicted deltas.
Validate ONLY the predictions: a small GPU A/B via polymorphic-tensile/orchestration/gpu-lock.sh (short resumable
batches, bench/gfx1201/gpu_busy_check.sh first, ABBA, >= 3-4 repeats, measured noise floor; never ship on one-shot
timings). Compare measured vs predicted, and report honestly where the prediction fails.
Reuse the baseline build ~/pt-build/gfx1201/release read-only; raw data to ~/pt-data/staggeru/.

## Deliverables
notes/graph-edit-procedure.md, tools/graph_edit.py, data/graph_edit_uso_gfx1201.csv, validation scripts and compact CSVs.

## Done criteria
Parts (a) and (b) complete or explicitly blocked with reasons; committed and pushed to pt/staggeru; STATUS.md has the
canonical line "Phase: DONE".
