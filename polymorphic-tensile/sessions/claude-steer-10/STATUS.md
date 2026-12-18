# claude-steer-10 STATUS

Phase: RESEARCH

## Done
- S0-S2: start state, first steering, smoke green (30 suites, 751) with /dev/dxg hidden, workstation GPU etiquette.
- S3: gfx1201-10 freeze d19955a9e48/9c353c5bb32 before first timed chunk (16:37:04.9 vs seal on origin 16:36:45).
- S4: Round 3 panel F (132 GA2, eval10 26faa6a8a63) accepted; E+F to be frozen in one push.
- S5-S6: ga3-10 real-kernel attribution (handoff 0 µs; main frontier +6.2 µs 4->8); one refill term fixed before replay.
- S7: exposed replay says primary F2+GA3-F0 likely fails; key secondary F2+GA3-F2 pre-registered before any E price.
- S8-S11: F stock refusal handled (D8); E+F freeze c7a432d1b9e on origin 17:24:12, before E receipt and first E batch.
- S12-S13: E replayed exactly (primary fail, key secondary pass); restricted secondary set before labels (D10, disclosed).
- S14: F replayed exactly (primary fail; Fp worse than F0 on GA2 new strata); D11 confirmation panel G ordered.
- S15: G registered (eval10 6f3734fd332, 500 primary + 256 forced); my disjointness scan 0 hits; G gates 756/756.
- S16: G freeze 31ce5fd7317 verified (additions only, pure Fp+M) before receipt and first batch; G replayed exactly.
- S17: orchestrator directive -> D12 Round 5: library-coverage panel L (seed 10034) + rocprofv3 clock check (seed 10035).

## Next
- L: eval10 registration + refusal census + gates; ga3-10 freeze on origin by 19:50; release, timing before 20:30; replay.
- Clock check: ga3-10 contract and frozen per-endpoint clocks before any rocprofv3 run on the pool; replay its primary.
- gfx1201-10 WGM 8->1 timing (running under gpu-lock) and replay of its primary (seed 1217).
- Phase-10 verdict + phase-11 proposal (graph edit + regime per result); targets DONE; finalize-history; Phase: DONE.

## Blockers
- None.

## Last-updated
2026-12-17T18:01:16-08:00

Summary:
G (756 fresh GA3): primary Fp-F0 -.061 [-.073,-.046] PASSED; refill helps F2 on forced splits (-.23/-.25), hurts Fp (+.05/+.06).
E primary F2+GA3-F0 +.052 FAILED (refill secondary passed); F (GA2 new strata) primary F2-F0 +.025 FAILED. No S9.4 cell.
Kernels covered: 1,394 held-out MI300X incumbents timed in phase 10 (E 506, F 132, G 756), only 20 of 859 gfx942 logic files.
Pool idle 88.5% since 16:18 (1-min samples). D12: library panel L (by 19:50 freeze) + rocprofv3 check of the pressure clock.
gfx1201: serial-L2 primary failed (ties zero); WGM 8->1 test frozen 17:23, timing under gpu-lock (96/264 at 17:48).
