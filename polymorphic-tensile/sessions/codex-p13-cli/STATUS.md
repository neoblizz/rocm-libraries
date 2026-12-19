Phase: BENCH

Done:
- ACK 16:40:15 PST written E5 relay, R325 for 0a11034375b, R326, prereg d2bc92cfd1d and R322 clarification 0b40ad065cd. Issued the sole authorized E5.md command at **16:40:35 PST**, lane 0 in both positions. No sibling, retry or substitution. F3 required before any verdict.
- ACK R325 TIMING GATE OK at 16:39:44 PST for 0a11034375b only. R326: retained 146 with explicit initialized UID and index, no symbol-only inference. 126 more masked 3.10 tests passed with pure-Python msgpack. Checked 1,026 Python blobs against stock Git + preflight, 4/4 offline stub receipts, 29 build-provenance files. See notes/codex-p13-cli.md.
- Candidate 0a11034375bf91f6c464b0ab15969ce56ee66783 (tests and E5.md over runtime 892de534147738f2c1c8b83f7635ed43474f360a). 245 masked Python 3.12 tests pass, including 36 new E5 checks. Frozen protocol 2ef3b1f1171ecac16b92ae1f4ab826e5a61a56574267aaf4bc7949c2d0fa86cc, preflight 0b253e1ebe6ad0090a5767e1734f94c0b35a26e53a11ab60bbc3a60e10d1fb2a. Proof copy read-only. No new product or previously gated runtime file changed.
- ACK R324 and 16:31:29 steering. Kept 146. Exact solution and plan IDs match review. All four untimed S/T pairs now require the actual initialized index AND numeric UID, via e5_init.cpp:GemmInstance::initialize forwarding the original tuned call and logging its result, plus e5_protocol.py:table_entry,witness. Consumer checks both directly. No interposition in ten verifier slots or five descriptive first calls. New witness linked separately; E4's capture untouched.
- Local masked revalidation of 154 preflight files passed. Four full masked dry ranks, four full --logic handoffs to /usr/bin/false fail closed (first slot, strict env), 31 loader contexts, three installed inventories (12 files each). No device probe, benchmark or consumer run. Candidate under test, not launch clearance.
- Local CPU replay of 2,720 E1c listings independently matches R322: 113 wins, 130 losses, 29 unresolved at 1% + dispersion. Exact four original solution blocks, automatic -1 unchanged: masked stock plans all resolve 2→1. The fresh build of the formatted consumer is byte-identical. No device call.
- ACK 16:24:45 and 16:26:50, R321/R322. E5 preregistration gate OK for d2bc92cfd1d (56dc60bf9fea27864711ed91ccb34c9ee17feac221860cfb6dec5a0e9d8fda94), NOT timing clearance. E1c indices 0–271, NOT winning ordinals. 113 wins are the 1% + dispersion reclassification of E1c timings, not the zero-floor signs. R322 confirmed population and four picks, no replacements. Merged integration fc786ab7353 as 5e3a3e08b12; product code unchanged.
- Masked fresh host + client build complete (-j40, six source hashes checked pre/post). Session e5_apply.cpp compiled, never run. Header-only CPU e5_encoding.cpp: independent round trips 1,2 → E4M3 FNUZ 40,48 and E5M2 FNUZ 40,44 hex; no HIP runtime linkage. Unit scales do not test non-unit scale math.
- ACK 16:23:20 steering. E5 session-only preparation authorized. No freeze until steering pushes the preregistration. No GPU before review-13 timing gate and separate written relay. R320 audited 45c0d2a8cd9 is the E4 merge tip. E5 gets a separate merge.
- E5: exposed keys: phase 12's E1c measured all 80 and called each a timing-rule win; E5 checks the delivery path only. No prediction, efficacy, speedup or generalization claim.
- SHA-256 of ASCII E5:13005:<decimal index> on E2 refused minus addition 87, ascending: 252, 138, 141, 146. Installed indices 153, 152, 205, 3216. Prior S/T 2/1 stages, main grid ratios all 2. No substitution.
- ACK R319/R320 MERGE OK. The audited DONE tip through E4 is 45c0d2a8cd9. ACK steering 16:19:04: reopened for the E5 feasibility answer only. No draw, preparation, build, pool contact, probe or launch.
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
- Await terminal of this sole lane-0 invocation. Seal raw evidence, verify both machines and send F3 pins. No relaunch, including after a failure.

Blockers:
- None.

Last-updated: 2026-12-18T16:40:50-08:00

Summary:
exposed keys: phase 12's E1c measured all 80 and called each a timing-rule win; E5 checks the delivery path only. No prediction, efficacy, speedup or generalization claim.
ACK written relay 16:40:15. R325 0a11034375b. One launch 16:40:35 PST lane 0.
Protocol 2ef3b1f1171e, preflight 0b253e1ebe6a. Serial 252,138,141,146. No retries.
Sealing for independent F3 at terminal. No verdict yet.
