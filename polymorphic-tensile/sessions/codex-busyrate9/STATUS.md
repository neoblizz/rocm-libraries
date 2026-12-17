Phase: WRITEUP
Done: S1–1.3, S2–2.1, S3–3.1, S4/D5, S5–5.2 and review-10 R12/R16/R19/R23 ACK. Clarified only F stores D. Preserved refusal. Base merge 5004fbdc0ae intact; FF only.
Next: R30 plausibility on exposed A/B/C only; tests, smoke and final history audit. No further probes planned.
Blockers: None. Interim history check: pt/codex-busyrate9 tip=27118cb7352 contains_old_base=no host_hits_in_history=0. Rerun at end.
Last-updated: 2026-12-17T14:22:21-08:00

Summary:
C FAILED (F2-F0 −.02665 [−.07078,+.00617]); GA3 F1 negative. Do not pool with D.
D confirms GA2 magnitude ONLY: F2-F0 −.11942 [−.19160,−.02926]; 186/186 strict at ad88035f208.
R29: 3,532 synthetic GA3 variants, no timed-slot retries, 17 rejected diagnostics; 22 tests pass.
F1 fixed2/elect4/elect8 median predicted 1.47/3.13/4.89 vs measured 25.65/36.31/64.83 µs. Calibration only; E embargoed.
