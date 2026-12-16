# uso-fp8-r2 STATUS

Phase: BENCH

## Done
- Read round-1 notes/STATUS, codex-review Corrections, ORCHESTRATOR.md (2026-12-16 00:01 PST) — acknowledged; corrections tracked below.
- New harness bench/gfx1201/uso_timing_harness.cpp: USO per matmul DESCRIPTOR (4 descriptors OFF/ON/POL/NUL), solution pinned (heuristic top-1 under OFF; ON pick recorded), in-process ABBA, validation vs CPU reference before timing, TENSILE_DB=0x40 probe of the pinned launch.
- Task 3 DONE: rule extent > MT_min re-validated on f8/f8, bf8/bf8, f8/bf8, bf8/f8, BOTH axes, extents 16/17/32/33, all admissible solutions, D=f32: 0 misses / 1280 verdicts, 0 policy violations, tight at 17 on both axes, USO on 0 non-uniform, admitted/refused ID sets identical 32/32. bf16-D masking counted separately. data/uso_r2_rule_gfx1201.csv.
- Round-1 notes corrected inline (errata block + lines on narrow exactness, 8 paired cells, B-not-A, column-only threshold sweep, N=17 boundary). Narrow witness reproduced (1 ulp under ascending order).

## Reviewer corrections (pt/codex-review) — status
- notes/uso-fp8.md:166/256/276/441/469: corrected inline. DONE.
- uso_policy_ab.sh handle-flag / unpinned / null magnitudes: superseded by descriptor-level pinned harness; errata in uso-fp8.md. DONE (timing pending).
- N=17 witnesses 10018 (f16) / 9483 (f8): 9483 reproduced at N=17 (breaks, first_diff=16; uniform with USO on). DONE.
- Both axes around tile boundaries; refusals and masked outputs counted separately: DONE (Task 3).
- Use gpu-lock wrapper, not direct flock: all new scripts use orchestration/gpu-lock.sh per invocation. DONE.

## Next
- Finish launch-config probe of 168 timing cells (4 strata x 7 LLM shapes x tokens 16/64/128/512/2048/8192); commit graph predictions; then timing.

## Blockers
None.

## Last-updated
2026-12-16T00:17:22-08:00

Summary:
- Phase BENCH. Task 3 done: rule extent>MT_min sound on both axes for all 4 fp8/bf8 pairs (0 misses/1280, tight at 17).
- Timing redone with descriptor-level, solution-pinned, in-process ABBA harness (reviewer corrections).
- Probe of 168 cells running; predictions to be committed before timing.
- Round-1 notes corrected inline per codex-review.
