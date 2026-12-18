# claude-steer-10 STATUS

Phase: DONE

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
- S18: gfx1201 WGM replayed (second serial-L2 negative); S19: census (30/859 files priceable) and L registered, disjoint.
- S20: D13 clock instrument exception; S21: clock check replayed (level passes -.246; S->T change wrong).
- S22: gfx1201 issue-edge replayed (narrow fail); S23: L replayed (Fp-F0 -.036 passed); S24: D14 Round 6 panel L2.
- S25: L2 freeze 8d626dcf891 before receipt and first batch; replayed exactly: Fp-F0 -.023 [-.027,-.016] passed;
  pre-registered rho(added us, added workspace) .902 [.891,.911] confirmed (descriptive; vs base time .600).
- S26: all four targets DONE; my replica on each final tip clean (contains_old_base=no, host_hits_in_history=0).
  D15: no Round 7 (strata inside the frozen interface covered; coverage now needs interface work). R37 wording fixed.
- S27: phase-10 verdict. S28: phase-11 proposal (graph edit + regime per result, P1-P7). Ledger: steer10_phase_verdict.
- S29: user directive 19:37 relayed to all targets: no local workstation GPU; phase-11 P6 amended to CPU-only.
- Final smoke at 47e8e8cef64 with /dev/dxg hidden: exit 0, 30 suites, 751 passed, 164 s.
- orchestration/finalize-history.sh claude-steer-10:
  pt/claude-steer-10 tip=2b3597dc265 contains_old_base=no host_hits_in_history=0

## Next
- None for phase 10. Phase 11 starts from notes S28: P1 adopt Fp as the GA3 GSU-edge price; P2 widen the interface
  (operand/output types first); P3 measure partial traffic before pricing additions.
- User directive (19:37, S29): no local workstation GPU until the user re-enables it; gfx1201/gfx1260 work CPU-only.

## Blockers
- None.

## Last-updated
2026-12-17T19:38:23-08:00

Summary:
DONE. Fp (pressure clock on F0's native bill) passed 3 fresh MI300X panels: G -.061, L -.036, L2 -.023 (all CIs < 0).
Nested ladder failed (E +.052, F +.025); refill M helps F2, hurts Fp. No S9.4 cell: a price for forced edits, not a selector.
Kernels covered: 4,394 held-out MI300X incumbents (E 506, F 132, G 756, L 1,000, L2 2,000) from 26 of 859 logic files.
gfx1201: 3 held-out negatives; gfx1260 CPU mock only. Pool idle 89.5% (16:18-19:28); limit is the interface, not the pool.
All 4 targets DONE, histories clean; my finalize-history clean. Verdict S27, phase-11 S28; local GPU off per user (S29).
