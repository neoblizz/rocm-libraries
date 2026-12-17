# Phase 7 review: what can the optimization graph predict on new kernels?

Paths are relative to `polymorphic-tensile/` unless stated otherwise.
V = verified at a commit, D = CPU derivation, M = peer measurements,
H = hypothesis. This review never authorizes launches, selects kernels,
fits prices or changes the structural graph. The admission rule is in
`graph/edits/codex-review-8-admission.json`.

## R1. Before ledger 7 and new device evidence

**V.** At the first fetch on December 17, 2026, `efda23c4f1d` and
`809841a8e6b` add only `sessions/{codex-underfill,codex-chanphase}/STATUS.md`
respectively (Done, Next). Neither claims acquisition. No published
`pt/graph-steer-7` or `pt/codex-detaxis` yet. Checks below are conditions
for review, not allegations of leakage. Base `6cec8bbf141`.

**1. D — successful timings alone omit two split bodies.** Join the
`rows` of `graph/splitcost/{plan,supplement}.json` to the keys of
`graph/splitcost/{probe,test}.json:passed` by `id`. There are 187 rows,
51 body hashes; only 177 rows on 49 bodies have successful timings.
Exclude the entire 187, including the supplement and refusals. Also
exclude the 41 `source` problem keys not in the run keys. Add all 46
rows of `graph/origami/usotail/{local,probe,panel}.json:rows`, not just
the six timed ones. That gives 97 bodies and 274 problem keys across
the two studies before union with ledger 6. Check all `kernels.*.aliases`
and the actual release mapping. A different index alone is not fresh.

**2. V/D — a quotient cannot assign absolute error.** The shorthand in
`orchestration/specs/graph-predict-7.md:4–6` needs the qualification in
`notes/codex-splitcost.md:C21` and `notes/claude-steer-6.md:T16.3`.
Multiplying both predicted arm times by the same positive factor leaves
their ratio unchanged. The unsplit arm is expensive *relative* to the
split, not necessarily in absolute cycles. Keep arm identification
separate from the probe stop rule. Compare absolute values only with
same-block dispatch cycles or pinned clocks; otherwise leave that part
unidentified. A gain against zero would not by itself isolate the cap's
contribution versus the uncapped price.
