# Spec: graph-delta (round 2, revised 2026-12-15 22:16) - recover StaggerU's performance WITHIN THE SAME kernel, from graph structure

## Decisions in force
- origami is a REFERENCE ONLY, not in the active path (notes/decisions.md, 22:10). Pure graph-math derivation is the priority.
- Kernel substitution is REJECTED (notes/decisions.md, 22:16): "StaggerU off is slower, so pick a different kernel" is not an
  acceptable answer, and even a ~6% loss is unacceptable. Goal: for the SAME kernel/solution, with StaggerU off
  (USO-mandatory), the graph points to which of THAT kernel's own parameters to change to recover performance, with a
  predicted delta from structure. Target: parity with StaggerU-on within measurement noise.
- Standing directive: every optimization is a graph edit (remove/add node, rewire edges) with a predicted delta from
  structure; NO RETUNING / brute-force search; GPU only validates predictions. Batch-size invariance is out of scope.

## Read first
Repo AGENTS.md/CLAUDE.md files and polymorphic-tensile/notes/*, especially notes/decisions.md, notes/graph-edit-procedure.md
(+ tools/graph_edit.py), notes/uniform-summation-order.md, notes/staggeru.md (sections 1, 5: stagger semantics and the
channel-camping mechanism), notes/su0-retune.md, notes/param-graph.md, graph/param-graph.json.

## Starting point
- Phase 3 (notes/graph-edit-procedure.md) stratified gfx1201 reliably but predicted magnitudes weakly; its compensation
  chose DIFFERENT solutions (diversified shortlist + guard: +5.35% vs shipped on the worst small-batch set). That is the
  substitution baseline only, not the deliverable.
- 13,406 gfx1201 entries previously treated as safe are low-occupancy/transition and the riskiest; occupancy, not
  numMT_K, governs the stagger's value.
- notes/uniform-summation-order.md: USO-mandatory == StaggerU clamped to 0 at launch; cost peaks in the 128-512 token band
  (+24.1% geomean at 128, +4.1% at 512).

## Tasks
1. MECHANISM NODE. Add an explicit mechanism node for the physical effect StaggerU provides: memory-channel/bank spread of
   workgroup K-loop start addresses on RDNA GDDR (no hardware channel hashing). Document the mechanism from source
   (stagger offset/stride/mapping computation, file:line) and public hardware facts (GDDR channel count, burst/interleave
   granularity, L2). Derive analytically how the spread depends on StaggerU, StaggerUStride, StaggerUMapping, DepthU, tile
   geometry, workgroup ordering and problem regime.
2. PERFORMANCE EDGES. Add performance edges, with SIGN and MAGNITUDE derived analytically, from every parameter of the same
   kernel that also affects memory access timing or placement. Candidates: WorkGroupMapping / WGM order, tile-to-workgroup
   assignment and swizzle, DepthU, PrefetchGlobalRead depth, GlobalReadVectorWidth, LDS / occupancy-related parameters,
   GSU, StaggerUStride/Mapping variants, and any address-remap knob. Distinguish runtime-arg parameters (changeable without
   new code objects, e.g. internal args) from codegen parameters (change the kernel but keep the same solution identity /
   algorithm); state which is which, citing Naming.py. Extend graph/param-graph.json or add graph/graph-delta.json, with
   tools/graph_delta.py.
3. THE EDIT. Define "remove StaggerU" as: cut the StaggerU -> spread edge and re-route the spread duty to the kernel's own
   parameters. For each option (a same-kernel parameter change, possibly combined), predict the delta relative to the
   StaggerU-on baseline per regime (occupancy, K depth, tiles/CU), with provenance for every constant. Rank options by
   predicted recovery. Keep an incumbent guard: do not apply an option predicted to hurt.
4. OFFLINE VALIDATION where recorded data exists (committed CSVs, ~/pt-data/*), e.g. stagger stride/mapping sweeps from
   su0-retune E3b, to check the analytic predictions without new sweeps.
5. MINIMAL GPU A/B under polymorphic-tensile/orchestration/gpu-lock.sh only to test stated predictions: same solution
   pinned, StaggerU on vs off vs off + the predicted same-kernel parameter change(s). Short resumable batches,
   bench/gfx1201/gpu_busy_check.sh first, ABBA, >= 4 repeats, measured noise floor. Focus on the 128-512 token band and the
   13,406 risky entries. Where a parameter is a runtime arg, use env levers; where it is codegen, build only the few
   predicted variants in your own build dir ~/pt-build/graph-delta.
6. IF NO EXISTING PARAMETER CAN SUPPLY THE SPREAD, say so explicitly with evidence. Then propose and prototype the minimal
   in-kernel codegen change (for example a deterministic tile/workgroup remap that is USO-safe, i.e. does not change
   per-row/column summation order) as a graph "add node" edit, and predict and validate its delta the same way.
7. Produce data/graph_delta_samekernel_gfx1201.csv: per entry/regime, chosen same-kernel parameter change(s), predicted
   delta, measured delta where validated, and guard decision.
8. Write notes/graph-delta.md: mechanism model, edges, edit definition, predictions, validation, results vs the parity
   target, the substitution baseline for comparison only, and what remains open. Report honestly if parity is not reached.

## Coordination
pt-uso-fp8 owns USO correctness gaps (mixed fp8/bf8) and end-to-end per-GEMM policy validation. Share findings via notes
(read branch pt/uso-fp8 read-only with git fetch). The GPU is shared; keep lock holds short.

## Done criteria
Tasks complete or explicitly blocked; committed and pushed to pt/graph-delta; STATUS.md canonical line "Phase: DONE".
