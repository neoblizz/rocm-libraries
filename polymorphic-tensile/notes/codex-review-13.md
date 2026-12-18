# Phase 12 independent review · December 18, 2026

Paths relative to `polymorphic-tensile/`. This is a review, not a new
price, forecast, experiment or recommendation to dispatch a different kernel.

## R1 — fix the P2 precision denominator before registration

**Verified.** `python3 -B tools/review11_score.py 972265e34ed --signs`
replays `graph/eval11/*-{release.json,labels.jsonl}` (L3–L14 scored static
panels; see `notes/codex-review-12.md:R100`). Across 3,402 removals,
3,279 resolved, 448 resolved gains. Fp/F0 called 144 gains: 73 wins,
56 losses and **15 unresolved**. Net hits vs always slower is +17 on
resolved rows. The S33 precision target comes from 73/144 = .50694,
not 73/129 = .56589. Recall is 73/448 = .16295.

**Correction sent to evaluation and steering.** `dd1310222d1:notes/codex-eval12.md:E1`
puts the primary on resolved removals and mentions all-call precision
as an additional report. Explicitly gate precision on **all** calls,
including unresolved, separately from resolved-only paired hits. Passing
the rounded .16 recall threshold alone need not beat exact historical
recall. Report both. This is a benchmark, not a matched comparison to
the old mix or old clock (`1a9376c4227:notes/codex-model12.md:M0` uses
Fp8 for fp8 GA3). Specify zero handling: `tools/eval10/score.py:audit_method`
counts a strict positive product. Under that rule clipping negatives to
zero can only lose or tie sign hits. Binary gain vs non-gain is a different
estimand. No new labels consulted.
