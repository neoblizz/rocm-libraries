# Notes

Research notes, parameter surveys, and experiment logs for polymorphic-tensile.

| Note | What it covers |
|---|---|
| [existing-agentic-flows.md](existing-agentic-flows.md) | Inventory of the repo's agent docs, skills, harnesses and tuning tooling. Read first. |
| [staggeru.md](staggeru.md) | StaggerU / StaggerUStride / StaggerUMapping deep dive: semantics, numerics, how to disable, corpus statistics for every shipped arch, performance theory, and an analytical re-tuning plan for removing it from the RDNA libraries (case study 1). |
| [uniform-summation-order.md](uniform-summation-order.md) | USO (`HIPBLASLT_MATMUL_DESC_UNIFORM_SUMMATION_ORDER_EXT`): what the mode is and how it is enforced, whether it delivers row *and* column equivalence on gfx1201 (it does, and without it every solution breaks one axis), which parameters break which axis and why, what the mode costs, and a proposed per-GEMM policy. Phase 3 of case study 1. |
| [decisions.md](decisions.md) | Scope and direction decisions, dated. |
| [compute.md](compute.md) | Compute inventory (host-agnostic part). |

Committed data artifacts live in [../data/](../data/) — currently the generated gfx1201 StaggerU
benchmark set.

Still to write: `tuning-parameters.md` (catalog of TensileLite tuning parameters and where they are
defined), `streamk-workstealing.md` (case study 2).
