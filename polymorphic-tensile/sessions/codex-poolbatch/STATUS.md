Phase: WRITEUP

Done: All five runs ledgered. Worker, graph record, tests and notes complete. Four offline tests, lint, wave-1 archive and offline replay audit passed. Pool locks released.

Next: Final history check and push completion status.

Blockers: None. No steering file present.

Last-updated: 2026-12-17T10:09:52-08:00

Summary:
Held-out replay exact: 171 rows, 684/684 (678 pass, 4 FAIL, 2 skip).
Two repeats each: 4645 -> 32294 sampled rows/h (6.95x).
Mean GPU use fell 5.87% -> 1.88%; no utilization win.
Broad panel flips only on unprotected checks, including with wave-1 worker.
