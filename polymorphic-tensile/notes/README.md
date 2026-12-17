# Notes

Research notes, parameter surveys, and experiment logs for polymorphic-tensile.

| Note | What it covers |
|---|---|
| [handoff-index.md](handoff-index.md) | Product review entry point: clean branch ranges, dependencies, recovery patterns, evidence limits and runnable checks. |
| [existing-agentic-flows.md](existing-agentic-flows.md) | Inventory of the repo's agent docs, skills, harnesses and tuning tooling. Read first. |
| [staggeru.md](staggeru.md) | StaggerU / StaggerUStride / StaggerUMapping deep dive: semantics, numerics, how to disable, corpus statistics for every shipped arch, performance theory, and an analytical re-tuning plan for removing it from the RDNA libraries (case study 1). |
| [uniform-summation-order.md](uniform-summation-order.md) | USO (`HIPBLASLT_MATMUL_DESC_UNIFORM_SUMMATION_ORDER_EXT`): what the mode is and how it is enforced, whether it delivers row *and* column equivalence on gfx1201 (it does, and without it every solution breaks one axis), which parameters break which axis and why, what the mode costs, and a proposed per-GEMM policy. Phase 3 of case study 1. |
| [uso-fp8.md](uso-fp8.md) | Round 2 of USO. Closes the fp8/bf8 gap (all 550 benchset rows now decode; mixed fp8/bf8 needs only `--a_type`/`--b_type`), shows that measured fp8 uniformity is **fill-dependent**, and corrects two round-1 conclusions: the broken axis is not predictable from the layout, and the proposed `tokens >= 128` policy threshold is **unsafe** (127/782 f16 solutions break at 32 tokens). Validated replacement: `tokens > MT_N_min`. |
| [uso-fp8-r2.md](uso-fp8-r2.md) | USO round 3 (session uso-fp8-r2). Descriptor-level, solution-pinned, in-process ABBA timing (null median 0.10%). USO costs +6.5/+5.1/+6.6% on f8/f8, bf8/bf8, f8/bf8 vs +17.5% f16 (168 cells, free from 2048 tokens on fp8); round 1 understated 16-token cost. Column policy saves +2.24 pt [1.21, 3.72] (resolved, predicted +2.44). Rule `extent > MT_min` sound on both axes for all fp8 pairs (0/1280 misses, tight at 17). Column-only mode (uso=2) measured: −1.5% vs shipped (inert-stagger cells gain up to 45%). |
| [decisions.md](decisions.md) | Scope and direction decisions, dated. |
| [streamk-graph-edit.md](streamk-graph-edit.md) | Case study 2 as a graph edit: Stream-K / `WorkQueueStealing` semantics with file:line, the dispatch-layer nodes the parameter graph misses, gfx942-vs-gfx950 corpus comparison by shape regime, a CPU assembly A/B of the policy edit, predicted deltas and the minimal MI300X validation plan. |
| [compute.md](compute.md) | Compute inventory (host-agnostic part). |
| [graph-edit-procedure.md](graph-edit-procedure.md) | Formal graph-edit procedure, LOSO back-test, uso:mandatory application on gfx1201. |
| [graph-delta.md](graph-delta.md) | Recovering StaggerU's performance inside the SAME kernel. The mechanism node `K_START_SPREAD`, the complete set of per-workgroup K-start offset sources, and the axis theorem (a free-index offset driver breaks that output axis; a summation-index driver breaks neither). Concludes that `StaggerUMapping` — a runtime internal arg — delivers one-axis determinism at parity, and that GSU with `GlobalSplitUCoalesced=0` is the only two-sided-safe spread source. |
| [codex-remap.md](codex-remap.md) | Fixed K order with physically skewed weight panels on gfx1201. Both axes pass on four problems; lower latency than dense USO, but a residual gate128 loss versus stagger-on. Requires prepacked weights. |
| [codex-remap-r2.md](codex-remap-r2.md) | Same three gfx1201 kernels, both axes and dense USO bytes verified. B padding hurts. K-step strips in prepacked A give +0.30% gate128 vs stagger-on (inside ±1%, still measurable) and −10.67% down128. Includes packing costs, matched controls and q128 noise. |
| [su0-retune.md](su0-retune.md) | Measured StaggerU=0 retune study on gfx1201. |
| [baseline-gfx1201.md](baseline-gfx1201.md) | gfx1201 build recipe, baseline bench, determinism checks. |
| [param-graph.md](param-graph.md) | Tuning-parameter graph v1. |
| [batch-invariance.md](batch-invariance.md) | Reference only: across-M invariance study (out of scope). |
| [feature-enable.md](feature-enable.md) | A reusable procedure for enabling a new feature across a mature shipped library *on its incumbent tuned kernels*, with Stream-K on gfx942/gfx950 as the worked case: forced closure derived by diffing, CPU codegen validity over 34 incumbents, whole-library stratification of 38.5 M size entries into inert and candidate classes, two-ended delta bounds, and a 45-cell guarded-check set. Phase 1 (CPU only). |
| [graph-core.md](graph-core.md) | The graph of optimizations (graph-v2): schema, edit algebra (forced closure, duty-filtered compensation, pattern lookup), 1026 ingested measured edits, few-constant calibration with identification, LOCO/LOSO held-out results, success menus and held-out proposals, the P3 transfer, model limits (cap path, structural zeros), recovery patterns with the handoff inventory, and the path to gfx1260. |

Committed data artifacts live in [../data/](../data/) — currently the generated gfx1201 StaggerU
benchmark set.

Still to write: `tuning-parameters.md` (catalog of TensileLite tuning parameters and where they are
defined).
