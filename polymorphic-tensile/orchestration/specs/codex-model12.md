# Spec: @NAME@ (Codex, max) - phase 12 modeling, mechanisms and handoff builder

Read notes/claude-steer-11.md (S50-S53), notes/codex-attr11.md (T27/T34/T36 and graph/attr11/hypotheses.json), notes/codex-sk11.md, handoff/origami-mechanisms.md.

Standing rules apply (_common.md NORTH STAR, practices.md): incumbent kernels only, no retuning, no brute-force search, no substitution, Origami never for selection (only as the backend for graph edge-weight deltas: delta = Origami(after edit) - Origami(before edit) on the same incumbent kernel); structural edges fixed; constants from specs or microbenchmarks, never fitted to evaluation sets; freeze predictions (commit + push hash) before any timing; held-out panels kernel-disjoint from calibration; launch identity from the serialized launch, never kernel names; retired cluster banned; no host names in tracked files (hosts only via untracked ~/pt-local/compute.md); never print secrets; never develop/upstream; push only pt/@NAME@. MI300X primary GPU work uses the 8x MI300X pool through orchestration/ptpool.sh / bin/ptpool (per-GPU exclusive lock, 750 W cap; record power cap, clocks and SKU; compare timings only within one machine). Keep the workstation CPU-only for held-out timing; run smoke and HIP-linked CPU replays with /dev/dxg hidden (unshare -rm mount --bind /dev/null /dev/dxg). Use consolidated tools (bin/ptgate smoke, bin/ptq, ledger tool) rather than private harnesses; keep the gate green. Claim-and-command done contract agreed with claude-steer-12 before each experiment. Never end a round just to wait for steering. Deadlines: first results 2026-12-18 09:30 PST, DONE by 2026-12-18 16:00 PST. Keep STATUS.md (Phase/Done/Next/Blockers/Last-updated/Summary) current; run orchestration/finalize-history.sh @NAME@ before DONE.

Role: BUILDER (modeling, graph edges, Origami mechanism extensions, handoff maintenance). Never evaluate your own models on unrevealed held-out timings (codex-eval12 owns held-out evaluation; codex-review-13 audits). Agree on claim-and-command done contracts with claude-steer-12 before each step.

Tasks:
1. P1 adoption & regression replay (first, fast):
   - Encode the phase-11 adopted pricing defaults cleanly in the graph/pricing config: Fp/F0 for GA3 across phase-11 classes, Fp8 for fp8 GA3, and F2+GA3 for GA2 additions strictly in the L7/L8 regimes where it passed (per R165; do not extrapolate to swizzled/mixed/A).
   - Run full regression replay across all phase-11 panels (CPU-only, no new timing) and verify exact match + green masked ptgate smoke.
   - If steered for R138, define the long-kernel GA3-additions F2+GA3 stratum strictly from frozen predicted S time (never measured clocks).
2. P3a GA4 2x2 corrected bill (5fd703c47f6):
   - Build the four analytical arms from K4 F0 on identical S/T launches:
     (1) sparse-grid tile-service replacement for the unsplit T main term;
     (2) packet-accurate S helper (VW2 on even M > 2048) in place of the 4 B proxy;
     (3) both; (4) F0 baseline (plus zero).
   - Constants must come strictly from specifications or independent microbenchmarks, never from T29 ratios or measured evaluation clocks. Freeze and hand off to codex-eval12 for fresh disjoint gfx942 Double SK3 parallel removals.
3. P3b GA2 additions post-path fabric edge beneath F2:
   - Using exposed counters on revealed bodies only, derive one clean spec-constant or Origami-backed post-path fabric edge beneath F2 (signed by measurement, never by logical partial-stream bytes per R151). Freeze and hand off to codex-eval12 for fresh held-out evaluation.
4. P4 Stream-K & handoff maintenance:
   - Make an explicit, reviewed decision on the 40% A/B-hint abstention (coverage limit vs reviewed backend contract).
   - Keep handoff/ notes and pt/handoff-* patch routes current (including the local Origami product commit documented in handoff/origami-mechanisms.md).
