# Notes

Research notes, parameter surveys, and experiment logs for polymorphic-tensile.

| Note | What it covers |
|---|---|
| [existing-agentic-flows.md](existing-agentic-flows.md) | Inventory of the repo's agent docs, skills, harnesses and tuning tooling. Read first. |
| [staggeru.md](staggeru.md) | StaggerU / StaggerUStride / StaggerUMapping deep dive: semantics, numerics, how to disable, corpus statistics for every shipped arch, performance theory, and an analytical re-tuning plan for removing it from the RDNA libraries (case study 1). |
| [uniform-summation-order.md](uniform-summation-order.md) | USO (`HIPBLASLT_MATMUL_DESC_UNIFORM_SUMMATION_ORDER_EXT`): what the mode is and how it is enforced, whether it delivers row *and* column equivalence on gfx1201 (it does, and without it every solution breaks one axis), which parameters break which axis and why, what the mode costs, and a proposed per-GEMM policy. Phase 3 of case study 1. |
| [decisions.md](decisions.md) | Scope and direction decisions, dated. |
| [streamk-graph-edit.md](streamk-graph-edit.md) | Case study 2 as a graph edit: Stream-K / `WorkQueueStealing` semantics with file:line, the dispatch-layer nodes the parameter graph misses, gfx942-vs-gfx950 corpus comparison by shape regime, a CPU assembly A/B of the policy edit, predicted deltas and the minimal MI300X validation plan. |
| [compute.md](compute.md) | Compute inventory (host-agnostic part). |
| [graph-edit-procedure.md](graph-edit-procedure.md) | Formal graph-edit procedure, LOSO back-test, uso:mandatory application on gfx1201. |
| [graph-delta.md](graph-delta.md) | Recovering StaggerU's performance inside the SAME kernel. The mechanism node `K_START_SPREAD`, the complete set of per-workgroup K-start offset sources, and the axis theorem (a free-index offset driver breaks that output axis; a summation-index driver breaks neither). Concludes that `StaggerUMapping` — a runtime internal arg — delivers one-axis determinism at parity, and that GSU with `GlobalSplitUCoalesced=0` is the only two-sided-safe spread source. |
| [su0-retune.md](su0-retune.md) | Measured StaggerU=0 retune study on gfx1201. |
| [baseline-gfx1201.md](baseline-gfx1201.md) | gfx1201 build recipe, baseline bench, determinism checks. |
| [param-graph.md](param-graph.md) | Tuning-parameter graph v1. |
| [batch-invariance.md](batch-invariance.md) | Reference only: across-M invariance study (out of scope). |

Committed data artifacts live in [../data/](../data/) — currently the generated gfx1201 StaggerU
benchmark set.

Still to write: `tuning-parameters.md` (catalog of TensileLite tuning parameters and where they are
defined), `streamk-workstealing.md` (case study 2).
