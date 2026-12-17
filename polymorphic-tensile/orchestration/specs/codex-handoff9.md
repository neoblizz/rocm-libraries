# Spec: @NAME@ (Codex, max) - phase 9 (e): refresh the product handoff branches

Read handoff/*.md, the pt/handoff-* branches (14-16 h stale), notes/claude-steer-8.md, notes/codex-gfx1201-axis.md,
notes/codex-split8.md.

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
Exception: you may also push the pt/handoff-* branches you refresh.

Tasks:
1. For each pt/handoff-* branch (uso2-start-count, col-transpose, col-band-cap, cell38-dtv-swizzle; origami-mechanisms belongs to
   busyrate9): rebase onto current polymorphic-tensile as a clean, reviewable, upstream-style patch series; build and run its tests;
   re-run its bitwise checks.
2. Update each handoff note with phase-8 evidence (determinism regime condition held on 2,002 kernel-disjoint MI300X incumbents;
   gfx1201 cross-arch 391/391), costs, limitations, tests.
3. Ensure each fix's "remove X => add/modify Y" recovery pattern is ingested in the graph (graph/patterns), schema unchanged.
Deliver notes/@NAME@.md with a table of branch, tip, tests, bitwise status.
