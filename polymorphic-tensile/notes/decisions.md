# Decisions log

## 2026-12-15 18:05 PST: batch-size (across-M) invariance is out of scope
Per the user: batch-size invariance, i.e. bitwise equality of a row's output when the same row is computed as part of
GEMMs with different M (batch / token count), is EXPLICITLY OUT OF SCOPE for this project.

The determinism target for the RL "zero logP difference" goal is row-wise or column-wise equivalence via USO (uniform
summation order) in the hipBLASLt / TensileLite kernels: identical rows or columns of op(A)/op(B) must give bitwise
identical output rows/columns.

The pt-batch-invariance session was stopped. Its branch pt/batch-invariance is kept for reference (it finished its own
plan and was pushed before the stop); its notes are in notes/batch-invariance.md (summation-order signatures, USO mode
behaviour, harnesses in bench/gfx1201/). Findings there that bear on row/column equivalence and USO may be reused; the
across-M invariance question itself should not be pursued further.

## Standing directive (2026-12-15 18:11 PST, user)
Frame every optimization as a GRAPH EDIT: remove a node, add a node, or rewire edges of the tuning-parameter graph, with a
PREDICTED performance delta derived from the graph structure, not from brute-force search. NO RETUNING: do not sweep or
brute-force the tuning space; GPU measurements are used only to validate specific predictions. Keep all sessions in their
tmux sessions and worktrees.
