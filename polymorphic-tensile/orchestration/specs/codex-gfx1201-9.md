# Spec: @NAME@ (Codex, max) - phase 9 (d): gfx1201 performance-delta prediction on the workstation

Read notes/codex-gfx1201-axis.md (determinism protected-set held; no counters or kernel timings in WSL), notes/claude-steer-8.md,
handoff/col-band-cap.md, handoff/column-mode.md.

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
1. Panel: kernel-disjoint gfx1201 incumbents from the tuned RDNA library (stratified), disjoint from the axis panel.
2. Edits on the SAME incumbent: StaggerU removal, USO column/row mode, the PanelPitchA/strip remap and col-band-cap recoveries.
   Freeze graph + Origami gfx1201 analytical-path deltas and the zero predictor BEFORE timing.
3. Time on the workstation's GPU under gpu-lock (wall-clock event timing in the harness; no SMI needed), ABBA repeats, noise floor; bitwise
   gate every launch.
4. Score: sign, Spearman, median |log| vs zero, fraction resolved; recovery-pattern hit rate (does the graph's proposed recovery
   reach SU-on parity within noise). Deliver notes/@NAME@.md.
