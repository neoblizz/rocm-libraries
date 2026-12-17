Phase: BENCH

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

Next:
- New preflight for g0600; report the frozen bitwise counts and sensitivity excluding busy postflight(s).

Blockers:
- None. The 10:14:42 shared-device stop occurred before g0003. Kept the idle guard; WSL SMI unavailable, no counters.

Last-updated: 2026-12-17T10:36:10-08:00

Summary:
600/1,300 attempted: 597 valid UIDs, 3 invalid. Raw-log replay passed.
816/816 protected OFF axes, 512/597 exact sets, 597/597 USO1 both.
S1 interim: active f32 drivers broke 193/193. Not final.
g0592–g0599 busy after dispatch; logged for sensitivity check. No reruns.
