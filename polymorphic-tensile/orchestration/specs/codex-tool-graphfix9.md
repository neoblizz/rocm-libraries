# Spec: @NAME@ (Codex, high) - phase 9 (c): tooling fixes, smoke green

Read notes/codex-review-9.md (guard and gate findings), notes/claude-steer-8.md S4 leads, specs/practices.md.

Standing rules apply (_common.md NORTH STAR, practices.md): incumbent kernels only, no retuning, no substitution, Origami never
for selection (only as the backend for graph edge-weight deltas: delta = Origami(after edit) - Origami(before edit) on the same
incumbent kernel); structural edges fixed; retired cluster banned; no host names in tracked files (hosts only via untracked
~/pt-local/compute.md); never print secrets; never develop/upstream; push only pt/@NAME@. MI300X work uses the primary 8x MI300X
pool through orchestration/ptpool.sh (per-GPU lock, 750 W cap, record power cap/clocks/SKU in metadata, compare timings only
within that machine); the workstation GPU only under gpu-lock.sh. Freeze predictions (commit with hash) BEFORE timing; held-out sets
kernel-disjoint from every calibration/exposed panel (phases 5-8, waves 1-3, split8); launch identity from the serialized launch,
never kernel names. Untimed bitwise checks need no approval; no round ends just to wait on steering. Wall-clock deadline: first
results by 2026-12-17 14:30 PST, Phase DONE by 2026-12-17 19:00 PST. Ledger results as they arrive with orchestration/bin/ptq
ledger-add; keep ptgate smoke green on your branch. Read sessions/@NAME@/ORCHESTRATOR.md each round. Done: canonical
"Phase: DONE" with an honest verdict, finalize-history.sh clean.

Tasks (small commits, tests first, keep the graph JSON schema stable for the viewer):
1. tools/graph_core.py effective_su/regime treat GSU -1 (auto) as 1: resolve auto GSU the way the serialized launch does; add tests.
2. libsample_worker2.py predict ignores GSU and accepts missing tokens; discovery ignores return codes; gate regex can accept a verdict
   despite nonzero return. Fix with tests.
3. Make ptgate smoke green: resolve the catalog/publication drift (graph/patterns/graph-core-uso1-split.json vs
   tools/test_codex_graph2.py::test_catalog_recovery) by regenerating the publication through the sanctioned tool, not by weakening
   the test. Keep smoke under ~4 min and ~15 lines.
4. Add GPU-idle % and suite-time readouts to ptpool/ptq scoreboard if missing.
Merge-ready early: post your branch tip in STATUS.md as soon as 1-3 pass so other sessions can rebase. Deliver notes/@NAME@.md.
