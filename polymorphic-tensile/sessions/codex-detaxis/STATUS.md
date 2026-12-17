Phase: BENCH

Done: T0–T5 acknowledged. D7 (618a3e10325) and D9 (286ee3b3583) verified by review-8 R10 #19 and R11 #20. R9 #17 fixed. D10 CPU forecasts reproduced exactly, D11 transport pinned; 20 tests passed.

Next: Add the T5 scoped pattern and handoff. After both D10 grants, run the 16 accepted E1g cases, publish raw before scoring and seek reviewer verification.

Blockers: No timing permission yet. CPU work continues.

Last-updated: 2026-12-17T07:08:29-08:00

Summary:
D11 requests freeze then acquisition on D10 e0185f5936cde3a022deb5325022e218e4f48326, all 16 D5 keys, bare GPU 2.
Both E1g/OFF and E1g/USO1 are 0% throughout: stock = ext = zero, descriptive only.
D9 verified: E1g columns 16/16 exact, rows 16/16 differed; USO1 both. 0/64 protected breaks.
D7 verified: 0/136 protected breaks. T5 pattern will exclude NN; never deploy flips.
