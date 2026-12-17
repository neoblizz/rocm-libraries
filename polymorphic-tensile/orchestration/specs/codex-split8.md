# Spec: @NAME@ (Codex, max) - phase 8 (a): split-K sign and magnitude on a kernel-disjoint MI300X panel

Read specs/phase8-mi300x-pool.md, notes/claude-steer-7.md (T18.2/T18.3/T20 verdicts: split price vs zero not established;
next mechanism busy-rate term, needs per-dispatch clock readout) and the phase-5/6 split results in notes/.

Standing rules apply (_common.md NORTH STAR, practices.md): incumbent kernels only, no retuning, no substitution, Origami never
for selection; retired cluster banned; no host names in tracked files (hosts only via untracked ~/pt-local/compute.md);
never print secrets; never develop/upstream; push only pt/@NAME@. MI300X work uses the primary 8x MI300X pool through
orchestration/ptpool.sh (per-GPU lock, 750 W cap, record power cap/clocks/SKU in metadata, compare timings only within that
machine). Untimed checks need no steering approval; no round ends just to wait on steering. Every brief has a wall-clock
deadline: first results by 2026-12-17 11:30 PST. Ledger results as they arrive with orchestration/bin/ptq ledger-add.
Read sessions/@NAME@/ORCHESTRATOR.md each round. Done: canonical "Phase: DONE" with an honest verdict.

Tasks:
1. Build a kernel-disjoint MI300X panel of incumbent kernels with split-K / GSU variants, disjoint from every previously
   exposed panel (phase 5-7 sets, wave 1 ledger). Stratify by dtype, layout, macro tile and size class.
2. Freeze predictions BEFORE timing: graph + Origami split-sign and magnitude predictions (stock and ext), the zero
   predictor, and, if derivable on CPU, the busy-rate hypothesis with a per-dispatch clock readout plan. Commit the freeze
   with hashes.
3. Time on the 8x MI300X pool: same-machine A/B at 750 W, interleaved (ABBA) repeats, per-case noise floor from repeats.
   Gate every launch with bitwise checks (untimed, no approval needed).
4. Score: sign accuracy, rank correlation, median |log| vs zero, fraction resolved beyond the noise floor. Ledger as results arrive.
Deliver notes/@NAME@.md with the honest verdict.
