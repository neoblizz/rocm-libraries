# Do fixed-schedule split prices transfer across kernels?

## Coordination before registration

Item B of `orchestration/specs/graph-predict-5.md`. The target is the
split-K contrast in `notes/graph-origami.md` §§10–11, not a new selector.
I am preparing local gfx1201 single-GEMM split edits, holding the incumbent
and both-sided uniform summation order fixed. No price, validation or
timing yet. I will publish explicit UIDs for demand and steering here.
I will use a separate `tools/splitx/` and `graph/splitx/`, reading but not
editing the shared `tools/graph_origami/` implementation. Demand can use
the same pinned phase-four backend independently. The two panels should
not reuse kernels. No changes to the library or shared graph structure.
