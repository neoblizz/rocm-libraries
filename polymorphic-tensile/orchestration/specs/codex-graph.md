# Spec: codex-graph (Codex) - independent delta model + back-test for the graph of optimizations; adversarial check of pt-graph-core

## Context
Read specs/graph-core.md (the Claude session pt-graph-core works to it) and _common.md "THE GRAPH IS THE DELIVERABLE".
The goal is a graph of optimizations whose edits (remove/add node, rewire edges) yield predicted deltas and compensating
parameter changes read off the graph, without retuning. Standing directives apply.

## Independence rule
Design and COMMIT your own schema-light delta model and back-test BEFORE reading pt/graph-core's model. Record the SHA of
your design commit in STATUS.md. Only then git fetch origin pt/graph-core and compare.

## Tasks
1. From the committed notes and data/*.csv (see the reading list in specs/graph-core.md), build graph/codex/measurements.csv
   (one row per measured edit x regime cell, with source file:row) independently.
2. Build your own predicted-delta model from graph structure + regime (performance/substitution edges with sign, magnitude
   and regime conditions), in tools/codex_graph_model.py; keep constants few and physically meaningful, with provenance.
3. Back-test: leave-one-case-study-out and leave-one-stratum-out; report Spearman and magnitude error (median |log ratio|,
   fraction within noise) per fold; compare with occ_roof (Spearman 0.475, ~2.6x magnitude error) and the phase-3 strata
   (3/5 held). Success = for a held-out case the model points to the fix that actually worked.
4. Adversarial check of pt-graph-core (after your design commit): re-derive its measurements table, look for leakage between
   folds, overfitting, cherry-picked cells, mismatched regimes, wrong signs; write concrete corrections to
   ~/pt-worktrees/graph-core/polymorphic-tensile/sessions/graph-core/ORCHESTRATOR.md (APPEND a dated "Codex graph review"
   section; never delete existing text) and to notes/codex-graph.md on your branch.
5. notes/codex-graph.md: model, back-test, comparison, findings.

## Done criteria
Committed and pushed to pt/codex-graph; STATUS.md canonical "Phase: DONE" once pt-graph-core is DONE and your final
comparison is written. No GPU needed; if used, only via gpu-lock briefly.


## Addition (2026-12-16 06:29 PST, user): product-team deliverable + recovery patterns
Every fix lands in two forms: (a) a clean, reviewable, upstream-style patch series on its own pt/* branch with a short
handoff note (what it changes, bitwise and perf evidence, costs, limitations, tests), kept current as the fix improves;
(b) a "remove X => add/modify Y" recovery pattern in the graph (e.g. remove StaggerU => add remap node, with measured
recovery and packing cost) that the graph should later propose on its own for held-out cases.
codex-graph specifics: extract recovery patterns independently from the committed data; in the held-out back-test report
whether the model proposes the correct pattern per held-out case; in the adversarial check, verify graph-core's patterns
against the measured recoveries/costs and note gaps in the handoff inventory. Same independence rule as before.
