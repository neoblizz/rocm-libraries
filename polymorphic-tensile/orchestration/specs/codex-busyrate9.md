# Spec: @NAME@ (Codex, max) - phase 9 (b): minimal Origami extension for the magnitude optimism

Read notes/codex-split8.md (all 43 GSU magnitudes too optimistic; next mechanism: busy-rate edge needing an independent per-dispatch
clock and duty measurement), notes/claude-steer-7.md busy-rate notes, handoff/origami-mechanisms.md, specs/practices.md.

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

Tasks:
1. Measure the mechanism directly on the MI300X pool: per-dispatch effective clock and CU duty/busy (rocprof counters, allowed MI300X
   machines only) for split/GSU and stagger cases on a CALIBRATION panel (split8 panel may be used for calibration only).
2. Add ONE minimal clean Origami term (constants from specs or microbenchmarks, never fitted to evaluation sets); unit tests; a CPU
   replay showing stock vs extended on calibration.
3. Freeze extended-Origami predictions on a kernel-disjoint held-out panel (coordinate with perfwave9 so you can share its panel's
   timings only if your freeze predates them; otherwise draw your own), then time and score vs stock Origami and zero predictor
   (sign, Spearman, median |log|, fraction resolved).
4. Update pt/handoff-origami-mechanisms (branch + handoff/origami-mechanisms.md) with the term, evidence, costs and limits.
Deliver notes/@NAME@.md.
