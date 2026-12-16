# feature-enable-p3 STATUS

Phase: BUILD

## Done
- Read spec, notes/feature-enable.md (phase 1 + 2), sessions/feature-enable-p2/STATUS.md, codex-review rounds 31-34, codex-review-2 STATUS (rounds 1-7).
- ORCHESTRATOR.md (2026-12-16 04:12) acknowledged: codex-review-2's static cell 38 audit (A step AND start both short by 16). Followed: fixed at both sites, unswizzled B kept at 512, TDM and MX operands left unchanged.
- Task 4 (cell 38), root cause [V, CPU]: GSU=0 kernels take GSUOff.graIncrements, which lacks the classic (DTV) swizzle MI factor that GSUOn.graIncrements applies, and StreamK._preShuffleRows returned 1 for classic swizzle. Fix: Components/GSU.py (GSUOff.graIncrements) + Components/StreamK.py (_preShuffleRows, both call sites). Re-emitted cell 38: incumbent byte-identical; sk3 differs in exactly 2 lines (A start 256 -> 4096 elements/iter, incrA 512 -> 8192 bytes, both now equal the incumbent's). New unit tests fail on the old code (5) and pass with the fix.
- Task 5 (guard) [V, CPU]: fe2_run.py + feature_enable_p2.py analyze fail closed (one row + one listing with the arm's index/name/UID per call; final grid > 0, explicit dpOnly, frozen tile count; exact slot universe vs metadata; duplicate records and two-run cells rejected). tools/codex_review_guard.py on 69eefa1b458: 0 / 26 unexpected (baseline 0327e72904d: 8 / 26). tools/test_fe_guard.py: reviewer scenarios + 12 phase-3 scenarios pass; the base revision fails them.
- Related TensileLite unit tests with the codegen fix: 1898 passed, 0 failed.
- Task 1 trace [V, code]: Hybrid+WQS arms ran StaticGrid because the per-call API mode defaults to 0 = OFF -> "api-off-static" (ContractionSolution.cpp:6287-6291); AUTO is static on gfx942 (origami streamk.cpp:579-580). Edit chosen: WorkAssignment=DynamicWorkQueue + WQS=1 (sk4_ws), which the host always runs dynamic (ContractionSolution.cpp:6705-6706). Generates on cell 11's incumbent (WADWQ_WQS1).

## Next
- GPU proof for the cell 38 fix on the MI300X node (pre-fix fails at K>=512, post-fix passes; K=256 passes both).
- Task 1/2: mklogic sk4/sk4_ws, freeze WS predictions (incl. G=14/15/16 stealing fingerprint), remote builds, prove the path, ABBA re-measure.
- Task 3: device-timed (rocprofv3) vs host-timed gfx950 inert controls.

## Blockers
None.

## Last-updated
2026-12-16T04:33:02-08:00

Summary:
Phase BUILD. Cell 38 root cause found and fixed in codegen (classic swizzle MI factor missing in GSUOff step + Stream-K start); CPU-verified, GPU proof next.
Host StaticGrid trace done: API mode 0 = OFF; fix = DynamicWorkQueue+WQS edit (sk4_ws), host always dynamic.
Guard fail-closed: reviewer harness 0/26 unexpected (was 8/26); tests in tools/test_fe_guard.py.
Next: sk4_ws logic + frozen predictions, MI300X builds and runs (cell 38 GPU proof, stealing proof).
No blockers.
