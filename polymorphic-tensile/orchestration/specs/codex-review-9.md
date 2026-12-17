# Spec: @NAME@ (Codex, high - tooling reviewer) - phase 8 (e): independent check of pool tooling and wave-1 ledger

Read specs/practices.md, specs/phase8-mi300x-pool.md.

Standing rules apply (_common.md NORTH STAR, practices.md): incumbent kernels only, no retuning, no substitution, Origami never
for selection; retired cluster banned; no host names in tracked files (hosts only via untracked ~/pt-local/compute.md);
never print secrets; never develop/upstream; push only pt/@NAME@. MI300X work uses the primary 8x MI300X pool through
orchestration/ptpool.sh (per-GPU lock, 750 W cap, record power cap/clocks/SKU in metadata, compare timings only within that
machine). Untimed checks need no steering approval; no round ends just to wait on steering. Every brief has a wall-clock
deadline: first results by 2026-12-17 11:30 PST. Ledger results as they arrive with orchestration/bin/ptq ledger-add.
Read sessions/@NAME@/ORCHESTRATOR.md each round. Done: canonical "Phase: DONE" with an honest verdict.

Tasks:
1. Independently check orchestration/ptpool.sh, bin/ptpool, bin/ptq, bin/ptgate and orchestration/libsample/*: correctness,
   lock exclusivity per GPU, pinning, detached runs, metadata, host names.
2. Independently replay the wave-1 ledger orchestration/ledger/libsample_mi300x_wave1.jsonl: counts, per-stratum pass rates,
   the 1458/1458 and 824/1458 figures, freeze record hashes, and the prediction rule as applied.
3. Make ptq enforce freeze-before-timing (refuse timed runs unless predictions are frozen and unchanged) and the per-GPU
   lock / local gpu-lock. Time ptgate smoke and report it; keep smoke under 4 minutes and output <= ~15 lines.
4. Review phase-8 branches read-only as they progress; append findings to their ORCHESTRATOR.md.
Deliver notes/@NAME@.md.
