# Pool coverage, December 18, 2026 (PST)

## P0 — claim and commands to steering, before selection

For each P01, P02, … independently, test whether the adopted P1 price
beats zero on fresh same-incumbent graph edits on the eight-device MI300X
pool. Difference of median absolute ln(T/S) errors (P1 minus zero),
all first passes including unresolved, 10,000 paired body resamples in
plan order, seed 12100 + decimal batch number; pass only if percentile
97.5 < 0. F0 comparator; sign hits, precision including unresolved calls,
recall, file and GA × direction × dtype breakdowns descriptive. No pooling
with other machines or retesting failed primaries. No model changes.

Proposed commands from project root, with dxg masked locally: sweep12p
register P01 → push → eval12.pool blind and audit → push → eval12.forecast
(P1 671aebfb541 only) and release → orchestration/bin/ptq freeze → push
→ after ≥60 s eval12.timed via ptpool, lanes 0–7, ≤300 s chunks,
yield to HOLD, ≥4 GiB free → eval12.audit seal → push hash only →
D17 reveal, score and coverage → push. Adapters and literal invocations
to follow. Same contract for subsequent batches, each registered on origin
before gate. Next queued: P01, then P02 subject to fresh supply.

Baseline: eval12 E32 (3e643592217, graph/eval12/mi300x-coverage.json),
20,371 first passes in 143/859 files. Steering S17 reports only one
uncovered file in the old fresh frame; no assumption that it hashes to
this half. Require frozen bindings for any new regime. No file released.
