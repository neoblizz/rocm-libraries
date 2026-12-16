# Spec: graph-core - the graph of optimizations as THE deliverable (2026-12-16)

## Why this exists
User directive (2026-12-16 06:20 PST): the project goal is the GRAPH of optimizations. Parameters (and features/modes) are
nodes; edges carry constraint / derivation / codegen structure AND performance/substitution relations. Any optimization or
requirement is a graph edit (remove node / add node / rewire edges) whose predicted performance delta and the required
compensating parameter changes are read off the graph, so features and requirements can be enabled without retuning a library
(end goal: gfx1260). StaggerU/USO and Stream-K/work stealing are case studies. Overnight work drifted into case-study
engineering; this session re-centers on the graph. Standing directives in _common.md still apply (no retuning, no brute force,
no kernel substitution, origami is a reference only, USO row-or-column scope, gpu-lock).

## Read first
_common.md, notes/decisions.md, notes/param-graph.md (+ graph/param-graph.json, tools/param_graph_*.py),
notes/graph-edit-procedure.md (+ tools/graph_edit.py), notes/graph-delta.md (+ graph/graph-delta.json),
notes/streamk-graph-edit.md (+ graph/streamk-graph-edit.json), notes/su0-retune.md, notes/uniform-summation-order.md,
notes/uso-fp8.md, notes/uso-fp8-r2.md, notes/uso-column-mode.md, notes/codex-remap.md, notes/codex-remap-r2.md,
notes/feature-enable.md, notes/codex-ws.md, notes/codex-review.md, and the committed data/*.csv. Also any records appearing
under graph/edits/ from running sessions.

## Deliverables
1. SCHEMA (graph v2): graph/schema-v2.md + graph/graph-v2.json (or a small directory of JSON files) with
   - node kinds: tuning parameter, runtime/internal arg, feature/mode (e.g. USO, Stream-K, WorkQueueStealing), mechanism
     (e.g. K_START_SPREAD, tail-wave fill, partial-tile fixup cost), problem-regime variable (occupancy, K depth, batch/token
     count, dtype, arch, CU count);
   - structural edges: constraint, derivation, codegen (existing v1 kinds; recover missing predicate-guarded edges as
     tools/streamk_graph_edit.py did);
   - PERFORMANCE / SUBSTITUTION edges: source -> mechanism or node -> node, with SIGN, MAGNITUDE (functional form +
     parameters), REGIME CONDITIONS (occupancy, K depth, batch size, dtype, arch, ...), provenance (derivation or
     measurement) and confidence. Substitution edges state "X can supply the duty that Y supplied, in regime R, at cost c".
2. EDIT ALGEBRA: formal operations remove_node, add_node, rewire_edge (cut/redirect), each with propagation rules over
   constraint/derivation edges (forced closure), and a PREDICTED-DELTA MODEL computed from graph structure + regime
   (path-based: delta of an edit = sum/composition of performance-edge contributions along affected mechanism paths, with
   compensation found by searching substitution edges for the removed duty). tools/graph_core.py implementing: load graph,
   apply edit, compute forced closure, predict delta per regime, propose compensating parameter changes ranked by predicted
   recovery. Pure graph math; origami only as a labelled comparison.
3. INGEST every case study as graph content, with the measured deltas already in the repo (cite file + rows):
   - USO as a FIRST-CLASS node (feature/mode), not a hidden runtime clamp: its edges to StaggerU / StaggerUMapping /
     stride-shift (clamp), to row/column equivalence (constraint), to the selection gate (refusal clauses).
   - StaggerU removal (clamp:StaggerU=0) with the per-stratum measured deltas (su0-retune, graph-edit-procedure V1/V1b/V2,
     uso Q4).
   - uso=2 column mode (one-sided USO): rewire StaggerUMapping to the non-critical axis; measured deltas (graph-delta,
     uso-column-mode).
   - PanelPitchA / strip remap (codex-remap r2) as an ADDED node with a SUBSTITUTION edge to StaggerU (supplies the spread
     duty); measured deltas (e.g. gate128 vs SU-on).
   - Work stealing / Stream-K as added nodes with the WorkAssignment rewire and forced closure (feature-enable, codex-ws,
     streamk-graph-edit), including negative results (no stealing increment) and auto-GSU interaction.
   - DepthU / MacroTile0 rule as a substitution edge for StaggerU's duty (su0-retune Task 3, du_mt0).
   - option B (GSU with GlobalSplitUCoalesced=0) as a substitution edge, with its measured cost.
   Produce graph/measurements.csv: one row per measured edit x regime cell (edit id, arch, dtype, regime features, measured
   delta, noise floor, source file:row).
4. CALIBRATE AND EVALUATE the delta model against ALL existing measurements. Baselines: occ_roof (Spearman +0.475,
   magnitudes ~2.6x off) and the phase-3 stratum predictions (3/5 strata held). Fit only a small number of physically
   meaningful constants; report every constant's provenance.
   Held-out evaluation:
   - leave-one-case-study-out (USO/StaggerU, column mode, strip remap, Stream-K/WS, DepthU/MT0 ...);
   - leave-one-stratum-out (occupancy / K-depth / token-band strata).
   Report rank correlation (Spearman) and magnitude error (median |log ratio|, and fraction within noise) per fold.
   SUCCESS CRITERION: for a held-out case, the graph (not a human) points to the fix: i.e. given the edit (e.g. remove
   StaggerU) with that case's data held out, tools/graph_core.py ranks the actually-successful compensation (e.g.
   StaggerUMapping rewire, or strip remap) at or near the top, with a predicted delta within the stated band.
5. notes/graph-core.md: the schema, edit algebra, ingestion summary, calibration and held-out results, failures, and the
   path to gfx1260 (what the graph needs to transfer across arch: which edges are arch-parametric, which constants need
   per-arch calibration from public hardware facts).

## Coordination
- pt-codex-graph (Codex) independently builds a delta model and back-test and adversarially checks yours. It commits its
  own design first. Read its branch read-only (git fetch origin pt/codex-graph) only after your own model is committed;
  record agreements and disagreements in notes/graph-core.md.
- Running sessions (pt-uso-col-parity, pt-codex-col-parity, pt-feature-enable-p3) are steered to emit graph-edit records
  under graph/edits/ on their branches; ingest them (git fetch, read-only).
- GPU: you should not need it. If a targeted check of a graph prediction is essential, use gpu-lock briefly.

## Done criteria
Schema + edit algebra + ingestion + calibrated model + held-out evaluation written, committed and pushed to pt/graph-core;
STATUS.md canonical "Phase: DONE" with the held-out results summarized and an honest verdict on whether the graph points to
the fix for held-out cases.


## Addition (2026-12-16 06:29 PST, user): product-team deliverable + recovery patterns
The case-study engineering (PanelPitchA/strip remap, uso=2 column mode, the preference-reset fix, work-stealing enablement)
is also a deliverable for the hipBLASLt/TensileLite product teams. Every fix lands in two forms, kept current as it improves:
(a) a clean, reviewable, upstream-style patch series on its own pt/* branch with a short handoff note
    (polymorphic-tensile/handoff/<fix>.md: what it changes, bitwise and perf evidence, costs, limitations, tests);
(b) a RECOVERY PATTERN in the graph: "remove X => add/modify Y" (e.g. remove StaggerU => add remap node), with measured
    recovery and packing cost.
graph-core specifics:
- Represent recovery patterns formally in graph v2: a pattern = trigger edit (e.g. remove_node(StaggerU)) -> compensation
  edits (add_node(remap) / rewire_edge(StaggerUMapping)) + expected recovery (sign, magnitude, regime) + costs. Store in
  graph/patterns/*.json and implement pattern lookup in tools/graph_core.py.
- Ingest the existing fix branches as patterns and list their handoff status: which pt/* branches hold each fix, whether an
  upstream-style series and handoff note exist, and what is missing (report gaps; other sessions own their fixes' series).
- Held-out success is extended: for a held-out case the graph should PROPOSE the matching "remove X => add/modify Y" pattern
  (compensation + predicted recovery and cost) on its own, not just rank candidates; report whether it does per fold.
- Include a section in notes/graph-core.md on recovery patterns and the product-team handoff inventory.


## Future phase: visualization (2026-12-16 06:38 PST, user)
FUTURE goal, not to be built in this session and no visualization session is launched yet: an interactive, self-contained
graph viewer built in the repo (e.g. tools/graph_viz/) that produces a static HTML file opened locally on the compute
machine or the user's laptop. No internal data leaves AMD machines: no external CDNs, remote fonts, hosted services or
uploads; all libraries are vendored or inline.
The viewer should show:
- nodes coloured/shaped by kind (tuning parameter, runtime/internal arg, feature/mode, mechanism, regime variable);
- edges by type: constraint, derivation, codegen, and performance/substitution edges labelled with sign and magnitude;
- recovery patterns ("remove X => add/modify Y") with measured recovery and costs;
- regime filters (occupancy, K depth, batch/token count, dtype, arch);
- an "apply edit" mode: choose remove node / add node / rewire edge (e.g. remove StaggerU) and highlight the propagation
  over constraint/derivation edges, the predicted delta, and the proposed compensating changes / recovery pattern.
Requirement NOW for pt-graph-core and pt-codex-graph: keep the graph in a STABLE, DOCUMENTED, visualization-ready JSON
schema. Every node has a stable id, kind and label; every edge has a stable id, source, target, type, and for
performance/substitution edges sign, magnitude, regime conditions and provenance; recovery patterns and edit records
reference node/edge ids; schema version is recorded; changes to the schema are documented in graph/schema-v2.md. codex-graph
may keep its own files but must document their mapping to the canonical schema.
