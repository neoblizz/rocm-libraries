Phase: WRITEUP

## Done
- R55, December 16: acknowledged ORCHESTRATOR.md labelled 13:58 PST. No session-side rewrite or force push. Service merged (`5343069f177`), `pt/codex-graph-viz` `9963a3679ea` protocol only; `pt/graph-mag` active `7681cdafd90`. Protocol `2fa7a4c713e`, prior reviewers' tools retained. CPU-only; no GPU, remote run, parameter search, refit, substitution or enable. Citations: `notes/codex-review-3.md`.
- Verdict: use the graph to propose same-incumbent **checks**, not to guarantee magnitude, parity or USO. The joint historical success criterion fails. Problem-disjoint identification, not kernel-disjoint. Both back-tests used existing observations. Publication order verified, not private reads or launch times.
- R2–5/8–15/20/23–24/28/31: 32 immutable blobs across 18 milestones. 108 design cells, 4 deterministic A1 exclusions during collection; 208 v2 processes, 832 packets, 24,960 slots, 39 compiled index↔UID bindings. 92 retained / 67 problems; 12 null failures; floor .58151 pp. Timing only, NOT bitwise. R3 metadata corrected; R5 replay at d2d1e99a1d7, not its parent. 432 blind forecasts, 134 LOPO folds and the 893-row scoreboard reproduce without a refit. R14 unrounded ranks confirmed; only memory passes the ID gate.
- R15/19/30: graph-mag ID anchored median absolute log error .023268 vs .025656 zero (rows), .022758 vs .022456 (problems); rank .54318 vs .55163, structure .54068 vs .54931, both miss. On 409 with no macro/index overlap .025823 vs .025434. Gated priced subset ties by problem; only camping gated. No evidence of reliable transfer.
- R7/9–12/16/22/25: service raw checks pass, R7 CLOSED 18/18 faults refused. Scoped 729 bitwise rows and columns on tested edited fills, not a top-1 or fleet proof. 809 joins, 218 native scores, 349 common matches and 168 peer scores agree. Service ID 720 rows .016603 vs .017027; stream .084919 loses to .065630. Cost of 12 splits vs on .044944 wins; vs clamp .347590 loses to .309949, six g4 signs wrong. No overall winner. Service peer reader rejects all 11 substituted inputs.
- R21/27: `tools/codex_review_serial.py 46a7d98a2c9` rules out scalar-only repairs for 6/57 anchored stream contrasts under the full signed box, even per row. `tools/codex_review_cap2.py 46a7d98a2c9`: ID cap E1/OFF 4/7 within floor, E1/COL 0/7. Any common nonnegative reuse coefficient gives 10555 gate/q ratio ≥.99991219 vs matched ≤.98496966. See six review-only records `graph/edits/codex-review-3-*.json`.
- R32: 18 positive CPU replays. R34 `2fb3dad5a67` CLOSED R6 0/30 admitted; R8 0/6 direct and 0/6 design; R13 0/18 ID and 0/10 forecasts with either sidecar. `tools/codex_review_mag_raw.py REV --compare --regenerate` updated for Git manifest reads, both outputs byte-identical at old/new readers. No observed corruption.
- R35 `tools/codex_review_tier3.py 7d228fe86a7 6891f2fc2c8`: all 112 prices/term maps reproduce. Seven disjoint split problems, six weights, all four pins in ID. E1 changes 10/21 splits; 5/21 doubling gaps increase, 10 decrease. No difference on 9216 despite onset 2.
- R36 `tools/codex_review_tierraw.py 7d228fe86a7 --times`: 35 main + 21 post packets and 406 listings pass. Freeze precedes 28 adaptive headers. 9216 rep2 s8 slot5 EXIT 139: quarantine all four arms, no onset-2 test. 288 calls on 6 complete problems, 12 cv>.2 incl 4 base. Synchronized wall time; USO by driver/marker, not in timed listings, no bitwise.
- R38 `tools/codex_review_tier3.py 7cb4ffc7f0e 6891f2fc2c8`: swapping just kappa_reuse for the purged coefficient raises **all 12** option_b predicted time ratios by 1.450913% or 1.456352% relative, regardless of split constants. Sensitivity, not a corrected fit.
- R40 `tools/codex_review_tierscore.py 6a80d3a64f0 --detail`: 5 reductions reproduce. 6144x128 null 3.0347% fails; primary 15 splits E0=E1 .123990 vs .279849 zero, but active 9 E0/E1 .325936/.272634 both lose vs .235407. H-tier 2/5, H-g8 4/5. S1 changes mask (18), E1 loses. R33–35 corrected in S3, subject to selection caveat.
- R41–42 `tools/codex_review_tierscore.py 07645f67d7e --published` and `tools/codex_review_tierfit.py 07645f67d7e --routing`: all 1,056 price occurrences checked. Purged sensitivity E0/E1 .218425 tie. 24 frozen old-menu prices, 14 traces, both objectives and all training masks pass. LOWO .170487 vs .279849 zero from stored predictions only. Launch at zero, |corr|>.90 cost/reduction. Next historical scores, same-pin clamp and recovery bound.

- R44 `tools/codex_review_skprobe3.py e62129940a2`: descriptors, raw summary, 10 index↔UID pairs and strict validation OK. §1.3: **9 not 12** size skips per arm (105,108–110,114–115,118–120); distinct shapes, same kernel/stratum as another pass. 152 positive probe us fields printed (50 discovery, 60 summary, 42 validation), no ABBA rows. Not proof of use.

