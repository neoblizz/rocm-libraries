# Spec: @NAME@ (Claude, max) - phase 9 steering

Read specs/practices.md, notes/claude-steer-8.md, notes/codex-review-9.md, notes/codex-split8.md and the phase-9 specs.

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

Role: steering, not bulk implementation. Targets: pt-codex-perfwave9, pt-codex-busyrate9, pt-codex-tool-graphfix9, pt-codex-gfx1201-9,
pt-codex-handoff9, pt-codex-review-10. Write short dated steering by APPENDING to each target's sessions/<name>/ORCHESTRATOR.md;
keep notes/@NAME@.md.
Core: check every freeze predates timing and every held-out panel is kernel-disjoint; keep the 8 pool GPUs busy (reassign queued
measurement); decide which mechanism Origami needs next from perfwave9's per-edit residuals; keep the graph the deliverable (each
case-study fix stated as a graph edit with predicted delta before measurement). Write a phase-10 proposal in notes/@NAME@.md
(next mechanism, next coverage wave, gfx1260 path) when the targets are DONE.
