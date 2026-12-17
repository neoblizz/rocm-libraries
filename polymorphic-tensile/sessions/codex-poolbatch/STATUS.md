Phase: BENCH

Done: Both batch repetitions, first baseline and separate exact holdout ledgered. Four offline tests, lint, and offline replay audit passed. First history check clean at ae7fba43743.

Next: Finish second baseline, report paired results, finalize history.

Blockers: None. No steering file present.

Last-updated: 2026-12-17T10:07:18-08:00

Summary:
Held-out replay exact: 171 rows, 684/684 (678 pass, 4 FAIL, 2 skip).
First comparison: 4582 -> 32364 rows/h, GPU 5.81% -> 1.71%.
Repeat batch: 32224 rows/h, GPU 2.06%.
Broad panel flips only on unprotected checks, including with wave-1 worker.
