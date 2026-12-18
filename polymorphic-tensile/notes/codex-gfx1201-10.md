# Phase 10(c): does exposing lower-level traffic improve held-out deltas?

Paths are relative to `polymorphic-tensile/` unless they start with `projects/`, `bindings/` or `shared/`.
`D` is a decision or prespecified test, `V` verified code or file evidence, `M` a measurement, `H` a hypothesis.
`G` below denotes `graph/gfx1201-10/`, `T` denotes `tools/gfx1201_10/`.

## Before timing — gfx1201

**H.** If lower-level traffic is on the critical path even when L2 takes longer, exposing its service time
should improve the predicted *change* in latency, not just change an absolute cycle count. Phase 9's masking
diagnostic (`notes/codex-gfx1201-9.md`, search `113/206`) motivates the test; no phase 9 labels enter the estimator.

**V.** The only new edge replaces `max(L2, lower)` with `L2 + lower` where `lower = max(MALL, DRAM)`.
It is opt-in under the existing reuse/camping model, not a change to stock. No constant, overlap downstream,
incumbent, or selection policy was tuned. See `shared/origami/src/origami/gemm.cpp:memory_latency_impl`,
`shared/origami/src/origami/gemm_extensions.cpp:estimate_impl,estimate_with_serial_l2` and `T/predict.py:endpoint`.
That adapter also verifies equal traffic observations and stock prices with the change disabled. The same
serialized incumbent supplies both endpoints. Stock reports traversal mismatches (`stock_flags` in `G/predictions.jsonl`);
both mechanism arms receive the same explicit traversal. Stock is a reference, not a matched traversal ablation.

**V.** `T/panel.py:register,replicas`, `tools/gfx1201_9/panel.py:panel,expand` and
`tools/gfx1201_9/screen.py:tracked,crosswalk` give the draw at base `117f0c31d76`. `G/screen.json:files,hits`
records the prior registrations (including refusals), archive and tracked exposure audit, not a filter on
measured success. This excludes all 1,300 axis and 264 phase 9 registrations, plus the historical panel screen
by release index, UID, symbol digest, padded and unpadded text. No match on those five identities. Of 96,096
GridBased keys, 3,139 were eligible; the draw covers 83 joint strata with 264 distinct bodies, one key per
body (`G/inventory.json:counts,sampled_strata,sampled_codes`). This is a stratified test, not a frequency-weighted
estimate for the whole library. There is no fresh cap-2 cell. Do not replace a failed launch with another body.

**D.** The prediction commit `d19955a9e48751e3eaf77bbc88a3b7c3cc98acf4` preceded even the untimed gates.
`graph/edits/codex-gfx1201-10-freeze.json` binds graph paths, scope, weights and protocol. `G/jobs.jsonl` binds
the launch-derived packet/text digests, four forecasts per contrast, primary order and all replicas in the
subsequent pre-timing release. `T/release.py:packets,job,release` and `tools/gfx1201_9/receipt.py:packet,decode`
check the pointer-free v3 bytes, not a guessed kernel configuration. The stock and existing traffic predictors
are exactly flat on strict/on; the serial variant moves 143 estimates, including 55 predicted gains.

**D.** One primary (`G/release.json:primary`): among the 240 multi-start bodies, compute the difference
`median |serial_l2 − observed| − median |observed|` in natural log latency ratios for strict/on, positive
latency change meaning slower. Resample paired bodies 10,000 times with seed 1217. Require complete receipts
and the 97.5th percentile **below** zero. No replica pooling or controls in that test. Secondary: stock and
traffic comparisons, the exact stock-zero subsets in `G/release.json:secondary`, all individual contrasts,
24 single-start controls, and the prespecified recovery patterns. No model-based choice between recoveries.

**D.** `tools/gfx1201_9/predict.py:design,predict` and `G/predictions.jsonl` specify strict USO (both axes),
SU removal, column-only or row-only orders and the eligible cap-8 and prepacked-A arms. A single-axis result
cannot satisfy a two-axis requirement. All arms for a body run together to preserve ABBA. There is a barrier
after all 264 primaries, then 92 replicas selected by UID hash within cohort × original mapping. The on clone
samples A/A noise. Every contrast gets its own active-replica median absolute run difference as a lower bound
on its floor; below 3% absolute latency change, count a sign as resolved only with independent same-sign
resolution on a replica. Grade predicted-gain precision over **all** negative predictions, unresolved included;
S9.4 requires precision ≥0.8 over ≥20 such calls *and* an individual predicted log gain exceeding twice the
between-run floor. Also report support beyond that threshold. Report recovery parity inside the between-run
term alone as well as inside the combined floor. No automatic enablement from this experiment.

### Untimed disposition and acquisition safeguards (R4/S2)

**V/D.** The `gfx1201_10_pilot` rows in `orchestration/ledger/ledger.jsonl` show final device holders for
`r001..r020` (1), `r021..r036` (2) and `r070..r085` (2); these are chunk endpoints, not contiguous ranges.
The first chunk had recorded its receipts before the old holder check stopped the worker. This is **not** proof
of either contention or idleness. Accept these chunks **only** as packet and bitwise identities: no matching
benchmark process in the snapshots, no events or enqueue samples, successful transcript checks, no performance
inference. `G/release.json:pilots.final_holders` is the complete exception list with receipt digests.
`T/release.py:capture,pilot_review` checks raw untimed transcripts and links every admitted row to a logged
chunk. Timed runs must repeat the gates and match the packets and output fingerprints; no pilot exception
applies. `T/worker.py:locked,checked_snapshot` takes the final check before sealing a timed chunk. A nonempty
holder snapshot must clear (all observed processes exited and a fresh empty snapshot), not just lack a
recognized benchmark name.
`T/audit.py:prefix,cover,chunk` rejects unsealed attempts, missing or mismatched ledger/metadata, failed
postchecks, refusals, changed launch, chronology or barrier violations on restart **and** scoring.

**V/D.** Timed work uses `orchestration/gpu-lock.sh`, `orchestration/bin/ptq:prediction,append` and the
existing local event harness (`tools/gfx1201_9/events.patch`, `T/checked.patch`, `T/worker.py:locked`).
`rocm-smi --showuse` is queried but does not provide utilization on this WSL system. No counters, measured
clock traces, power-cap telemetry or clock pinning. Record the SKU, HIP clock *property*, runtime and driver,
not a claim about realized clocks. Four warmups and one timed replay per mirrored slot, full poisoned-output
readback checked per replay outside events. Compare prepared A only; not packing cost. Per-replay checks can
perturb cache state and single-dispatch timings can include host jitter; the estimand is this checked protocol.
