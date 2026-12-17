Phase: WRITEUP

Done:
- Merged base cc9208a86bb without rewriting the freeze. Checked the phase 8 brief, working practices and wave-1 ledger: 1,458 valid rows but only 803 distinct UIDs.
- Found 162 gfx1201 YAMLs / 13,928 SolutionIndex entries. The 12 GridBased f16/bf16 tables use positional YAML, not the wave-1 parser's dictionary form. Float destinations cover all layouts; native 16-bit destinations cover TN/TT.
- Acknowledged ORCHESTRATOR.md 10:12:34: exclude SUM outside 0/1 and non-single splits, require packet and runtime identity, count actual UIDs. Use targeted tests, not the smoke wrapper.
- Registered 1,300 distinct UIDs and symbols, 823 joint strata. CPU regeneration matched; four targeted tests passed. Built the local detaxis gate against the shared baseline.
- Freeze 6c9f4bd0b13 preceded every launch. First 3 attempts failed the empty-stderr guard. Logged as invalid permanently. The diagnostic exactly matches tools/splitx/protocol.py:WARNING. Registered termination.json for the untouched suffix; targeted tests 5/5. No packet or bitwise changes.
- Acknowledged S1 steering (10:17): driver.json records the 95% active f32 prediction before launching the suffix, and score.py splits precision x starts. No vacuous axes sampled.
- CPU replay reproduced the frame, both freezes and three invalid receipts. Scorer tests 6/6, including driver threshold, mapping direction and refusal denominators. Documented protocol in notes/codex-gfx1201-axis.md.
- Device released at 10:23. First valid results 10:23:55: g0003–g0026 all 24 identity-checked, 35/35 protected axes, 21/24 exact, 24/24 USO1 both. ptq and raw-log audit agree. Direct CPU suites 22/22 and graph-core checks passed.
- Through g0399: 397 valid UIDs and symbols, 537/537 protected axes, 346 exact sets, USO1 both 397/397. S1 interim 141/141. Scorer now supports offline probe replay from accepted receipts. Graph references checked, 12 nodes and 13 edges.
- Through g0599: 597 bitwise receipts, 816/816 protected, 512/597 exact, 597/597 USO1 both. g0592–g0599 passed the locked preflight and receipts but returned busy on postflight at 10:35:29. Stopped, audited all 600, recorded both outcomes with ptq. Device clear at 10:35:41. No retries.
- Acknowledged S2 after g0767. The 392 vs 391 difference is g0001, exposed at 10:13:19.561286 PST, invalid under the original rule. At 600 all 85 extra matches were at-risk driver ties: 60 bf16, 25 f16, 0 f32. Added postflight sensitivity, seven targeted tests passed.
- Acknowledged S2 timestamp correction to 10:38:36 PST. Paused after g0847, verified the 5ec8ac6967c cross-arch registration and chained exposure/tie checks. g0263 straddled 10:28:36; use launch time, not exit, for conservative unexposed counts.
- Finished all 1,300 at 10:49:11. Published receipts, joint strata, summary and ptq report. CPU replay verified all 1,297 valid UIDs/symbols, 2,594 unit-reference hashes, all 823 strata and 11 prefix hashes. Both f32 scopes: 391/391 driver breaks, including 294/294 unlaunched at steering freeze. All 163 exact misses were driver ties. No protected or USO1 failure.

- Evidence at 16ab2d79d9c. Wrote notes/codex-gfx1201-axis.md and graph/edits/codex-gfx1201-axis-uso1.json. Verified graph totals, evidence hashes, link targets, source frame, offline and original log replay, 24 direct tests, graph-core checks and git diff --check. pre-commit unavailable.

Next:
- Check final branch history and mark done. Notes and graph complete; no more GPU work.

Blockers:
- None. The 10:14:42 shared-device stop occurred before g0003. Kept the idle guard; WSL SMI unavailable, no counters.

Last-updated: 2026-12-17T10:53:46-08:00

Summary:
1,300/1,300 attempted: 1,297 valid UIDs, 3 invalid. 2,168.7 gated/hour gross.
1,833/1,833 protected axes, 1,134/1,297 exact, 1,297/1,297 USO1 both.
Active driver breaks: f32 391/391, f16 140/184, bf16 67/186.
All 163 misses were extra matches. No timing, substitutions or retries.
