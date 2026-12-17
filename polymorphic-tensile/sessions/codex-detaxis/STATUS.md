Phase: BENCH

Done: T0–T4 acknowledged. D6 raw a1e5b0495dd before D7 scoring at 618a3e10325. D5 panel approved 14:54:00 UTC; D8 publishes 16 raw receipts before decode and specifies timing analysis. 14 CPU tests pass. Review-8 R9 #18 verified both registrations.

Next: Fix R9 #17 offline, replay D7, then decode D8. Register same-kernel forecasts, get grants, time and score. Update handoff note and graph on this branch (no patch change).

Blockers: None for replay. Timing needs separate freeze and acquisition grants.

Last-updated: 2026-12-17T06:57:13-08:00

Summary:
D7: 34 bodies, 94 arms, zero violations in 136 protected checks; 17/26 paired flips move the failure.
Unprotected broke on 23/26 M and 18/26 N. NN thin and non-discriminating; no product flip.
D8: T4 column gates on driver a1e5b0495dd, 6+6+4 receipts. No decode yet. GPU 2 released.
R9 #17 reproduced synthetically, zero conflicts in 76 shared D3 digest groups. No timings.
