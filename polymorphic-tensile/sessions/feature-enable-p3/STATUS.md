# feature-enable-p3 STATUS

Phase: BENCH

## Done
- ORCHESTRATOR.md acknowledged through 2026-12-16T05:20:55: cell 38 audit (04:12, followed), guard rounds 13-14 (04:31/04:35/04:40, done: 0/32 + 0/13), bindings reproducer (04:57, in progress), forecast notes (05:11: frozen predictions kept unchanged; generated-occupancy and c_fix byte-width corrections will be labelled post-data), four-arm check (05:18, to run at HEAD), fingerprint preflight (05:20: found independently, fixed in ae797c5b554; fingerprint re-run).
- Task 4 (cell 38) [V CPU + M GPU]: root cause = classic (DTV) swizzle MI factor missing in GSUOff.graIncrements and StreamK._preShuffleRows (fix 7b38f497b2a). MI300X K sweep, scoped builds: pre-fix sk3/sk4/sk4_ws FAIL --verify_strict at K=512/1024/65536, pass at K=256 (one DepthU step); post-fix all four arms pass at every K (norm_error equal to the incumbent's).
- Task 5 (guard) [V CPU]: driver requires the real bench schema (one header/row/listing, kernel symbol, requested problem, Gflops vs us, norm limit, failure text) and a contradiction-free launch summary; reducer requires summary_ok. codex_review_fe2.py at 648a11ba8f9: 0/32 and --framing 0/13 unsafe enables (were 17/32, 13/13); positive kept. tools/test_fe_guard.py (real MI300X fixtures): 6 tests pass.
- Task 1 [V code + M]: Hybrid+WQS ran StaticGrid because the per-call API mode defaults to OFF (ContractionSolution.cpp:6287-6291). Edit = WorkAssignment DynamicWorkQueue (+WQS=1). On MI300X cells 11/38 the launch summary shows EffectiveWorkAssignment=DynamicWorkQueue, isDynamic=yes, numQueues(NUM_XCD)=8, launched symbol = listed WADWQ_WQS1 kernel.
- Frozen predictions committed before any timing (445f17d9415): data/feature_enable_p3_frozen_gfx{942,950}.csv, data/feature_enable_p3_fingerprint_pred.csv.
- MI300X gfx942 ABBA runs of 14 cells (inc/sk3/sk4/sk4_ws) in progress; MI355X gfx950 10 cells submitted via Slurm.

## Next
- Finish runs (gfx942 incl. complex cells 6/20 re-run, fingerprint G=14/15/16 with sk4_ws, gfx950); analyze with the guarded reducer; measured-vs-predicted tables.
- Guard: reviewer 04:57 bindings items (row order, arm IDs, both probes, logged IDs, conflicting --validate); require every requested edit.
- Task 3: gfx950 S0 controls, device vs host time.
- notes/feature-enable.md section 12; codex-ws design comparison; finalize-history.

## Blockers
None.

## Last-updated
2026-12-16T05:28:32-08:00

Summary:
Phase BENCH. Cell 38 fixed and GPU-proven: pre-fix FAIL at K>=512, post-fix pass all arms/K (MI300X).
Stealing path runs: DynamicWorkQueue+WQS1 edit launches dynamic (summary verified); idle-device prediction: no useful transfers.
Guard: reviewer fe2 harness 0/32 + 0/13 unsafe (was 17/32, 13/13); tests on real fixtures pass.
Running: gfx942 ABBA (14 cells), fingerprint G=14/15/16, gfx950 via Slurm. Next: bindings guard items, Task 3, notes s12.
No blockers.
