# Spec: @NAME@ (Codex, max) - phase 8 (c): gfx1201 replication of the determinism-axis check on the local GPU

Read specs/phase8-mi300x-pool.md and the wave-1 ledger orchestration/ledger/libsample_mi300x_wave1.jsonl with
orchestration/libsample/ (sample_logic.py, libsample_worker2.py, freeze.json).

Standing rules apply (_common.md NORTH STAR, practices.md): incumbent kernels only, no retuning, no substitution, Origami never
for selection; retired cluster banned; no host names in tracked files (hosts only via untracked ~/pt-local/compute.md);
never print secrets; never develop/upstream; push only pt/@NAME@. MI300X work uses the primary 8x MI300X pool through
orchestration/ptpool.sh (per-GPU lock, 750 W cap, record power cap/clocks/SKU in metadata, compare timings only within that
machine). Untimed checks need no steering approval; no round ends just to wait on steering. Every brief has a wall-clock
deadline: first results by 2026-12-17 11:30 PST. Ledger results as they arrive with orchestration/bin/ptq ledger-add.
Read sessions/@NAME@/ORCHESTRATOR.md each round. Done: canonical "Phase: DONE" with an honest verdict.

Tasks:
1. Build a stratified sample of incumbent kernels from the gfx1201 Logic (162 files, ~14k SolutionIndex entries), stratified
   by dtype, layout, macro tile and size class, all four layouts and both f16/bf16 where present.
2. Adapt the axis rule to gfx1201 if needed, state it, and freeze predictions (determinism axis with StaggerU on, USO1 row/column)
   before running.
3. Run untimed bitwise gates on the local GPU under orchestration/gpu-lock.sh, in parallel with MI300X work. Note rocprof
   counters are unavailable under WSL; counters, if needed, go to remote machines.
4. Report per-stratum pass rates for predicted preserved axes, exact-set agreement, USO1, failures, and kernels/hour.
Deliver notes/@NAME@.md.
