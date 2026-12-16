# feature-enable-p3 STATUS

Phase: BENCH

## Done
- ORCHESTRATOR.md acknowledged through 2026-12-16T05:59:25:
  - 04:12: cell 38 audit, followed.
  - 04:31, 04:35, 04:40: guard rounds 13-14, done.
  - 04:57: bindings, done in guard v5 (1419ef4fe6c).
  - 05:11: forecast notes. Frozen predictions stay unchanged; the occupancy, SKItersPerWI and c_fix corrections are labelled as post-data.
  - 05:18, 05:28: four-arm dynamic mock, done (0/30).
  - 05:20: fingerprint preflight, fixed.
  - 05:32: protocol faults, done in 6f0f7786f2f (0/18). Reviewer data refresh is in progress.
  - 05:44: round 37 joint, done in 6f0f7786f2f (0/30).
  - 05:54: fingerprint labels (synthetic 111, incumbent 24, cap via TENSILE_PERSISTENT_MAX_CUS), incomplete frames not reduced, codex-ws comparison. Noted for §12.
  - 05:59: round 40 position effect. Matched-position estimate is now required for enable; the order limitation is labelled.
- Task 4 (cell 38) [V CPU + M GPU]:
  - Root cause: the classic (DTV) swizzle MI factor is missing in GSUOff.graIncrements and StreamK._preShuffleRows (fix 7b38f497b2a).
  - MI300X K sweep: before the fix, the SK arms FAIL --verify_strict at K >= 512. After the fix, all arms pass at every K.
- Task 1 [V code + M]:
  - Hybrid+WQS ran StaticGrid because the per-call API mode defaults to OFF (ContractionSolution.cpp:6287-6291).
  - Edit: WorkAssignment=DynamicWorkQueue (+WQS=1). The launch summary shows a dynamic launch with 8 queues.
  - Per-XCC MFMA counters (rocprofv3) show items moving between XCDs under WQS1 (for example G=15: 13-18 items), never under WQS0.
- Task 5 (guard) [V CPU]: driver fail-closed-v6 and reducer replay every logged call.
  - Reviewer harnesses: static 0/32, framing 0/13, bindings 0/13, dynamic 0/30, designs 0/5, protocol 0/18, joint 0/30, position-only Q refused. Positives are kept.
  - tools/test_fe_guard.py: 9 tests pass.
- Runs [M], all complete and validated:
  - MI300X v5: 13 cells plus fingerprint G=14/15/16. Cell 20 is still timing.
  - MI355X v5: 10 cells.
  - Enables (sk3 only): gfx942 cells 11/12/15; gfx950 cells 11/25/26.
  - S/Q (stealing increment): 0 wins. gfx950 has six losses (5/8/9/10/28/30).

## Next
- Collect the MI355X device-time job (Task 3) and the MI300X cell 20 run; refresh the local data folder for the reviewer.
- Write notes/feature-enable.md §12: tables, Task 3, codex-ws comparison. Then finalize-history.

## Blockers
None.

## Last-updated
2026-12-16T06:16:50-08:00

Summary:
Phase BENCH. Guard v6 pushed: all reviewer harnesses 0 unsafe (static/framing/bindings/dynamic/protocol/joint), position-only Q refused; 9 tests pass.
Task 1: DynamicWorkQueue(+WQS1) edit runs dynamic; per-XCC MFMA counters show WQS1 moving items between XCDs.
v5 runs complete (942: 13 cells + fingerprint; 950: 10). Enables are sk3 only (942: 11/12/15; 950: 11/25/26). Stealing increment S/Q: 0 wins.
Cell 38 fixed and GPU-proven. Next: Task 3 device-time, notes s12, finalize.
No blockers.
