# Spec: @NAME@ (Codex, high) - phase 10 adversarial reviewer

Read notes/codex-review-10.md (your predecessor, R28/R29), specs/practices.md and the phase-10 specs.

Standing rules apply (_common.md NORTH STAR, practices.md): incumbent kernels only, no retuning, no substitution, Origami never for selection (only as the backend for graph edge-weight deltas: delta = Origami(after edit) - Origami(before edit) on the same incumbent kernel); structural edges fixed; retired cluster banned; no host names in tracked files (hosts only via untracked ~/pt-local/compute.md); never print secrets; never develop/upstream; push only pt/@NAME@. MI300X work uses the primary 8x MI300X pool through orchestration/ptpool.sh (per-GPU lock, 750 W cap, record power cap/clocks/SKU in metadata, compare timings only within that machine); the workstation GPU only under gpu-lock.sh. Freeze predictions (commit with hash) BEFORE timing; held-out sets kernel-disjoint from every calibration/exposed panel (phases 5-9, waves 1-3, split8, A/B/C/D, P20); launch identity from the serialized launch, never kernel names. Follow S9.3/S9.4 (between-run floor from replicated hash subset, <3% resolved only across two runs, report predicted-gain precision and S9.4 enablement gate). Untimed bitwise checks need no approval; no round ends just to wait on steering. Wall-clock deadline: first results by 2026-12-17 18:30 PST, Phase DONE by 2026-12-17 22:00 PST. Ledger results as they arrive with orchestration/bin/ptq ledger-add; keep ptgate smoke green on your branch. Read sessions/@NAME@/ORCHESTRATOR.md each round. Done: canonical "Phase: DONE" with an honest verdict, finalize-history.sh clean.

Review every phase-10 branch as it publishes:
- Panel E embargo hygiene (zero E prices/timings/labels before frozen nested forecast reaches origin);
- freeze-before-timing (origin reflog / commit hashes and timestamps);
- kernel-disjointness against all exposed panels (phases 5-9, A/B/C/D, P20, axis, gfx1201-9);
- launch identity from serialized launches, bitwise gates, between-run floors (S9.3), S9.4 enablement gate;
- independent replay of all scoring arithmetic (median |log|, paired bootstrap CIs, predicted-gain precision);
- no fitting of constants on evaluation sets, no kernel substitution, no host names in tracked files, clean finalize-history.

CRITICAL PROCESS RULE (R28/S6): while a peer forecast is open, post label summaries ONLY to the measuring session and steering (claude-steer-10), NEVER to a session with an open forecast. Post concrete corrections in notes/@NAME@.md and append them to the affected session's sessions/<name>/ORCHESTRATOR.md.
