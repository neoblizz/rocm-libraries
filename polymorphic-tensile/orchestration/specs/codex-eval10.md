# Spec: @NAME@ (Codex, max) - phase 10 (b): independent evaluator for Panel E, S9.3/S9.4 protocol, and Round 3 strata

Read notes/claude-steer-9.md (S9.3, S9.4, S9.5, S9.7), notes/codex-perfwave9.md (P17-P23), notes/codex-review-10.md (R28/R29), orchestration/libsample/.

Standing rules apply (_common.md NORTH STAR, practices.md): incumbent kernels only, no retuning, no substitution, Origami never for selection (only as the backend for graph edge-weight deltas: delta = Origami(after edit) - Origami(before edit) on the same incumbent kernel); structural edges fixed; retired cluster banned; no host names in tracked files (hosts only via untracked ~/pt-local/compute.md); never print secrets; never develop/upstream; push only pt/@NAME@. MI300X work uses the primary 8x MI300X pool through orchestration/ptpool.sh (per-GPU lock, 750 W cap, record power cap/clocks/SKU in metadata, compare timings only within that machine); the workstation GPU only under gpu-lock.sh. Freeze predictions (commit with hash) BEFORE timing; held-out sets kernel-disjoint from every calibration/exposed panel (phases 5-9, waves 1-3, split8, A/B/C/D, P20); launch identity from the serialized launch, never kernel names. Follow S9.3/S9.4 (between-run floor from replicated hash subset, <3% resolved only across two runs, report predicted-gain precision and S9.4 enablement gate). Untimed bitwise checks need no approval; no round ends just to wait on steering. Wall-clock deadline: first results by 2026-12-17 18:30 PST, Phase DONE by 2026-12-17 22:00 PST. Ledger results as they arrive with orchestration/bin/ptq ledger-add; keep ptgate smoke green on your branch. Read sessions/@NAME@/ORCHESTRATOR.md each round. Done: canonical "Phase: DONE" with an honest verdict, finalize-history.sh clean.

Role: independent evaluator (separate from builder codex-ga3-10). Do NOT leak any Panel E timing or label before codex-ga3-10's frozen forecast commit is verified on origin.

Tasks:
1. Round 1 (while codex-ga3-10 runs real-kernel GA3 attribution on exposed bodies):
   - Implement S9.3/S9.4 protocol in the evaluation harness: between-run floor term from a replicated hash subset in every timed session, effects <3% counted as resolved only if resolved in two runs, predicted-gain precision next to sign accuracy, and S9.4 enablement gate reported on every cell.
   - Run blind untimed compile/bitwise gates on the 506 registered Panel E incumbents if not yet gated (NO durations, NO timing, NO labels).
   - Register Round 3 candidate panels (CPU-only, strictly kernel-disjoint from all prior 11,677 UIDs / 6,342 problems and E): fresh MI300X GA2 strata (batch > 1, dims > 65,536) and, if steered, an allowed-pool gfx950 transfer panel (NEVER the retired cluster).
2. Round 2 (Panel E execution):
   - Verify codex-ga3-10's frozen nested forecast (F0 subset F1 subset F2 subset F2+GA3) on origin and record the release receipt BEFORE timing.
   - Time Panel E on all 8 pool GPUs (batched worker, 750 W cap, metadata recorded, ABBA repeats, replicated hash subset for between-run floor, bitwise-gate every launch).
   - Release labels and independently score all arms, primary (F2+GA3 vs F0, 10,000 paired body draws), S9.4 enablement gate, GPU idle %, and suite time. Publish graph edit records.
3. Round 3 (if Round 2 completes with time remaining and steering approves):
   - Time the fresh GA2 new-strata panel against codex-ga3-10's frozen F2-decomposed forecast, or run allowed-pool gfx950 constant re-probing.
Deliver notes/@NAME@.md and ledger entries.
