Phase: BENCH

Done:
- Merged base cc9208a86bb without rewriting the freeze. Checked the phase 8 brief, working practices and wave-1 ledger: 1,458 valid rows but only 803 distinct UIDs.
- Found 162 gfx1201 YAMLs / 13,928 SolutionIndex entries. The 12 GridBased f16/bf16 tables use positional YAML, not the wave-1 parser's dictionary form. Float destinations cover all layouts; native 16-bit destinations cover TN/TT.
- Acknowledged ORCHESTRATOR.md 10:12:34: exclude SUM outside 0/1 and non-single splits, require packet and runtime identity, count actual UIDs. Use targeted tests, not the smoke wrapper.
- Registered 1,300 distinct UIDs and symbols, 823 joint strata. CPU regeneration matched; four targeted tests passed. Built the local detaxis gate against the shared baseline.
- Freeze 6c9f4bd0b13 preceded every launch. First 3 attempts failed the empty-stderr guard. Logged as invalid permanently. The diagnostic exactly matches tools/splitx/protocol.py:WARNING. Registered termination.json for the untouched suffix; targeted tests 5/5. No packet or bitwise changes.
- Acknowledged S1 steering (10:17): driver.json records the 95% active f32 prediction before launching the suffix, and score.py splits precision x starts. No vacuous axes sampled.
- CPU replay reproduced the frame, both freezes and three invalid receipts. Scorer tests 6/6, including driver threshold, mapping direction and refusal denominators. Documented protocol in notes/codex-gfx1201-axis.md.

Next:
- Continue at g0003 under gpu-lock. No kernel substitutions, retries or timing.

Blockers:
- The 10:14:42 preflight stopped before g0003: dxg open, no launches. Doing CPU work while the shared resource is in use. WSL SMI unavailable; no counters.

Last-updated: 2026-12-17T10:21:32-08:00

Summary:
3/1,300 attempted, 3 invalid due to strict stderr, 0 scored so far.
S1 forecast recorded for 391 unlaunched active f32 cases before refusals.
No vacuous axes. Frozen packet and bitwise conditions unchanged; no retries.
Busy check stopped the next batch pre-launch. CPU scoring checks passed.
