# Spec: uniform-summation-order / USO (row-wise and column-wise equivalence on gfx1201; phase 3, case study 1)

## Scope (user decision, 2026-12-15)
Batch-size (across-M) invariance is EXPLICITLY OUT OF SCOPE. Do not investigate or measure it as a goal. The determinism
target for the RL "zero logP difference" goal is row-wise or column-wise equivalence via USO (uniform summation order):
every identical row of the relevant input gives a bitwise identical output row, and likewise for columns. See
notes/decisions.md.

## Read first
- polymorphic-tensile/sessions/@NAME@/PROMPT.md is this spec plus _common.md; also read the repo AGENTS.md/CLAUDE.md files
  and polymorphic-tensile/notes/*.
- notes/su0-retune.md (StaggerU removal on gfx1201: removal costs 7-20% on small-batch shapes, recoverable via selection;
  Task 0 proved StaggerU/Stride/Mapping are codegen-inert; E1(b) row uniformity breaks only for some solutions).
- notes/staggeru.md (sections 2 numerics, 3 semantics), notes/param-graph.md (sections 5, 7), notes/baseline-gfx1201.md.
- Reference only: notes/batch-invariance.md and bench/gfx1201/{invariance_harness.cpp,row_uniformity_harness.cpp,
  analyze_invariance.py,arm_ab.sh,uso_on_policy_kernel_ab.sh,...}. It reports 12 summation-order signatures, that
  hipBLASLt's existing USO mode forces StaggerU=0, and that the existing USO gate refuses nothing on gfx1201 f16.
  Reuse its harnesses and signatures where they help the row/column question; ignore its across-M conclusions except as
  background.
- projects/hipblaslt/harness/{HARNESS.md,ab.md,PROFILING.md}; shared/stinkytofu/harness/compare.md; shared/origami.

## Questions to answer
1. Semantics: what exactly does USO do in hipBLASLt/TensileLite (host flag / matmul-desc attribute, which solution
   parameters it forces or which solutions it excludes, whether it is exposed to users, e.g. from the framework side)?
   Cite file:line.
2. Can USO be applied to get row-wise and/or column-wise equivalence across the gfx1201 hipBLASLt/TensileLite solution
   space? Define the check precisely: build inputs where many rows (and separately many columns) of op(A) / op(B) are
   identical, and compare the corresponding output rows/columns bitwise, for every solution the library could select
   (enumerate with --all / solution indices, not just the heuristic pick). Cover fp16 and bf16, the layouts used by
   PyTorch linear (TN) and the other transpose combinations, and a representative set of shapes (the baseline LLM set in
   bench/gfx1201/shapes.sh plus the stratified set data/benchset_gfx1201.csv).
3. Which solution parameters break row/column equivalence: StaggerU (and Stride/Mapping), GSU/split-K and its
   GlobalAccumulation modes, Stream-K, DepthU, tile size / workgroup mapping, the handwritten M=1 / wvSplitK paths,
   epilogue/accumulation dtypes, anything else? For each: does it break rows, columns, both, or neither, and why
   (summation order argument backed by CPU/asm inspection)? Does USO fix it, and if not, what would?
4. Perf cost: USO-compliant selection (USO on, and/or restricting selection to solutions that are row/column equivalent)
   vs the current library, on gfx1201, with ABBA interleaving and a measured noise floor. Report geomean, worst case,
   by shape class.
5. Tie-in with StaggerU removal: since USO already forces SU=0, how does USO-compliant selection relate to the su0-retune
   results (7-20% small-batch cost recoverable via selection)? Can the su0 compensation choices be constrained to
   USO-compliant solutions, and what does that cost? Propose the combined analytical policy.

## Method
- CPU/asm analysis first: inspect generated code / solution parameters to predict which parameters change the summation
  order per output row/column (shared/stinkytofu/harness/compare.md flow), then use GPU runs only to confirm.
- GPU work only via polymorphic-tensile/orchestration/gpu-lock.sh, in short resumable batches; run
  bench/gfx1201/gpu_busy_check.sh first. WSL has no clock pinning: measure the noise floor before claiming deltas.
- Reuse the baseline build ~/pt-build/gfx1201/release read-only; own build dir ~/pt-build/uso if a rebuild is needed.
- Raw data to ~/pt-data/uso/; commit compact summaries only.

## Deliverables
- polymorphic-tensile/notes/uniform-summation-order.md: answers to questions 1-5, verified vs measured vs hypothesis
  marked, file:line citations, tables of per-parameter row/column equivalence results, perf cost, proposed policy.
- Reusable scripts/harnesses under bench/gfx1201/ (row/column equivalence sweep, USO A/B), compact result CSVs.

## Done criteria
All five questions answered or explicitly blocked with reasons; everything committed and pushed to
pt/uniform-summation-order; STATUS.md contains the canonical line "Phase: DONE".

## Graph-edit framing (standing directive, 2026-12-15 18:11 PST)
Frame USO-mandatory / StaggerU-off as a GRAPH EDIT (remove/clamp the StaggerU node and rewire the selection edges that
depended on it), with PREDICTED performance deltas derived from the graph structure rather than brute-force search.
NO RETUNING; GPU measurements only validate predictions. Coordination: you own USO row/column-equivalence correctness
and the perf cost of USO itself. The compensation and the reusable graph-edit procedure are owned by pt-staggeru
(specs/graph-edit-procedure.md, notes/graph-edit-procedure.md); read its branch read-only if useful
(git fetch origin pt/staggeru) and do not duplicate that work.
