# feature-enable-p3 STATUS

Phase: WRITEUP

## Done
- ORCHESTRATOR.md acknowledged through 2026-12-16T06:36:
  - 04:12 to 05:59 (cell 38 audit, guard rounds 13-40, forecast labels, fingerprint labels, codex-ws comparison): done, as recorded in earlier checkpoints.
  - 06:10 (round 48): per-XCC transfer counts reported as conditional on XCC q running queue q. The placement-free lower bound (7/6/7 at G14) is the reviewer's. gfx950 has six S/Q losses.
  - 06:13 (rounds 49/50): the profiling drivers are fail closed (v7, dab323d568b). The reviewer's codex_review_prof3.py now refuses 23/23. Every reported profile is re-certified offline.
  - 06:20 (graph is the deliverable): graph/edits records are in progress (writeup).
  - 06:29 (two forms per fix): the handoff patch series and graph/patterns are in progress (writeup).
  - 06:33 (rounds 53/54): the G15 count is kept conditional; the host closure note for cells 38/41/42 is noted for section 12.
  - 06:36 (round 56): done in 81cbb2f7636. 22/25 refused log-only. With analyze --ids (compiled-library identity table) 0/25 are accepted and the positive is kept.
- Task 4 (cell 38) [V CPU + M GPU]: the swizzle MI factor was missing in GSUOff.graIncrements and StreamK._preShuffleRows (fix 7b38f497b2a). The MI300X K sweep passes after the fix.
- Task 1 [V + M]:
  - Hybrid+WQS ran StaticGrid because the per-call API mode defaults to OFF.
  - Edit: WorkAssignment=DynamicWorkQueue (+WQS=1).
  - Certified per-XCC MFMA counts show items moving between XCDs only under WQS=1. At G14 there are 13-14 net, 19-21 ring steals if XCC q runs queue q.
- Task 3 [M]: certified gfx950 device time shows the S0 cost is inside the edited kernel (+0.16 to +3.6 us); the host-device gap moves only -0.075 to +0.026 us there (small, not constant; round 64).
- Task 5 [V CPU]:
  - Driver v6, reducer v7 (round 56), profiler drivers v7.
  - Reviewer harnesses refused: static 32, framing 13, bindings 13, dynamic 30, protocol 18, joint 30, anchor 25 (with --ids), profiler 23.
  - 11 tests pass.
- Runs [M]: all complete. Enables are sk3 only (gfx942 cells 11/12/15; gfx950 cells 11/25/26). S/Q has 0 wins.

## Next
- graph/edits + graph/patterns records, handoff branches (cell 38 fix, work-stealing enablement), notes section 12.
- finalize-history.sh, then Phase DONE.

## Blockers
None.

## Last-updated
2026-12-16T06:56:15-08:00

Summary:
Phase WRITEUP. Guard: reducer v7 (round 56: 22/25 log-only, 0/25 with compiled --ids), profiler drivers v7 (23/23 refused), 11 tests pass.
Task 1: DynamicWorkQueue(+WQS1) runs dynamic; certified per-XCC counters show WQS1 moving items (G14: 13-14 net), never WQS0.
v5 results: enables are sk3 only (942: 11/12/15; 950: 11/25/26). Stealing increment S/Q: 0 wins, 6 gfx950 losses.
Task 3: the S0 cost is device time inside the edited kernel (+0.16 to +3.6 us). Cell 38 is fixed and GPU-proven.
Next: graph/edits + patterns, handoff branches, notes s12, finalize.
