# Spec: @NAME@ (Codex, max) - phase 10 (c): gfx1201 composition graph edit (workstation GPU) + gfx1260 CPU structural closure

Read notes/claude-steer-9.md (S9.5, S9.6, S9.7), notes/codex-gfx1201-9.md (max(L2, lower) hiding lower-level traffic on 113/206), handoff/col-band-cap.md, handoff/column-mode.md.

Standing rules apply (_common.md NORTH STAR, practices.md): incumbent kernels only, no retuning, no substitution, Origami never for selection (only as the backend for graph edge-weight deltas: delta = Origami(after edit) - Origami(before edit) on the same incumbent kernel); structural edges fixed; retired cluster banned; no host names in tracked files (hosts only via untracked ~/pt-local/compute.md); never print secrets; never develop/upstream; push only pt/@NAME@. MI300X work uses the primary 8x MI300X pool through orchestration/ptpool.sh (per-GPU lock, 750 W cap, record power cap/clocks/SKU in metadata, compare timings only within that machine); the workstation GPU only under gpu-lock.sh. Freeze predictions (commit with hash) BEFORE timing; held-out sets kernel-disjoint from every calibration/exposed panel (phases 5-9, waves 1-3, split8, A/B/C/D, P20); launch identity from the serialized launch, never kernel names. Follow S9.3/S9.4 (between-run floor from replicated hash subset, <3% resolved only across two runs, report predicted-gain precision and S9.4 enablement gate). Untimed bitwise checks need no approval; no round ends just to wait on steering. Wall-clock deadline: first results by 2026-12-17 18:30 PST, Phase DONE by 2026-12-17 22:00 PST. Ledger results as they arrive with orchestration/bin/ptq ledger-add; keep ptgate smoke green on your branch. Read sessions/@NAME@/ORCHESTRATOR.md each round. Done: canonical "Phase: DONE" with an honest verdict, finalize-history.sh clean.

Tasks (two parallel tracks, keeping the workstation GPU busy under gpu-lock.sh):
1. Track 1 — gfx1201 composition graph edit (S9.5):
   - Implement ONE clean minimal edit to the Origami gfx1201 analytical composition so lower-level service is not hidden by max(L2, lower); keep constants unchanged (no fitting to eval data); add unit tests.
   - Draw a fresh stratified gfx1201 incumbent panel disjoint from the 1,300 axis and 264 gfx1201-9 registrations (the 96,096-entry library leaves plenty).
   - Freeze stock vs composition-fixed Origami predictions + zero predictor BEFORE timing (commit + push hash).
   - Time on the workstation GPU under gpu-lock.sh (ABBA repeats, replicated hash subset for between-run floor, bitwise gate every launch) for SU-off, USO column/row mode, and recovery patterns.
   - Score sign, Spearman, median |log| vs zero, predicted-gain precision, S9.4 enablement gate, and recovery parity; publish graph edit records.
2. Track 2 — gfx1260 CPU structural closure (S9.6 step 1):
   - Run the graph feature-enable structural checks against TensileLite codegen for ISA (12,6,0) with gfx1250 capabilities (see existing TDM unit tests).
   - Fail closed where stagger clamps, split strides, WGM order, USO obstacles, or GSU accumulation paths (GA2 helper, GA3 synchronizer) differ.
   - Document verified structural edges, fail-closed gaps, and public-constant hardware row readiness in notes/@NAME@.md (no fabricated constants, no hardware claims).
Deliver notes/@NAME@.md and ledger entries.
