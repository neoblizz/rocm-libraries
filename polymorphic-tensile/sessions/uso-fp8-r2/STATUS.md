# uso-fp8-r2 STATUS

Phase: WRITEUP

## Done
- Harness bench/gfx1201/uso_timing_harness.cpp: USO per matmul DESCRIPTOR (OFF/ON/POL/NUL), solution pinned, in-process ABBA, CPU-reference validation and every launch status checked; POL decided+set per launch inside the timed region; TENSILE_DB=0x40 launch probe.
- Task 3 DONE: rule extent > MT_min, 4 fp8/bf8 pairs x both axes x extents 16/17/32/33, all admissible solutions: 0 misses / 1280 f32 verdicts (320 policy-OFF), tight at 17, USO on 0 non-uniform, admit/refuse ID sets identical 32/32. Checker fails closed.
- Predictions P1-P6 committed (d8c269810d7) BEFORE timing.
- Task 1 DONE: 168/168 cells retained (4 strata x 7 shapes x 6 bands), null median |.| 0.10%. USO cost: f16 +17.45%, f8/f8 +6.45%, bf8/bf8 +5.11%, f8/bf8 +6.62% (shape-cluster CIs in notes). Free from 2048 tokens on fp8. Round 1 understated the 16-token cost (+26.7% vs +10.4% f16); bench cross-check agrees with the harness.
- Task 2 DONE: policy saving D = +2.24 pt, two-stage [1.24, 3.80], shape-cluster [0.97, 4.05] -> resolved; predicted +2.44.
- Task 4 DONE (measured, uso-column-mode build): column-only mode -1.54% vs shipped over 168 cells (0 on mapping-0 launches; up to -45% on inert-stagger 64-token fp8 cells; +7-8% on 2 f16 kv cells). Mode-2 selection = OFF 24/24, args identical on controls; column gate 72/72 uniform (alpha 2^-10, 3 repeats, 0 non-finite).

## Reviewer corrections (pt/codex-review, relayed in ORCHESTRATOR.md up to 00:33) — status
- Round-1 notes (exactness, 8 paired cells, B not A, column-only threshold sweep, N=17): corrected inline. DONE.
- Handle-flag/unpinned timing: replaced by descriptor-level pinned harness. DONE.
- Session PROMPT.md was tracked (account name): untracked (not deleted) in 1307c0254e0; still present in 607cc921729..d8c269810d7 history -> flagged for authorized history cleanup before integration; no force push (per ORCHESTRATOR.md). OPEN (orchestrator).
- Rule checker fail-open on col0= field: named-field parsing, fail closed on missing MT/SUMMARY mismatch/zero admitted/duplicates/missing pairs; regression passes. DONE.
- Witness wording (3 MT_N=16 / 6 MT_M=16 indices), f16 column-only in round 1, masking is [H], symbol calculateAutoStaggerU: corrected in notes. DONE.
- Analyzer: slot/label checks, duplicates, exact rounds, pin+MT match vs probe, frame coverage, shape-cluster CIs, active-only P3, literal P5 falsifier (0/168 > max(1%,3x floor); 17/168 > own floor). DONE.
- POL timing excludes setter: fixed (setter + decision inside timed region). Launch statuses checked. DONE.
- predict.py strips whole internalArgs: now compares low 16 bits and resolves GSU before the clamp. DONE.
- Magnitudes are an empirical transfer (graph_delta SPREAD_VALUE_PCT), labelled as such. DONE.
- P3: not supported as transfer, not a causal dtype claim (shape-cluster CI upper ends ~0). DONE.
- P5 half-width claim wrong (1.3-1.5 pt, not <1): stated. DONE.
- f16 cells lack host measurement: disclosed. DONE.
- Gate alpha overflow on f16 pin 10132: new gate harness (alpha 2^-10, NONFINITE count, 3 repeats), gates re-run. DONE.
- Mode-2 selection equality + arg identity: probed 24/24. DONE.
- 151 mapping-0 "already column-uniform": labelled prediction; gate on all 168 pins RUNNING (GPU queue shared).

## Next
- Finish the 168-pin column gate (USO off), add to notes 6b; finalize-history; Phase DONE.

## Blockers
None (GPU lock contended by other sessions; gate queue waits).

## Last-updated
2026-12-16T00:52:58-08:00

Summary:
- Task 1: USO cost f16 +17.5%, f8/f8 +6.5%, bf8/bf8 +5.1%, f8/bf8 +6.6% (168 cells, null 0.10%); free >=2048 tok on fp8.
- Task 2: column policy saves +2.24 pt [0.97, 4.05 shape-cluster], resolved; predicted +2.44.
- Task 3: rule extent>MT_min sound both axes, 4 fp8 pairs, 0/1280 misses, tight at 17.
- Task 4: column-only mode (uso=2) measured -1.5% vs shipped: fixes wasted inert stagger (up to -45%).
- Remaining: 168-pin column gate running; PROMPT.md history cleanup needs orchestrator.
