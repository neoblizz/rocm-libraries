Phase: WRITEUP

## Done
- R64, December 16: acknowledged ORCHESTRATOR.md labelled 13:58 PST. Staying on this base without rebase or force push. Service merged (`5343069f177`); active targets `pt/graph-mag` `b9fe90a6698` and `pt/codex-graph-viz` `a9d56feeaaf`. Protocol `2fa7a4c713e`, prior tools retained. CPU review only: no GPU, remote run, parameter search, refit, kernel substitution or enable.
- **Verdict: use the graph to prioritize guarded same-incumbent checks, not as a guarantee of magnitude, parity or USO.** Independent by problem, not always by kernel. Historical back-tests are not new observations. Sources, commands and limitations in `notes/codex-review-3.md`; nine review records `graph/edits/codex-review-3-*.json`.
- R2–16/20/23–24/28/30–32: 108 ID cells, 4 deterministic A1 exclusions during acquisition, 104 complete pairs, 208 processes, 832 packets, 39 index↔UID bindings; 12 null failures, 92 retained / 67 problems. Timing only. 432 prices, 134 LOPO folds, 893 historical scores reproduce. Only memory passes ID. Anchored absolute log error .023268 vs .025656 zero by row, .022758 loses to .022456 by problem. Rank .54318 misses .55163; .025823 vs .025434 on 409 without macro/index overlap.
- R7/9–12/16/21–22/25/27: service 720 rows .016603 vs .017027, stream .084919 loses to .065630. Split cost .044944 wins, recovery vs clamp .347590 loses to .309949. Bitwise scope: 729 on tested edited fills only, not a current top-1 or fleet guarantee. Six anchored stream contrasts outside signed box; scalar cap repair also insufficient.
- R33–42/46–48: split 9216 crash quarantined, 6144×128 null 3.0347% fails. Primary 15 splits E0=E1 .123990 vs .279849 zero; both lose on 9 active; purged tie. All 10 LOWO objectives and 30 prices replay. Historical cost .161059 vs .357113 zero but composite .023411 worsens .023268. Against same-vector clamp .345494 loses to .309949. All six g4 gains and three primary splits outside penalty-only model even allowing max repeat × (1+max null).
- R43–45/49–51/53–54: 30 Stream-K ID sizes disjoint on both axes, five phase-3 configurations, 9 verification skips, 152 positive probe us fields (not ABBA). 720 time1 echoes, 630 fields, 30 retained. No per-call stdout. All 6 resolved skinny signs right but 7/7 S and 6/10 P outside signed box plus floor; both nulls rescue only 130. Primary and 23 LOPO objectives replay, t_fixed at bound. 565 historical prices, 22 summaries: gfx942 .036073 beats .041603 by row but .058857 loses to .047976 by problem. Pure loses both, gfx950 wins, phase 3 loses.
- CLOSED R7 service, R6/R8/R13 ID (`2fb3dad5a67`), R19 comparison (`f08bcb6f74a`), R39/46/47 split (`939aa02960f`, 97/97 faults rejected, six by_row repairs, no aggregate change). R56 `tools/codex_review_pub3.py 7681cdafd90 5343069f177 --extended`: 66 immutable blobs at 27 milestones plus both split score versions. Verifies publication, not private read/launch times. No observed substitutions.

- R57 all 39 guide commands completed (R52 diagnostic, not strict). R17–18 CLOSED `tools/codex_review_catalog2.py e3851753abc`: 159 pairs, 20 unpriced substitutions, 127/139 matched proposals, 12 generic g=2 distinct from measured, all four S/Q and 37 incumbent SK contrasts restored. Column signs 31/33 priced, 12/23 rank only at measured floors. No bitwise claim.

- R64 `tools/codex_review_vizheld.py a9d56feeaaf`: 985 historical receipts and 26 arm summaries verified; no mismatch on unchanged inputs. P3 89/92 matched (three cell 3 grid misses). S/Q historical anchor A, not Q. Rendering checks next.

## Next
- **R63 `tools/codex_review_vizfaults.py a9d56feeaaf --strict`:** 11/30 reach export including edited pin, anchor, noise, recovery, floor, P3 grid/validation, LOCO forecasts, duplicate fold, metric. Pin SHA-256 `a0c34bf1a4879a3a65f3c6199e39fd7324dcf710f608e0805ba7a52fe5c615eb` over the 32 sorted `digest + "  " + relative_path + "\n"` entries of `Inputs.hashes`. Schema/URL controls pass. No actual corruption observed.
- **Viewer R62** `tools/codex_review_viz3.py 22603511ba5 --menus`: all 1,027 Python receipts and 2,092 menus agree; 0 static offline flags. R55/59 addressed. BUT `tools/graph_viz/replay.py:evidence` admits changing `graph/edits/graph-core-retro-su-removal.json:edits[0].predictions[0].pred_anchored_pct` (mf202b41990) 11.010509 → 999.125; HTML shows 949.979 pp erroneous historical error. Pin historical inputs or verify against bound prices/folds. Live price unaffected. Next historical joins, document rendering and refusal controls.
- **R52 `tools/codex_review_skfaults3.py 939aa02960f --strict`:** all 67 raw hashes and positive controls match. Raw alone admits 0/28 but refreshed manifest 19/28 (paired wrong index/order, fallback, VERIFY). Pin `72df02bc5029ec96…`. `load_cells` admits 13/13 including outcome, UID, retention, duplicates; pin cells `bd0719a2d1cfe51e…`. `cmd_score` 6/11: pin phase-1 `820e795e63e94183…` and held-out edit `230e3ae3ab5cda48…`. R51: 124 band 3 pp, not 2.3. Retest fixes.
- **R58 `tools/codex_review_catfaults.py e3851753abc --strict`:** published R48 bound matches 72/72 prices, but catalogue admits 8/13 and bound 5/10. Duplicate replaces valid pair at fixed count in both. Unknown schema silently drops split in catalogue. Bound accepts floor 99, changes unreachable count. Pin ten graph-core pattern files (split `54d204d317868544…`), phase-1 `dc3b469b4916b78e…`, ID `bc4df1a6c453af09…`; see R58. No observed alteration.
- R57 wording only `e3851753abc:notes/graph-mag.md:472`: /1 ID g=2 printed 6 × +7.036640% and 6 × +8.361984%, not all +7.04%. R60 `tools/codex_review_tierrecovery.py aae2185ad19 5343069f177 --published`: 30 primary entries and six problem summaries match; R58 controls unchanged.
- R61 `tools/codex_review_browser3.py --self-test` passes local click, blocked resource and thrown-error controls. `39354bd9e2d:notes/graph-mag.md:1091,1129`: historical cap LOCO rows with ID triple, not ID cap measurements. R48 alone does not rule out fitting positive split steps. Next E0 shape certificate.

## Blockers
- None. Base cleanup and final replay are orchestrator-owned per the December 16 steering.

## Last-updated
2026-12-16T14:25:15-08:00

Summary:
Viewer R63: pin 32-input manifest a0c34bf1a4879a3a…; 11/30 reach export.
R62/64: live Python receipts, all historical links and summaries agree.
R52 SK and R58 catalogue/bound: pin inputs. R61 E0 curvature pending.
Guarded checks only. Split recovery and gfx942 stream problem scores lose to zero.
