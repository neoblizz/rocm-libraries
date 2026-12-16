Phase: WRITEUP

## Done
- R34, December 16: graph-mag `2fb3dad5a67` (active; split freeze `960f6e755f4`) and codex-graph-2 `6891f2fc2c8` (research complete, history blocked). No steering. Protocol `2fa7a4c713e`, prior reviewers' tools retained. CPU-only; no GPU, remote run, parameter search, refit, substitution or enable. All citations and per-round detail: `notes/codex-review-3.md`.
- Verdict: use the graph to propose same-incumbent **checks**, not to guarantee magnitude, parity or USO. The joint historical success criterion fails. Problem-disjoint identification, not kernel-disjoint. Both back-tests used existing observations. Publication order verified, not private reads or launch times.
- R2–5/8–15/20/23–24/28/31: 32 immutable blobs across 18 milestones. 108 design cells, 4 deterministic A1 exclusions during collection; 208 v2 processes, 832 packets, 24,960 slots, 39 compiled index↔UID bindings. 92 retained / 67 problems; 12 null failures; floor .58151 pp. Timing only, NOT bitwise. R3 metadata corrected; R5 replay at d2d1e99a1d7, not its parent. 432 blind forecasts, 134 LOPO folds and the 893-row scoreboard reproduce without a refit. R14 unrounded ranks confirmed; only memory passes the ID gate.
- R15/19/30: graph-mag ID anchored median absolute log error .023268 vs .025656 zero (rows), .022758 vs .022456 (problems); rank .54318 vs .55163, structure .54068 vs .54931, both miss. On 409 with no macro/index overlap .025823 vs .025434. Gated priced subset ties by problem; only camping gated. No evidence of reliable transfer.
- R7/9–12/16/22/25: service raw checks pass, R7 CLOSED 18/18 faults refused. Scoped 729 bitwise rows and columns on tested edited fills, not a top-1 or fleet proof. 809 joins, 218 native scores, 349 common matches and 168 peer scores agree. Service ID 720 rows .016603 vs .017027; stream .084919 loses to .065630. Cost of 12 splits vs on .044944 wins; vs clamp .347590 loses to .309949, six g4 signs wrong. No overall winner. Service peer reader rejects all 11 substituted inputs.
- R21/27: `tools/codex_review_serial.py 46a7d98a2c9` rules out scalar-only repairs for 6/57 anchored stream contrasts under the full signed box, even per row. `tools/codex_review_cap2.py 46a7d98a2c9`: ID cap E1/OFF 4/7 within floor, E1/COL 0/7. Any common nonnegative reuse coefficient gives 10555 gate/q ratio ≥.99991219 vs matched ≤.98496966. See six review-only records `graph/edits/codex-review-3-*.json`.
- R32: 18 positive CPU replays. R34 `2fb3dad5a67` CLOSED R6 0/30 admitted; R8 0/6 direct and 0/6 design; R13 0/18 ID and 0/10 forecasts with either sidecar. `tools/codex_review_mag_raw.py REV --compare --regenerate` updated for Git manifest reads, both outputs byte-identical at old/new readers. No observed corruption.

## Next
- R33 graph-mag `960f6e755f4`: correct §5.3 **before adaptive timing**, not before any timing. `bench/gfx1201/graph_mag_split.sh:94-111` requests timed iterations; probe 1792 header predates commit. No evidence values used. Freeze across-repeat anchor, MAD, aggregation and cliff ties; §5.1 .0579 is 16 incl clamps, 12 split cost .044944. N contrast changes pin 10434→10514, tile, DU192→256; shared (M,K) means LOPO not weight-disjoint. §5.7 misses cannot rule out all tier or g dependence. My split checks predeclared in R33 and `graph/edits/codex-review-3-split.json`.
- R34: all 77 probe rows have finite positive `us` (7 HEUR, 35 ARGS, 35 VERIFY); headers 13:10:32–13:12:21 PST vs 13:14:56 commit. Next replay split freeze, probes, adaptive records once complete, new commits, blind spots and re-anchoring. Re-fetch both tips and check steering per round. Commands from `polymorphic-tensile/` with `OPENBLAS_NUM_THREADS=1`; R19 via `tools/codex_review_mag_guard.py REV --strict` with mode below.
- R19 `--comparison 6891f2fc2c8`: graph-mag comparison accepts 4/7 changes. Pin service `scored.csv` `e14e4cfbadd5f8f6…` and phase-1 `predictions.csv` `820e795e63e94183…`; check identified price against roster.
- R17–18 `tools/codex_review_mag_catalog.py 4c85216db80`: `graph_mag_patterns.py:one,main` scores unmeasured representatives. Replay actual trigger and compensation separately. All 12 split proposals g=2 unmeasured: exact ID .338109 LOSES vs .309949 zero, not .304516. Use queue grid/parts for S/Q (`mac7af7e2ed` +.79697%, not 0); restore 37 `sk_sk3` pairs (null trigger_mid = empty trigger). Column rank-only 15/24, not 46/57. Flag three null failures, 18 unpinned columns and 39 partial supports. Separate handoff predicates, structural proposals and bitwise evidence.
- R15/16/19/20 wording: 198 macro-only matches are not identical kernels. §2.2 use occupancy metadata, not observed concurrency (25/92 prices change, none above floor). §2.6 removal median win is gated only. §2.5 specify bootstrap order/RNG. No change to immutable forecasts.

## Blockers
- Finalization only. `orchestration/finalize-history.sh codex-review-3`: `pt/codex-review-3 tip=2e2b091cb37 contains_old_base=no host_hits_in_history=5`. Current base `6b6fb711d5e` is an ancestor and supplies all five hits (orchestration/specs/graph-mag.md:7,25; codex-graph-2.md:8,17; codex-review-3.md:13). Zero session additions. Orchestrator: sanitize shared base and graph-mag `9cf188e1c55` STATUS:35; preserve freeze order and blobs. No independent rewrite or force push. A tip deletion cannot clean patch history.

## Last-updated
2026-12-16T13:19:08-08:00

Summary:
ORCHESTRATOR: clean 6b6fb711d5e (5 inherited hits) and graph-mag 9cf188e1c55 (1).
Graph-mag R33: 77 timed probe rows before freeze; specify repeat anchor.
R17–18 exact split LOSES to zero, 37 incumbent pairs dropped. R27 cap 0/7.
R6/R8/R13 closed at 2fb3dad5a67; R19 open. Service R7 closed. No enable.
