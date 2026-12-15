# Spec: param-graph (research)

## Objective
Build the first version of the TensileLite tuning-parameter graph: an inventory of solution/tuning parameters, their
definitions, defaults, validity constraints, the kernel-generation code paths each touches, and the dependencies /
co-variation between them, plus tooling to measure how each parameter is actually set in the shipped logic per arch.

## Tasks
1. Inventory parameters: find where solution parameters are declared and defaulted in tensilelite (e.g. Common/
   globalParameters, validParameters, defaultSolution / defaultBenchmarkCommonParameters, Solution / SolutionStructs
   assignDerivedParameters, KernelWriter*, Components/). For each parameter: name, where defined (path:line), default,
   allowed values, derived-from / derives, rejection rules (where a solution is rejected and why), and which codegen
   files/functions read it.
2. Edges: classify relations as (a) hard constraint (rejection rule), (b) derivation (param computed from others),
   (c) codegen coupling (both read in the same code region / one changes behavior of the other), (d) empirical
   co-variation in shipped logic (from step 3). Each edge carries evidence (path:line or statistic).
3. Write polymorphic-tensile/tools/logic_param_stats.py: parse logic YAMLs under asm_full/<arch> (they are large;
   stream/libyaml CLoader, multiprocessing ok), extract per-solution parameter values, and emit per-arch distributions
   (counts per value), plus pairwise co-occurrence/mutual-information for the top parameters. Output CSV/JSON to
   ~/pt-data/param-graph/ and commit only compact summaries. Run it for gfx1200, gfx1201, gfx1250, gfx1151, gfx942
   (aquavanjaram) and gfx950 at minimum.
4. Emit polymorphic-tensile/notes/param-graph.md (human readable: method, parameter table grouped by subsystem —
   tile/macro-tile, depth-U, global read/local read/LDS, prefetch, GSU/StreamK/WorkGroupMapping/StaggerU,
   store/epilogue, ISA/arch features — key constraints, notable per-arch differences, open questions) and
   polymorphic-tensile/graph/param-graph.json (nodes: {id, subsystem, default, values, defined_at, codegen_refs};
   edges: {src, dst, kind, evidence}). Include a small script or notes on how to query it (e.g. "what does StaggerU
   touch?").
5. Highlight specifically everything relevant to StaggerU (and its neighbors) and to Stream-K / work-stealing, since
   those are the two case studies.

## Done criteria
- param-graph.md, graph/param-graph.json, tools/logic_param_stats.py committed and pushed; stats run for the archs above.
- >= 80% of parameters in the validParameters-style table covered, each with a definition location.
- STATUS.md Phase: DONE with summary.
No benchmarking in this session.

## Addendum (orchestrator)
- Study shared/origami in depth: what parameters/features it models, how it scores/selects solutions, how it is
  calibrated, which archs it supports (RDNA? gfx1201?). In notes/param-graph.md add a section "Origami as the analytical
  base": what our graph adds or should feed into it, and how parameters in your graph map to origami's inputs.
- Skim the vmijovic/streamk-rdna-findings campaign archive for Origami distillation lessons on RDNA.