- R45 `tools/codex_review_skdesign3.py e62129940a2 6891f2fc2c8`: 30 paths/240 prices pass, disjoint on both axes (197 CSVs at freeze parent + peer), four shared internal operand pairs. §1.2 W: 8 S2w `whole=False`, so tier floor CAN bind (102 phase-1 0.5× +30.418% not overhead-only +2.459%). Check at fitted anchors. Skinny combines 4 parallel(DP), 3 tree.

- R46 `tools/codex_review_tierfaults.py 5fc2b5c7090 --strict`: R39 CLOSED 0/39 probe, 0/31 time, 0/5 S2 admitted. Four published panels, E0 route and historical report still reproduce. No observed corruption.

- R47 R19 CLOSED `tools/codex_review_mag_guard.py f08bcb6f74a --comparison 6891f2fc2c8 --strict` rejects 7/7. All 10 split LOWO objectives/30 prices, choice, 12-row cost aggregates and post hoc composite reproduce. Anchored .161059 vs .357113 zero, but composite .023411 worse than .023268.

- R48 `tools/codex_review_tierrecovery.py 17423e34fef 6891f2fc2c8`: vs same-vector clamp .345494 loses to .309949 zero; 0 predicted vs 6 observed gains. All 6 g4 require ratio ≤.932941 vs model ≥.987698 even deleting all three penalties. Also 3/15 primary + 3/18 S1 incompatible (1792 all g). Max repeat × (1+max null), not CI. No penalty-only repair. R15/16/19/20 wording amended.

- R49 `tools/codex_review_sktime3.py e62129940a2`: 720 time1 echoes, 180 blocks, UID/index, order, iters, summaries and both arms pass. No per-call stdout. Incumbent A/A retains 30 (15 floor=1%). Edit nulls 121=6.6928%, 130=5.8628%: report max-null sensitivity, not a mask change. Next R43/R45 bounds, R49 negatives and publication check.

- R50 `tools/codex_review_sktime3.py 9a3303156a0 --published`: 630 fields agree. R43–45 wording addressed. 113 historical SK prices frozen `b0eff0eb0c6`. Viewer protocol committed before review.

- R51 `tools/codex_review_skbounds3.py ff05ee23631 --detail`: 6/6 resolved skinny signs right but 7/7 S and 6/10 P outside entire signed box + declared floor even per cell. Using both nulls rescues only 130. §2.3 124 band = 3 pp not 2.3. First-extra counts differ on 13; changing counts alone moves phase 1 ≤.727 pp at observed anchors. No scalar-only repair.

- R52 R46–47 CLOSED at `939aa02960f`: `tools/codex_review_tierfaults.py 939aa02960f --pipeline --strict` rejects all 97, `tools/codex_review_tierback.py 939aa02960f` passes. Six by_row corrections, no change to aggregate scores or prices of record.

- R53 `tools/codex_review_skfit3.py 7681cdafd90 --routing`: primary + 23 LOPO costs, both secondary masks, 1,144 residuals with solver intercepted agree. LOPO .022666 vs .029945 zero but only 3 controls win by stratum. t_fixed=9 at bound, local SE 1.765 unweighted vs 30.576 µs soft-L1 sensitivity.

- R54 `tools/codex_review_skback3.py 7681cdafd90`: 565 prices, 22 summaries and order `9a3303156a0` → `b0eff0eb0c6` → `ff05ee23631` pass. gfx942 .036073 (.039720 ws0) beats .041603 by row but .058857 loses to .047976 by problem. Pure SK loses both. Gfx950 wins; phase 3 loses. No rescue per criterion 4.

## Next
- **Viewer R55** `tools/codex_review_vizcases.py 9963a3679ea`: 20 KRing paths say *unpriced* despite API 0. All 27 S/Q anchors differ: direct Q vs composed A (`mdb59259d62` +2.532384 vs +4.103672%). Distinguish controls and attribution. `tools/codex_review_offline3.py --self-test` passes 6 inline and 26 refusal controls. HTML pending.
- **R52 `tools/codex_review_skfaults3.py 939aa02960f --strict`:** all 67 archive hashes and positive controls match. Raw alone admits 0/28 but refreshed manifest 19/28 (paired wrong index/order, fallback, VERIFY). Pin `72df02bc5029ec96…`. `load_cells` admits 13/13 including outcome, UID, retention, duplicates; pin cells `bd0719a2d1cfe51e…`. `cmd_score` 6/11: pin phase-1 `820e795e63e94183…` and held-out edit `230e3ae3ab5cda48…`. No observed corruption.
- Audit `pt/codex-graph-viz` per steering: Python edit algebra only, zero external URLs in HTML, round-trip and refusal checks. Retest graph-mag fixes and publication chain; prepare combined replay guide.
- R17–18 `tools/codex_review_mag_catalog.py 4c85216db80`: `graph_mag_patterns.py:one,main` scores unmeasured representatives. Replay actual trigger and compensation separately. All 12 split proposals g=2 unmeasured: exact ID .338109 LOSES vs .309949 zero, not .304516. Use queue grid/parts for S/Q (`mac7af7e2ed` +.79697%, not 0); restore 37 `sk_sk3` pairs (null trigger_mid = empty trigger). Column rank-only 15/24, not 46/57. Flag three null failures, 18 unpinned columns and 39 partial supports. Separate handoff predicates, structural proposals and bitwise evidence.

## Blockers
- None. Base cleanup and final branch replay are orchestrator-owned per the December 16 steering. Keep working on the existing base.

## Last-updated
2026-12-16T14:03:32-08:00

Summary:
Viewer R55: distinguish Q vs A anchors (27) and unpriced KRing (20).
R46/47 closed. SK R52 admits 13/13 ledger faults, 6/11 score faults. Pin hashes.
R48 split recovery .345494 loses to .309949. All 6 g4 gains outside model.
SK: gfx942 fails problem vote. 7/7 S and 6/10 P outside signed box + floor.
