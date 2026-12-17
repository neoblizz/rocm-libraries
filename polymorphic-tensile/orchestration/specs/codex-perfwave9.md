# Spec: @NAME@ (Codex, max) - phase 9 (a): library-scale held-out PERFORMANCE prediction of graph edits on MI300X

Read specs/phase8-mi300x-pool.md, specs/practices.md, notes/claude-steer-8.md (verdict), notes/codex-split8.md (43/43 GSU sign,
Spearman .962, every magnitude too optimistic by >1 noise floor), notes/codex-review-9.md (limits), orchestration/libsample/.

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

This is job one at library scale. Determinism edges now cover ~3.5k incumbents; performance-delta prediction covers only ~43.
Tasks:
1. Draw a fresh stratified, kernel-disjoint panel of >=400 gfx942 incumbent kernels from the tuned library (dtype, layout, macro
   tile, size class; include bf16 TN and f32). Reuse libsample tools; fix the review-9 finding that libsample_worker2 predict ignores
   GSU and accepts missing tokens in your copy if graphfix9 has not landed it yet (coordinate via ORCHESTRATOR.md).
2. Graph edits per kernel, applied to the SAME incumbent: StaggerU removal (SU->0), USO row and column modes, GSU change where
   legal, and work-stealing/Stream-K enable on the incumbent where the codegen supports it. For each: freeze graph+stock-Origami
   predicted delta, the zero predictor, and the graph's proposed compensating parameter change (recovery pattern) with its delta.
3. Time on all 8 pool GPUs (keep them busy; batched worker for throughput), ABBA repeats, per-case noise floor; bitwise-gate every
   launch.
4. Score per edit type and stratum: sign accuracy, Spearman, median |log| error vs zero predictor, fraction resolved beyond noise,
   and recovery-pattern hit rate (does the proposed compensation recover to within noise). Report GPU idle % and suite time.
Deliver notes/@NAME@.md and a ledger kind perfwave9_mi300x.
