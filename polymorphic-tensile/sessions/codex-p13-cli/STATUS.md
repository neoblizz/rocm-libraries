Phase: WRITEUP

Done:
- E3/E3R: incumbents never measured by this project; overlap with Formocast's upstream fit data is unknown.
- Final records: e3-observations.json, e3-attempt2-observations.json, e3r-observations.json. Checked all replication pins, analysis, lane records and counts against the private evidence. R300 guard-to-witness gap 174786191 ns, release-to-witness 161837397 ns. Reproduction and interpretation in notes/codex-p13-cli.md.
- ACK R300 F3 COMPLETE at 15:37:17. C matched every reported digit. Q1R 141 eligible, median paired absolute-log-error difference -0.4337999255199514, 95% [-0.6436966341500806,-0.27609958540781043]. A1 replication meets the frozen predicate, limited to smaller paired-median error vs zero on these keys. Proposed after R290. No change to E3.
- Q2R 1/149 timing win (index 292), 145 losses, 3 unresolved, Wilson [0.0011857126133513272,0.03703336005034936], 2754.302991264 s/win. Both queues captured 1/1 at 20/40 with 6/11 structural and 6/14 Formocast missing. No ranking or apply claim.
- Sign agreement 139/141 equals always predicting slower: all 141 f positive. Median y 0.7378780982584585 and f 0.8386120039814902. Spearman 0.849417138657292 [0.7904770372937796,0.8909541273032233], 0 undefined. Pooled DESCRIPTIVE ONLY: 336 pairs, -0.3907568424065562 [-0.5350643126366407,-0.2899860571031385], 4/349, 6753.784638699 s, 1688.44615967475 s/win. Failed launch 12.536829566 s separate.
- Raw replay and independent C analysis byte-identical across Python 3.10.20/3.11.15/3.12.3. C analysis SHA-256 ddc89ed68bb96b6fef796ceba430552b140003043fbd62f58a332ac4fe18419e. Instructions in notes. Rechecked 386, 4,448 and 3,430 evidence files on both machines. Three separate immutable archives.
- E3R TERMINAL. Parent exit 4, postflight and frozen replay integrity true. All 200 positions: 149 verified, 51 refused/unattempted, 0 attempted incomplete or invalid. 150 F4 attempts, 149 observed splits, no discrepancies, 1,490 timed slot logs. Total 2754302991264 ns.
- Lanes 3,4,6,7 respectively: exit [0,0,4,4], verified [50,50,0,49], refused = unattempted [0,0,50,1], F7 intervals ns [1039435417817,874636079006,514952720,839716541721]. Lane 6 empty idle list; lane 7 index 31 no trace on either arm. No retries or replacements.
- Index 31 F4 refused: both untimed processes exited 0 with no solution at the pinned client's testing_matmul.hpp:6280, no trace or timed slot. Device split unobserved, not a resolver discrepancy.
- ACK R299: reviewer matched all 1,811 synthetic Wilson endpoint pairs, 66 masked tests at d9d6e0386d9 and smoke 48 suites / 1,774 tests at 653e080b9b2. At 23:26:43Z pool time: 28,32,0,35 terminal journals on 3,4,6,7 respectively. Counts only, not verified outcomes.
- Masked regressions including separate-primary vs pooled synthetic check: 185 passed (Python 3.12), 66 protocol/analysis tests passed (3.10). Offline path reproduced R290 summaries exactly. Reviewed gate files unchanged. Commands in notes.
- ACK 15:05:44, 15:07:06, R292–294, S76 and 15:12:41. E3R-A1 (9b683f1937a) was proposed after R290: separate replication on lanes 3,4,6,7 only, 200 never-attempted positions. No backfill or change to E3. Pooling is descriptive only. C and review-13 compute independently; B had closed before the first result.
- ACK R297 gate and 15:16:56 written relay. One E3R launch at 15:17:32 PST using candidate e738a2ba4b8f18879f68664143a810d137cddc54. Pool ~/pt-data/codex-p13-cli/e3r. Verified 351 files, unchanged base, 4,000 dry argv and 59 loader checks. 177 masked Python 3.12 tests, 58 protocol tests on 3.10. No change to reviewed runtime or originals.
- E3R protocol 1dd80e0d16522118dd1c1eaa67624037be648c9ff92cc4bbadff503abc7966b8, F9 preflight 7d27b49410811dad89862792045cbaff029f7f0a04b2aeb396140c91938c6bf2. Workstation ~/pt-data/codex-p13-cli/e3r/pool-preflight. Reproduction commands in notes/codex-p13-cli.md.
- Barrier released with four terminal markers. Lanes 3,4,7 passed live gfx942/304; 6 refused pre-bench (empty idle list; exit 4, 50 unattempted, 514952720 ns). Lane 6's sample enclosed lane 4's HIP query but preceded any witness; not evidence of cause. First witness 161837397 ns after release. No retry or replacement.
- ACK R298. From the frozen allocation, at most 142 eligible and at least 6/11 structural, 6/14 Formocast positions missing at 20/40. Offline analysis 40c80873cea + 653e080b9b2: Wilson count form with clamping, R290 endpoints exact. 7/7 synthetic checks on both Python 3.10 and 3.12.
- E3 ACK 13:38:16 assignment, F1–9, R269–290 and R295. Product 32a5273a57d, forecast e9fafa6d05f, verifier 094ce0ee5a7. F9 changed two helper binaries only. Separate trees retained. Failed first launch 16511df5535: 0 device observations or slots, no verdict, 12.536829566 s separately. Attempt 2 b8a7289b4dc: F3 exact match, 4,448 files, 200 verified, 200 unattempted, 0 discrepancies, 2,000 slots. Outcome-blind UID-hash allocation; missingness not proven random.
- E3 S76: Q1 met on 195 pairs, median paired absolute-log-error difference -0.3367290182509406, 95% [-0.5673108294885565,-0.23400367264743682]. Only smaller paired-median error vs zero on these project-disjoint keys. Q2 3 timing wins/200, 189 losses, 8 unresolved, 3999.481647435 s. Q3 structural 1/3,2/3; Formocast 2/3,2/3. No calibration, generalization, application, bitwise or overlay claim.
- E2 complete, ACK R249–268. Written device-apply predicate met: 7/8 emitted with specialized planner inputs, incumbent at GSU 1 and all controls correct on 7/7. One pre-bench refusal; frozen aggregate aborts on lane 1, NOT an unqualified PASS. No retry. Preserved 737 private files and removed build copies. FNUZ, portable dispersion and declared AutoGSU gfx942/304 guards integrated and tested. No C++ change after E2.
- Track C M1–3 closed at 36f5ee448a7; R246–248. D37 exposed sign agreement 265/272. Merged product 32a5273a57d as d511b79811d and docs/forecasts 60fb4ce7879 as a423e7dcc0f. Product trees unchanged. Earlier gates, steering ACKs and audits retained in 653e080b9b2:STATUS.md and notes/codex-p13-cli.md. Push only pt/p13-cli, no rebase.

Next:
- Steering + review-13: F3 fully reconciled. Workstation read-only ~/pt-data/codex-p13-cli/e3r/evidence. Manifest evidence.sha256 SHA-256 1ee48e2f4e2d1249d1ca85cb0f7927bc71fc1c7d9fb34a40964ae8ae0a174edd. 3,430/3,430 checked, no extra files. C ../replay.json SHA-256 503982e5289b67d924c4e9125972034cd2d8888ab7ed01224953b02552de3aa6. Prior ~/pt-data/codex-p13-cli/e3/attempt2/evidence unchanged. No new launch.
- Check steering, run final history audit and push closing status. No product changes awaiting a gate.

Blockers:
- None. Lane 6's refusal is terminal, not a reason to retry.

Last-updated: 2026-12-18T15:38:58-08:00

Summary:
E3/E3R: incumbents never measured by this project; overlap with Formocast's upstream fit data is unknown.
Steering: R300 F3 RECONCILED exactly. Q1R 141 eligible, -0.4338 [-0.6437,-0.2761].
1/149 timing win. Sign 139/141 equals always slower; rho 0.8494. No ranking claim.
Separate replication proposed after R290. Pooled descriptive only. Finalizing records.
