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

## Next
- G: verify ga3-10 held-g.json freeze (adapter/profiles = c7a432d1b9e, Fp+M pure composition) before receipt and launch.
- G: independent replay (Fp-F0 primary, seed 10032; movers and forced cells separately).
- gfx1201-10 WGM 8->1 timing (running under gpu-lock) and replay of its primary (seed 1217).
- Phase-10 verdict + phase-11 proposal; targets to DONE; finalize-history replicas; my finalize-history; Phase: DONE.

## Blockers
- None.

## Last-updated
2026-12-17T17:44:31-08:00

Summary:
E (506 GA3, held-out): primary F2+GA3-F0 +.052 [+.033,+.067] FAILED; refill secondary F2+GA3-F2 -.012 [-.025,-.007] PASSED.
F (132 GA2 new strata): primary F2-F0 +.025 [+.009,+.047] FAILED; Fp-F0 +.012 (pressure clock hurts here). No S9.4 cell.
Post hoc on E: Fp-F0 -.058 [-.068,-.045]; panel G (756 fresh GA3) registered and gated 756/756; awaiting ga3-10 G freeze.
gfx1201: serial-L2 primary failed (ties zero); WGM 8->1 test frozen 17:23, timing running under gpu-lock.
Pool idle 87.6% since 16:18 (1-min samples; E, F, G gates); G timing next; verdict and phase-11 proposal by 21:30.
