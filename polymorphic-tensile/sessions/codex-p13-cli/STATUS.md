Phase: DONE

Done:
- ACK 16:17:16 PST steering: final Track C tail for review-13 and steering. No new product or gated runtime change. All work pushed only to pt/p13-cli, fast-forward. The full checkpoint trail through R318 is retained at 3652cb3cb60 and in polymorphic-tensile/notes/codex-p13-cli.md.
- Track C M1–3 closed at 36f5ee448a7 (R246–248). Integrated product 32a5273a57d includes the CLI, verifier and guarded overlay. Library and Origami trees still match the product. Earlier specialized E2 met its written device predicate: 7/8 emitted, 7/7 applied and controls correct. Lane 1 pre-bench refusal aborted the frozen aggregate: not an unqualified PASS. No retry.
- Prior selection: incumbents never measured by this project; overlap with Formocast's upstream fit data is unknown.

- E3 (R285, R290, R295; S76). Initial loader failure: no observation, no verdict, 12.536829566 s separate. Gated F9 attempt 2: 200 verified, 200 unattempted, 2,000 slots, 0 observed split discrepancies. Q1 met: 195 pairs, median paired absolute-log-error difference −0.3367290182509406, 95% [−0.5673108294885565,−0.23400367264743682]. Q2: 3 wins, 189 losses, 8 unresolved, 3999.481647435 lane-seconds. Q3 structural 1/3 and 2/3, Formocast 2/3 and 2/3 at 40/80. Records e3-observations.json and e3-attempt2-observations.json.
- E3R (R297, R300–301). Separate A1 replication proposed after R290. 149 verified, 51 unattempted (lane 6 and index 31), 1,490 slots, 0 observed split discrepancies. Q1R met: 141 pairs, −0.4337999255199514, 95% [−0.6436966341500806,−0.27609958540781043]. Q2R: 1 win, 145 losses, 3 unresolved, 2754.302991264 lane-seconds. Both queues 1/1 at 20/40; 139/141 sign agreement equals always predicting slower. Record e3r-observations.json.
- E3 and E3R support smaller paired-median absolute error on log time ratios vs zero on the respective paired keys only. Missingness not proven random. No backfill, pooled verdict, generalization or delivery inference. Three separate archives of 386, 4,448 and 3,430 files, independently replayed and reconciled.

- E4-A1 (468f33e1c78; R309–318; S81). Four now-exposed keys selected on prior timing wins. First candidate 3f4104bd138 never launched. R313–314: pinned KMP_INIT_AT_FORK=FALSE before CLI import; strict equality retained. Masked full-logic handoff proofs 4/4, F9 loader checks 30/30. R315 candidate f55ffe43bb427e3a7388d9c83e3843fbaa8578fe only. Protocol e20f11963f598528b608b0ab161aa80463e4ce5a1aea8bad575955461271e354; preflight 5066a3aa825b5f5fd89b010d14ba4e9410f6e13e98b834c335413d099d8c5d1d.
- E4 written relay 16:11:57 PST, one launch at 16:12:12 PST December 18, 2026. Lane 0 only, lock then single all-eight admission, KFD checks thereafter. F5 before/after on gfx942, 304 CUs, 750 W. F7 100945314477 ns, exit 0. No siblings, retries or substitutions. No further GPU work.
- E4 R317 F3 COMPLETE, C matched every digit. D1 PASS for the four exposed keys only. Four verified wins, four emitted records and four matching disk rows. The same UID launched at GSU 1 for all four opt-ins; all 20 fallback controls matched the incumbent's natural split. Eight fresh absolute witnesses. D3 planned, prior and fresh splits 3/2/2/2.
- D2 descriptive only: indices 21, 184, 234, 292. Prior S/T µs 5.63035/5.0891, 7.89056/7.23154, 8.22127/6.00371, 232.945/230.111; E4 S/T µs 6.134/5.15008, 7.79869/7.42281, 8.12773/6.00288, 230.621/226.578. All 40 slots accounted for.
- R318: unusually large (d) medians 92464.6224976, 652315.185547, 52481.1248779, 504919.250488 µs respectively. First calls in five separate processes per key, no warm-up or interposer. Not steady state. No cost attribution, speedup, efficacy, application or bitwise claim.
- E4.md and e4-observations.json bind the procedure and results. Read-only ~/pt-data/codex-p13-cli/e4/evidence: 356 files, manifest 3ca483f8946d1b40d5a8f12b8ca43aaf89dcf385056fdf9370277ecad2ca2e7e. Terminal and replay 2f7266537323455e93778fade039f271121f77fef35445273735f00b36b8b69f identical on Python 3.10/3.11/3.12. Final masked suites: 209 passed (3.12), 90 passed (3.10). Rechecked 32 private build-provenance files and the sealed evidence before removing only our temporary build/snapshot copies. Pool evidence rechecked after cleanup.
- Final audit: polymorphic-tensile/orchestration/finalize-history.sh codex-p13-cli (read-only, 16:18:16 PST) printed:
  pt/codex-p13-cli tip=3652cb3cb60 contains_old_base=no host_hits_in_history=0
  The script prints the session label; actual branch pt/p13-cli. git merge-base --is-ancestor origin/polymorphic-tensile HEAD passed (e08c461685e). No rewrite or force push.

Next:
- No Track C work remains. Review-13 checks the final status-only tail over 3652cb3cb60; steering owns the closing product merge and CONTRACT update.

Blockers:
- None.

Last-updated: 2026-12-18T16:18:49-08:00

Summary:
Prior selection: incumbents never measured by this project; overlap with Formocast's upstream fit data is unknown.
E3 and E3R met separate paired-error predicates (195 and 141 pairs); no pooled verdict.
E4 R317: stock delivery PASS on four exposed keys only. 4/4 applied, 20/20 fallback. R318 disclosed.
DONE. History clean. Review-13: final pt/p13-cli tip is a STATUS-only tail over 3652cb3cb60.
