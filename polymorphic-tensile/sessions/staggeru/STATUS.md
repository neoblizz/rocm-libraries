# STATUS — staggeru (phase 3: graph-edit-procedure)

## Phase
RESEARCH

## Orchestrator steering
- ORCHESTRATOR.md: the one-time history rewrite was completed in phase 1 and recorded then
  ("history rewrite: done"). No new steering as of this checkpoint.
- Standing directive (2026-12-15 18:11 PST) acknowledged: every optimization is framed as a GRAPH
  EDIT with a predicted delta; NO RETUNING; GPU measurements validate specific predictions only.
- Scope: batch-size (across-M) invariance out of scope; target is row/column equivalence via USO.

## Done
- Phase 1 (notes/staggeru.md) and phase 2 (notes/su0-retune.md) complete and merged; this phase
  starts from their results.
- Orientation for phase 3: read su0-retune.md Task 3 (the compensation result to formalize),
  param-graph.md §2.3 edge kinds and §5.4 StaggerU neighbourhood, graph/param-graph.json
  (456 nodes, 4023 edges: 2116 codegen, 869 derivation, 618 constraint, 420 empirical),
  bench/gfx1201/su0_compensate.py (the ad-hoc ranker to be generalized), tools/su0_convert.py.
- Read pt-uso's note read-only (git fetch origin pt/uniform-summation-order). Key tie-in for
  part (b): USO does not exclude staggered solutions, it **clamps StaggerU to 0 at launch**
  (ContractionSolution.cpp:1705-1710), and its gate refuses nothing on gfx1201. So
  "USO-mandatory" is the same world su0-retune measured with TENSILE_DISABLE_STAGGERU=1:
  stagger off, selection unchanged.
- Located the offline back-test corpus: ~/pt-data/su0-retune/task3/candidates.csv — 10 shapes x
  778 timed candidates with full solution-name tokens. Part (a)'s back-test needs no GPU.

## Next
- Part (a): write tools/graph_edit.py (edit model, candidate generation, scoring, guard,
  predicted delta) and notes/graph-edit-procedure.md; back-test out-of-sample (leave-one-shape-out,
  since su0-retune's rule was fitted on this same corpus) against the 7800-row ground truth.
- Part (b): apply to USO-mandatory on gfx1201, emit data/graph_edit_uso_gfx1201.csv with predicted
  deltas, then a small ABBA GPU A/B that tests the predictions only.

## Blockers
- None.

## Last-updated
2026-12-15T18:30:00-08:00

Summary:
- Phase: RESEARCH — phase 3 (graph-edit procedure) just started, oriented
- Inputs located: param-graph.json, su0-retune Task 3 rule, 7800-row offline ground truth
- USO-mandatory == StaggerU clamped to 0 at launch, selection unchanged (cited from pt-uso)
- Back-test must be leave-one-shape-out: su0-retune fitted its rule on this same corpus
- Next: tools/graph_edit.py + notes/graph-edit-procedure.md, then the gfx1201 decisions table
