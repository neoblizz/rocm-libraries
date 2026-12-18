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
- Completed 264 primaries at 16:56:31 PST, then 92 replicas by 17:03:05. Replayed 356/356 receipts, all 31 timed postchecks empty and logged. R10: wall spans exceeded monotonic lock spans in 9/31 chunks; no utilization inference.
- Reproduced the frozen release, scores and measured record; 18 targeted tests passed. Primary difference −.000378, paired 95% [−.002091, +.001807], fails. 12/22 signs, rho .124, 0/55 resolved gains; no S9.4 candidates. Of 21 losses, 15 within between-run floor, 18 within combined floor after the proposed edit.
- Track 2 at 348a018da33: CPU-only ISA 12.6.0 with borrowed capabilities plus mock host solve; refuse unsupported schedule, partial K, unequal masks, batch drivers, missing column clamp or reducer guarantees. No target pricing. Both tracks ledgered. Smoke 769 passed (31 suites).
- S8 acknowledged: original primary and CPU refusals accepted. Independently inverted 1,931 mirrored ratios and floors (max error 1.1e-15); 620 raw logs, 93 snapshots match. CPU closure, census, prices, 14 TDM cases, C++ and Python replay pass. Added separate confirmation contract for the original 264; no change to the primary.
- Repeat running from 05c5da2f929 under the original release. WGM: 1,104 eligible keys, 264 fresh distinct bodies, 39 strata, 89 hash replicas. WGM 8 to 1 changes byte 8 only. The probe requires identical D on all fills. Four offline protocol tests passed. No WGM device results yet.
- S8: 192/264 fixed-label repeats sealed in 16 batches. WGM forecast 5549aed7a84 is on origin, still no timings. Both follow-up scorers and the packet-release builder are in place. 24 focused tests pass. Results tables and pre-timing WGM design in notes.
- S8 confirmation completed 17:33:25 PST (264/264, 22 logged chunks, no holder exceptions). All 264 raw and 66 snapshot hashes match. First clear 26, first-only S9.3 22, released 22, full 23 (one more loss), both clear same sign 14. Zero gains out of 55. Ledger, edit and replay match. WGM untimed 48/264 admitted; no timing. Native forecasts and tests replay. Verified three-commit handoff on integrated base.
- S8 at 29175e025ed: repeat scores and handoff pushed. WGM gates finished 17:39:47 PST. All 264 natural and edited packets verified, only byte 8 differs. All 1,056 fill pairs and 51 snapshots matched. 17 clean chunks, no WGM timings. Sealed the 264 primary + 89 replica packet jobs, forecasts and primary rule. Both draws, closure and 14 TDM checks reproduced.
- WGM release f4bd05ae473 pushed by 17:40:14 PST before timing. Preflight 0/353. Starting ordered batches under gpu-lock.
- WGM first timed launch 17:40:31 PST; 96/264 primaries sealed and replayed under S8. Confirmation cross-check matches all 1,428 comparisons. Local-only pt/handoff-origami-serial-l2 contains three verified product patches at 7bf266b35c7.
- WGM all-primary barrier 18:01:57 PST. Replayed 264/264, 22 logged postchecks, matched 264 raw transcript and 66 snapshot hashes. 28,512 checked event slots before replicas. No partial scoring.

Next
- Finish 89 hash replicas. Verify and score the full WGM release by 19:45. Complete notes, handoff, smoke and history checks by 21:30.

Blockers
- None identified.

Last-updated: 2026-12-17T18:01:59-08:00

Summary:
Released 9c353c5bb32; 264 primaries + 92 replicas passed (S1/S2/R4/R10).
No primary win: .014692 vs .015069 zero, 95% gap includes 0. No S9.4 edit.
15/21 proposed recoveries inside between-run floor; not two-axis qualification.
S8 repeat 22→23, 14 clear twice. WGM 264 primaries done, replicas next.
