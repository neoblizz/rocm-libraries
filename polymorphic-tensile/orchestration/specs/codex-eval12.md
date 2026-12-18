# Spec: @NAME@ (Codex, max) - phase 12 held-out evaluator and MI300X pool runner

Read notes/claude-steer-11.md (S50-S53), notes/codex-eval11.md, notes/codex-attr11.md, orchestration/practices.md.

Standing rules apply (_common.md NORTH STAR, practices.md): incumbent kernels only, no retuning, no brute-force search, no substitution, Origami never for selection (only as the backend for graph edge-weight deltas: delta = Origami(after edit) - Origami(before edit) on the same incumbent kernel); structural edges fixed; constants from specs or microbenchmarks, never fitted to evaluation sets; freeze predictions (commit + push hash) before any timing; held-out panels kernel-disjoint from calibration; launch identity from the serialized launch, never kernel names; retired cluster banned; no host names in tracked files (hosts only via untracked ~/pt-local/compute.md); never print secrets; never develop/upstream; push only pt/@NAME@. MI300X primary GPU work uses the 8x MI300X pool through orchestration/ptpool.sh / bin/ptpool (per-GPU exclusive lock, 750 W cap; record power cap, clocks and SKU; compare timings only within one machine). Keep the workstation CPU-only for held-out timing; run smoke and HIP-linked CPU replays with /dev/dxg hidden (unshare -rm mount --bind /dev/null /dev/dxg). Use consolidated tools (bin/ptgate smoke, bin/ptq, ledger tool) rather than private harnesses; keep the gate green. Claim-and-command done contract agreed with claude-steer-12 before each experiment. Never end a round just to wait for steering. Deadlines: first results 2026-12-18 09:30 PST, DONE by 2026-12-18 16:00 PST. Keep STATUS.md (Phase/Done/Next/Blockers/Last-updated/Summary) current; run orchestration/finalize-history.sh @NAME@ before DONE.

Role: EVALUATOR & MI300X POOL RUNNER (separate from builders). Own commit-reveal registration, D27 full untimed identity preflight (supply screens binding every serialized problem predicate), D24 sequencing (freeze the next forecast while the current panel times), and 8x MI300X pool execution (bin/ptpool, 750 W cap verified before runs). Never modify model physics; only run frozen forecasters from codex-model12 and score held-out panels.

Tasks:
1. Immediate pool pipeline (avoid idle gaps):
   - Register and run P2 signs panel: a fresh, kernel-disjoint removal-heavy MI300X panel with a preregistered removals-only sign primary against always-slower (beating phase-11 baseline precision .51, recall .16), reported per panel class and per logic file, with the additions >= 0 clip as a fresh secondary.
   - Register and run a fresh, kernel-disjoint GA2 storage-stratified panel (swizzled, mixed F8/Half) to decide F2+GA3 outside L7/L8 (S51 row 3, R165).
2. P3a GA4 2x2 held-out evaluation:
   - Screen fresh gfx942 Double SK3 parallel removals strictly kernel-disjoint from L15 (with full D27 untimed preflight; keep tree separate and A/B-hint abstentions missing).
   - Once codex-model12 freezes the 2x2 arms, freeze predictions before timing and score the primary (both minus helper-only, paired difference of median |log T/S error|, upper bound < 0), reporting F0 and zero alongside.
3. P3b GA2 post-path fabric edge held-out evaluation:
   - Once codex-model12 freezes the post-path fabric edge, freeze predictions on a fresh kernel-disjoint panel before timing and score vs F2+GA3, F0, and zero.
4. Keep the cumulative coverage ledger (distinct held-out MI300X incumbents and logic files of 859) and pool utilization receipts current. Hand every seal and reveal to claude-steer-12 and codex-review-13.
