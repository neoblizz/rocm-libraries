Phase: BENCH
Done: S1–1.3, S2–2.1, S3–3.1, S4/D5, S5–5.2 and review-10 R12/R16/R19 ACK. Base merge 5004fbdc0ae pushed intact after 685 smoke passes. Fetch + FF only.
Next: Run synthetic GA3 stages on 883 exposed A/B/C bodies via ptq/ptpool. Stop probes by 17:30 PST; finish before 18:30.
Blockers: None. Interim history check: pt/codex-busyrate9 tip=27118cb7352 contains_old_base=no host_hits_in_history=0. Rerun at end.
Last-updated: 2026-12-17T14:08:30-08:00

Summary:
C FAILED (F2-F0 −.02665 [−.07078,+.00617]); GA3 F1 negative. Do not pool with D.
D confirms GA2 magnitude ONLY: F2-F0 −.11942 [−.19160,−.02926]; 186/186 strict at ad88035f208.
F0 .29953 F1 .29337 F2 .18011. 5/186 within floor, both predicted wins lost, WGM 0/77. No enablement.
S5.2 ACK: no rebase. R26 probe frozen acdebaeafffb; GA3 calibration only, E embargoed.
