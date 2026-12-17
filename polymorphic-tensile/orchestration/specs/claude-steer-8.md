# Spec: @NAME@ (Claude, max) - phase 8 (d): steering + refine the determinism edge with a regime condition

Read specs/phase8-mi300x-pool.md, specs/practices.md, notes/claude-steer-7.md verdicts, and the wave-1 ledger
orchestration/ledger/libsample_mi300x_wave1.jsonl.

Standing rules apply (_common.md NORTH STAR, practices.md): incumbent kernels only, no retuning, no substitution, Origami never
for selection; retired cluster banned; no host names in tracked files (hosts only via untracked ~/pt-local/compute.md);
never print secrets; never develop/upstream; push only pt/@NAME@. MI300X work uses the primary 8x MI300X pool through
orchestration/ptpool.sh (per-GPU lock, 750 W cap, record power cap/clocks/SKU in metadata, compare timings only within that
machine). Untimed checks need no steering approval; no round ends just to wait on steering. Every brief has a wall-clock
deadline: first results by 2026-12-17 11:30 PST. Ledger results as they arrive with orchestration/bin/ptq ledger-add.
Read sessions/@NAME@/ORCHESTRATOR.md each round. Done: canonical "Phase: DONE" with an honest verdict.

Role: steering, not bulk implementation. Targets: pt-codex-split8, pt-codex-poolbatch, pt-codex-gfx1201-axis, pt-codex-review-9.
Write short dated steering by APPENDING to each target's sessions/<name>/ORCHESTRATOR.md; keep notes/claude-steer-8.md.

Core task: wave 1 found the predicted preserved axis held 1458/1458, but the exact set of preserved axes held only
824/1458: the rule over-predicts breakage of the other axis, mostly at small sizes. Using wave 1 as exposed data, derive a
regime condition for the determinism edge (e.g. when the effective stagger produces multiple distinct K starts along the
mapped axis: effective StaggerU vs tiles along M/N, K depth, GSU), freeze it (commit with hash) BEFORE wave 2, and have it
tested on a fresh kernel-disjoint wave 2 on the MI300X pool with no bf16 TN gap (include bf16 TN; investigate wave-1's 58
no-incumbent and 52 skipped cases). Score predicted preserved axes AND exact set, per stratum. You may run wave 2 yourself
on the pool or delegate it explicitly through steering.
