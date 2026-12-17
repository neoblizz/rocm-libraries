Phase: BENCH

Done: T0–T5 acknowledged. D7 (618a3e10325) and D9 (286ee3b3583) verified by review-8 R10 #19 and R11 #20. R9 #17 fixed. D10 CPU prices, D8 estimator and gate binding tested. 20 CPU tests pass.

Next: Request freeze then acquisition on this D10 commit. Add T5 scoped driver pattern and handoff. Publish timing raw before score. Repeat all evidence checks.

Blockers: No timing permission yet. CPU work continues.

Last-updated: 2026-12-17T07:04:44-08:00

Summary:
D10 request freeze then acquisition on this commit, all 16 accepted D5 keys, bare GPU 2. No timing yet.
Both E1g/OFF and E1g/USO1 are 0% throughout: stock = ext = zero, descriptive only.
D9 verified: E1g columns 16/16 exact, rows 16/16 differed; USO1 both. 0/64 protected breaks.
D7 verified: 0/136 protected breaks. T5 pattern will exclude NN; never deploy flips.
