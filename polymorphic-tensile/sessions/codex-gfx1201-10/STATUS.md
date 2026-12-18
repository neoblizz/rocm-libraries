Phase: BENCH

Done
- Reviewed S9, prior harnesses, branch guidance and handoffs. Base smoke: 751 tests, 0 failed.
- Screened 96,096 keys; registered 264 distinct bodies, 92 deterministic replicas.
- Built opt-in gfx1201 L2 + max(MALL, DRAM) at 43941be1dd5. C++ 14 tests/140 assertions, Python 3 tests passed.
- CPU A/B verified 12 packed transfers. Forecast d19955a9e48 pushed before the untimed gates. All 264 untimed transcripts replayed, 18 chunks.
- S1: one composition, one primary (strict/on active 240, paired median-error gap vs zero, 10k draws, upper <0). 356 ordered packet/forecast jobs, including replicas after all primaries.
- R4 / S2: 3 final holder exceptions (1/2/2) admitted only as untimed identities after ledger + transcript review. Two pilot preflights stopped before launch. Timed resume and score require a clean postcheck, ledger and replay for every chunk; 7 negative/positive restart tests pass.
- Release 9c353c5bb32 pushed 16:36:45 PST, timing started 16:37. First 120 sealed and independently re-decoded. 16 targeted tests passed, including small signs, S9.4, abstention, bootstrap and ISA windows.
- CPU-only: emitted grouped and fp64, two scheduler-4 rejections. Current host built with device generation OFF. Found partial-K and batch-driver mismatches; do not transfer these paths.
- R10 acknowledged. The worker sealed r216..r223 and stopped on the steering change. Replayed 224 sealed primaries across 19 logged chunks. Report lock_s as monotonic only, not wall time or GPU utilization; document clock divergence.

Next
- Resume at r224 in run356.log under the same release. Finish 264 primaries, then 92 replicas, score once. Finish host solve-path assertions, ISA report, tests, graph edits and smoke.

Blockers
- None identified.

Last-updated: 2026-12-17T16:54:23-08:00

Summary:
Release SHA-256 d0ac946c7dd3c35622324582206e5cc52ab0354bff68f57889a1ca53b7ae3e6e.
264/264 pilots; 224/264 primaries sealed, 92 replicas after barrier.
143 nonzero strict/on forecasts (55 gains), stock and old traffic flat.
S1/S2/R4: postcheck required on restart AND scoring. R10: keep clocks separate.
