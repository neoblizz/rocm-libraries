# Spec: @NAME@ (Codex, high - tooling) - phase 8 (b): raise pool utilization by batching kernels per process

Read specs/practices.md and specs/phase8-mi300x-pool.md. Wave 1 ran one hipblaslt-bench process per launch and reached
~4,956 kernels/hour on 8 GPUs with mean GPU use ~3.8% (GPUs showed >0% use in 94.6% of samples): startup dominates.

Standing rules apply (_common.md NORTH STAR, practices.md): incumbent kernels only, no retuning, no substitution, Origami never
for selection; retired cluster banned; no host names in tracked files (hosts only via untracked ~/pt-local/compute.md);
never print secrets; never develop/upstream; push only pt/@NAME@. MI300X work uses the primary 8x MI300X pool through
orchestration/ptpool.sh (per-GPU lock, 750 W cap, record power cap/clocks/SKU in metadata, compare timings only within that
machine). Untimed checks need no steering approval; no round ends just to wait on steering. Every brief has a wall-clock
deadline: first results by 2026-12-17 11:30 PST. Ledger results as they arrive with orchestration/bin/ptq ledger-add.
Read sessions/@NAME@/ORCHESTRATOR.md each round. Done: canonical "Phase: DONE" with an honest verdict.

Tasks:
1. Reproduce the baseline throughput and mean GPU use on the pool with the wave-1 worker (orchestration/libsample/libsample_worker2.py).
2. Batch many kernels/checks per process: hipblaslt-bench YAML/batch input (multiple problems per invocation), or a small
   in-process driver that loads the library once and runs many (problem, solution index, USO, uniform_check) cases.
   Keep results identical to wave 1 on a replay subset (same pass/FAIL per check).
3. Keep per-GPU locks, pinning, metadata and ledger. Integrate into orchestration/bin/ptpool or libsample as one tool.
4. Report kernels/hour and mean GPU use before and after, and the replay agreement.
Deliver notes/@NAME@.md.
