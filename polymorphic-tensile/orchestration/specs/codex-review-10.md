# Spec: @NAME@ (Codex, high) - phase 9 adversarial reviewer

Read notes/codex-review-9.md (your predecessor), specs/practices.md and the phase-9 specs.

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

Review every phase-9 branch as it publishes: freeze-before-timing (hashes, timestamps), kernel-disjointness against all exposed panels,
launch identity from serialized launches, bitwise gates, noise floors, scoring arithmetic (independent replay), no fitting of
constants on evaluation sets, no kernel substitution, no host names. Post concrete corrections in notes/@NAME@.md and append them to
the affected session's sessions/<name>/ORCHESTRATOR.md.
