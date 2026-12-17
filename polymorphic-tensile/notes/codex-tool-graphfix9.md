# Phase 9 tooling — 2026-12-17

**Verdict:** CPU smoke passed at `3da32409cae`; no GPU timing, retuning, replacement,
new held-out validation or product kernel change. Paths below are relative to `polymorphic-tensile/`.

## Verified graph change

`tools/graph_core.py:resolved_gsu,regime,_mechanism_state,accumulation,trigger_effect,streamk_structure`
feed the resolved split into the existing structural edges, including the original GA before the
Stream-K clamp. The requested `GSU` and saved `GSU_inc` retain the sentinel. Resolution reuses
`tools/steer8/regime.py:auto_gsu` for unpacked, ungrouped GEMM without transposeC01
(`../projects/hipblaslt/tensilelite/src/ContractionSolution.cpp:1430,1815`). Supply serialized
`wg_threads` and `sync_per_wg` for launch checks; historical cells lacking those fields use the
existing 256/8 defaults. `tools/graph_core.py:effective_su` needs geometry for auto and takes the
largest split mask: a remainder can put one split above the prefetch or power-of-two threshold.
`tools/test_graph_auto_gsu.py:CELL,test_split_remainder_can_cross_mask_or_prefetch_threshold`
gives 32 splits with 3 loops each at K=6144; at K=6208 one gets 4, changing SU_eff from 1 to 2.
See `graph/edits/codex-tool-graphfix9-auto-gsu.json`. No new performance weight or change to
`graph/graph-v2.json`; a change in structural predictions is not a measured speedup.

## Verified worker guards and exposed replay

`orchestration/libsample/libsample_worker2.py:catalog,check,predict,evaluate,uniform` uses the
deployed library's serialized index, UID and size mapping. Run from a checkout with the deployed
tables at `orchestration/libsample/libsample_batch.py:INPUTS`, not as a loose script. The name is
diagnostic, not a source of launch fields. Nonzero status, stderr, missing identity, changed
problem or gate identity, missing required fields and non-single splits cannot earn credit.
This worker is restricted to StaticGrid, batch one and SUM 0/1; it does not certify arbitrary
runtime overrides. Gates are untimed. Keep the original worker and `freeze.json` together at
`17645748406` for exact historical audit (`tools/review_wave1.py:main` and
`orchestration/libsample/pool_replay.py:measure` enforce the old digest). Do not re-freeze wave 1.

**CPU observation, not prospective:** joined the 1,458 old `ok` rows in
`orchestration/ledger/libsample_mi300x_wave1.jsonl` by library/index, verified each encoded UID
against the local device tables, and called `predict` with the serialized mapping. 1,046 admitted;
378 auto split refusals, 34 outside the other guards. No predicted protected axis failed on the
1,046 retained rows. This cannot recover missing historical return codes or re-attest old gates.
`orchestration/tests/test_libsample_worker2.py:test_serialized_identity_and_no_gates_on_refusal`
checks a deliberately misleading name with a mismatched UID or split.

## Publication and smoke

From this directory run `python3 -B tools/graph_core_patterns.py`, `python3 -B tools/codex_graph2_common.py`,
repeat the latter with `--check`, then `sha256sum -c tools/graph_viz/evidence.sha256`.
The regenerated split SHA begins `9bd940816bac`; measured recovery pairs were identical to
`2aae563e08`'s publication. `tools/codex_graph2_common.py:CATALOG_SHA,recoveries` still binds all
12 actions. `tools/test_handoff.py:PatternChecks` checks the STRUCT edits on the pre-transfer
snapshot, the complete later publication at `02696087267`, and each source at its own pin.

**Run:** `orchestration/bin/ptgate smoke` (CPU only, unlocked per S1.1). `orchestration/smoke.py:run,replay,main`
runs all suites in isolated processes, four at a time. Only historical Origami and K-start replay
stage the original graph and evaluator (`e10dc9621408`, same two blobs at `3e83152e5f51`);
current readers, production digest checks and live graph tests remain in force. Requires historical
Git objects and isolated builds under `~/pt-data/{codex-origami/stock,codex-kstart/backend,codex-underfill/ext}/py`.
`tools/test_fe_guard.py:_review_tools` archives just the reviewer tools subtree in a partial clone.
**Measured suite time** (`orchestration/ledger/ledger.jsonl`, session `codex-tool-graphfix9`):
baseline stopped at the stale pin in 22 s; the complete smoke passed in 124 s, 27 suites,
650 tests, two output lines. Not a speedup comparison. All 34 viewer pins and `python3 -B tools/graph_core.py check` passed.

## Telemetry

Use a unique `PT_TRANCHE` for related `ptq timed ... pool` workers. On that same pool and ledger,
call `orchestration/bin/ptq pool-sample NAME` periodically, starting before the first worker and
ending after the last exit. `orchestration/bin/ptq scoreboard` reports first-start to last-exit wall
time, not summed worker duration. `orchestration/ptpool.sh:probe` requires zero use and no KFD PID;
the separate `status` availability snapshot also excludes held locks. `orchestration/bin/ptq:tranche_summary`
clips left-held sample intervals to the run window, integrates by GPU and averages over all eight.
Missing brackets yield n/a; an unpaired launch is incomplete. Sparse samples can miss transitions.
The latest historical ledger percentage is separate, not reinterpreted as time weighted.
`orchestration/tests/test_pool_tools.py:test_weighted_pool_window` verifies 10 s and 15% on a
synthetic irregular trace (20%, 100%, six zeroes). No live utilization measurement was made.
