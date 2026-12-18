Phase: BENCH

Done: S1/S2/S4/S5/S7/S9 accepted. Round 1 complete (1d85937ff19). S7 registered at c69c937604a. S9 adapter 948a98dee79 passed 366 C and 76 synthetic controls. Both held forecasts and ptq registry together in this commit.

Next: eval10 verifies on origin and publishes release before timing. Builder replays raw pairs and scores S7 after release. No builder device work.

Blockers: None. No labels or timings at freeze.

Last-updated: 2026-12-17T17:24:07-08:00

Summary:
Joint E+F freeze in THIS commit; eval10 verify and issue receipt. No forecast left open.
Adapter 948a98dee79 incl conditional.py/.cpp. §9: E fc36e58af93f…, F bdd9ae3ff182… .
E 506, F 132 (131 strict stock, 1 conditional). S7 primary, key secondary unchanged.
Builder scoring next, no timings or labels consumed. Pool belongs to eval10.
