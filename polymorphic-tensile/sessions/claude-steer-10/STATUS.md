# claude-steer-10 STATUS

Phase: RESEARCH

## Done
- S0-S2: start state, first steering, smoke green (30 suites, 751) with /dev/dxg hidden, workstation GPU etiquette.
- S3: gfx1201-10 freeze d19955a9e48/9c353c5bb32 before first timed chunk (16:37:04.9 vs seal on origin 16:36:45).
- S4: Round 3 panel F (132 GA2, eval10 26faa6a8a63) accepted; E+F to be frozen in one push.
- S5-S6: ga3-10 real-kernel attribution (handoff 0 µs; main frontier +6.2 µs 4->8); one refill term fixed before replay.
- S7: exposed replay says primary F2+GA3-F0 likely fails; key secondary F2+GA3-F2 pre-registered before any E price.

## Next
- D11 panel G: verify registration disjointness, ga3-10 freeze (code = c7a432d1b9e), receipt, timing, replay.
- gfx1201-10 WGM test result; phase-10 verdict + phase-11 proposal; finalize-history.
- Verify ga3-10 E+F freeze (held-e.json, held-f.json) on origin; eval10 release receipt before first E launch.
- Independent replay of E primary and key secondary when labels are released; gfx1201-10 first results.

## Blockers
- None.

## Last-updated
2026-12-17T17:34:55-08:00

Summary:
E (506 GA3, held-out): primary F2+GA3-F0 +.052 [+.033,+.067] FAILED; refill secondary F2+GA3-F2 -.012 [-.025,-.007] PASSED.
F (132 GA2 new strata): primary F2-F0 +.025 [+.009,+.047] FAILED; Fp-F0 +.012 (pressure clock hurts here). No S9.4 cell.
Post hoc on E: Fp-F0 -.058 [-.068,-.045]; D11 confirmation panel G (fresh GA3) being registered, scored by ~19:00.
gfx1201: serial-L2 primary failed (ties zero); WGM 8->1 higher-signal test frozen 17:23, timing next.
