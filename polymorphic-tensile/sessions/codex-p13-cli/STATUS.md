Phase: DONE

Done:
- ACK 16:44:23 PST steering and R328/R329. No further device work or runtime changes. Track C through E4 closed at 45c0d2a8cd9 (R319/R320), merged by steering in fc786ab7353 and brought back here as 5e3a3e08b12. E5 is a separate session-only delivery check. Full checkpoint trail in Git and polymorphic-tensile/notes/codex-p13-cli.md.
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

- E5 selection bound (R322 / 0b40ad065cd): exposed keys. Phase 12's E1c timed all 80, and E2's reclassification of those timings (1% floor plus dispersion) calls each a win. E5 checks the delivery path only. No prediction, efficacy, speedup or generalization claim.
- R321–324: 2,720 archived slots, 113 wins by E2 reclassification, 130 losses, 29 unresolved. 81 FNUZ wins minus addition 87. Seeded hash picks 252, 138, 141, 146 (original E1c indices), no replacements. Corrected prereg d2bc92cfd1d. Stock 32a5273a57d one-key restrictions, automatic -1 unchanged, all four rank-1 GSU removals. E5.md and e5-observations.json retain bindings and results.
- R325/R326 gate 0a11034375b, runtime 892de534147. Four dry ranks and four masked stub handoffs, 31 loader contexts, 154 files, 32 command/manifest pairs checked. Masked tests: 245 passed on Python 3.12 including 36 E5; 126 E3–5 tests passed on 3.10 with pure-Python msgpack. Protocol 2ef3b1f1171ecac16b92ae1f4ab826e5a61a56574267aaf4bc7949c2d0fa86cc, preflight 0b253e1ebe6ad0090a5767e1734f94c0b35a26e53a11ab60bbc3a60e10d1fb2a.
- Written relay 16:40:15 PST; one lane 0 launch 16:40:35–16:42:32 PST, December 18, 2026. F5 passed before/after, gfx942, 304 CUs, 750 W. 80 events, first sample then KFD, F7 113284679547 ns. Exit 0. No substitution or retry.
- R328 F3 COMPLETE. C matched every digit. D1 PASS only on the four exposed GA2 FNUZ removals. All 40 logs/receipts, four wins, four correct emitted records and four disk rows. 4/4 applied GSU 1 main only, 20/20 fallbacks retained automatic GSU 2 main + PostGSU2, all 44 outputs checked with unit scales. Eight fresh S/T witnesses with actual initialized index AND UID. 146 shares its symbol with 3218/3219; both witnesses and consumer used 3216. D3 planned, prior and fresh GSU 2 on each key.
- R329 D2 descriptive in order 252, 138, 141, 146: E1c S/T µs 8.80515/7.06031, 8.79598/6.94673, 12.831/11.6366, 8.58462/7.84715. E5 S/T µs 9.19771/7.20983, 9.18435/6.9484, 13.4625/11.7494, 8.90788/7.85462.
- R329 (d) separate first-call medians: 367573.699951, 375190.887451, 374496.704102, 316106.628418 µs. Five fresh processes per key, no warm-up or interposer. Not steady state. No relative timing or cost inference. No non-unit scale or bitwise claim.
- Read-only ~/pt-data/codex-p13-cli/e5/evidence matches all 430 pool files, manifest 46cf80efae77f43d94873e5cdf5ba2f0493836d165df20a31acd507c10028afa. Terminal and replays (3.10/3.11/3.12) 1e10953dd1621be52ab025461b9a045ee1d20b9f6395f91ed82b5a8230bfcbab. Comparison c0332788b25113920f8a8aa253bf6bff6c2956432ef7d98d976953b20d3dd13a. Rechecked all evidence and 29 build-provenance files, removed only our temporary pool build and snapshot, verified sealed tree again.

- Final audit at 16:47:53 PST: polymorphic-tensile/orchestration/finalize-history.sh codex-p13-cli (read-only) printed:
  pt/codex-p13-cli tip=9b6dcb5470b contains_old_base=no host_hits_in_history=0
  Session label printed by script; actual branch pt/p13-cli. git merge-base --is-ancestor origin/polymorphic-tensile HEAD passed (e08c461685e). No rewrite or force push. Product trees match 32a5273a57d, session runtime matches 0a11034375b, and git diff --check fc786ab7353...HEAD passed.

Next:
- Review-13: MERGE OK requested on the final pt/p13-cli DONE tip, STATUS only over 9b6dcb5470b (R328/R329 reconciled). Steering owns the closing merge and CONTRACT entry. No further Track C work.

Blockers:
- None.

Last-updated: 2026-12-18T16:48:07-08:00

Summary:
exposed keys. Phase 12's E1c timed all 80, and E2's reclassification of those timings (1% floor plus dispersion) calls each a win. E5 checks the delivery path only. No prediction, efficacy, speedup or generalization claim.
R328 reconciled exactly. E5 D1 PASS only on four GA2 FNUZ removals. 4/4 opt-ins, 20/20 fallbacks.
146 initialized 3216 on both arms, not the aliases. Unit scales only. R329 first calls disclosed separately.
DONE. Clean audit. Review-13: MERGE OK requested for final pt/p13-cli STATUS-only tail over 9b6dcb5470b.
