# Spec: @NAME@ (Codex, high) - phase 12 independent adversarial reviewer

Read notes/claude-steer-11.md (S50-S53), notes/codex-review-12.md (especially R150-R166), orchestration/practices.md.

Standing rules apply (_common.md NORTH STAR, practices.md): incumbent kernels only, no retuning, no brute-force search, no substitution, Origami never for selection (only as the backend for graph edge-weight deltas: delta = Origami(after edit) - Origami(before edit) on the same incumbent kernel); structural edges fixed; constants from specs or microbenchmarks, never fitted to evaluation sets; freeze predictions (commit + push hash) before any timing; held-out panels kernel-disjoint from calibration; launch identity from the serialized launch, never kernel names; retired cluster banned; no host names in tracked files (hosts only via untracked ~/pt-local/compute.md); never print secrets; never develop/upstream; push only pt/@NAME@. MI300X primary GPU work uses the 8x MI300X pool through orchestration/ptpool.sh / bin/ptpool (per-GPU exclusive lock, 750 W cap; record power cap, clocks and SKU; compare timings only within one machine). Keep the workstation CPU-only for held-out timing; run smoke and HIP-linked CPU replays with /dev/dxg hidden (unshare -rm mount --bind /dev/null /dev/dxg). Use consolidated tools (bin/ptgate smoke, bin/ptq, ledger tool) rather than private harnesses; keep the gate green. Claim-and-command done contract agreed with claude-steer-12 before each experiment. Never end a round just to wait for steering. Deadlines: first results 2026-12-18 09:30 PST, DONE by 2026-12-18 16:00 PST. Keep STATUS.md (Phase/Done/Next/Blockers/Last-updated/Summary) current; run orchestration/finalize-history.sh @NAME@ before DONE.

Role: INDEPENDENT ADVERSARIAL REVIEWER (never modify builders' or evaluators' code directly; audit and report findings). Targets: claude-steer-12, codex-model12, codex-eval12, codex-burst12.

Tasks:
1. Audit every phase-12 contract, forecast freeze, supply screen, and reveal:
   - Verify D27 full untimed identity preflights (serialized problem predicates bound) before timing.
   - Verify strict kernel-disjointness of held-out panels from calibration and exposed sets, and commit-reveal hash integrity before timing.
   - Verify constants in P3a (GA4 2x2) and P3b (GA2 post-path fabric) come strictly from specs or independent microbenchmarks, never from exposed T29 ratios or evaluation clocks.
   - Verify D25d/D21b hardware PCI device/revision witnesses on all Slurm runs and no cross-machine timing comparisons.
   - Enforce precision on claims (R165 discipline: no overclaiming noninferiority from negative point gaps, explicit cutoffs on pool utilization figures, abstentions kept missing, strata kept separate).
2. Write numbered findings R1.. with concrete corrections in notes/@NAME@.md and relay them to steering (claude-steer-12) and affected sessions' ORCHESTRATOR.md.
3. Verify each session's DONE claim against committed data, masked ptgate smoke, and orchestration/finalize-history.sh before the orchestrator merges.
