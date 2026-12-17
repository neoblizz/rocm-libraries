Phase: BENCH

Done: Frozen replay, batched client, first pair measured and ledgered. Worker is orchestration/libsample/libsample_batch.py. Unchanged worker also flips unprotected checks: norm_dist reseeds.

Next: Independent exact subset, repeat throughput, tests and notes.

Blockers: None. No steering file present.

Last-updated: 2026-12-17T10:04:41-08:00

Summary:
Matched 256-row panel: 4582 -> 32364 rows/h, 7.06x.
Mean GPU use fell 5.81% -> 1.71%, not a utilization win.
Baseline 965/988 vs batch 963/988 wave-1 checks; all status and identities match.
Independent 171-row exact replay frozen; no GEMM timing or tuning.
