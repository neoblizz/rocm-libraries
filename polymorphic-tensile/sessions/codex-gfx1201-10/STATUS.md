Phase: BENCH

Done
- Reviewed S9, prior harnesses, branch guidance and handoffs. Base smoke: 751 tests, 0 failed.
- Screened 96,096 keys; registered 264 distinct bodies, 92 deterministic replicas.
- Built opt-in gfx1201 L2 + max(MALL, DRAM) at 43941be1dd5. C++ 14 tests/140 assertions, Python 3 tests passed.
- CPU A/B verified 12 packed transfers. Forecast d19955a9e48 pushed before the untimed gates. All 264 untimed transcripts replayed, 18 chunks.
- S1: one composition, one primary (strict/on active 240, paired median-error gap vs zero, 10k draws, upper <0). 356 ordered packet/forecast jobs, including replicas after all primaries.
- R4 / S2: 3 final holder exceptions (1/2/2) admitted only as untimed identities after ledger + transcript review. Two pilot preflights stopped before launch. Timed resume and score require a clean postcheck, ledger and replay for every chunk; 7 negative/positive restart tests pass.

Next
- Push the release, then locked ABBA. In parallel: CPU-only ISA closure with borrowed 12.5.0 caps. Do not infer support from emitted source.

Blockers
- None identified.

Last-updated: 2026-12-17T16:36:35-08:00

Summary:
Release SHA-256 d0ac946c7dd3c35622324582206e5cc52ab0354bff68f57889a1ca53b7ae3e6e.
264/264 pilots, 356 ordered packet/forecast jobs. No timing yet.
143 nonzero strict/on forecasts (55 gains), stock and old traffic flat.
S1/S2/R4: postcheck required on restart AND scoring. No open dependency.
