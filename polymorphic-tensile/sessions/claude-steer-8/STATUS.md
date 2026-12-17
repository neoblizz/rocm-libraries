# STATUS: claude-steer-8

Phase: RESEARCH

## Done
- Read phase-8 specs, practices, steer-7 verdicts, wave-1 ledger and tooling. ORCHESTRATOR.md (review-9, 10:12) acknowledged:
  wave 1 is exposed only; commit the wave-2 rule and hashes first.
- Found five wave-1 defects (bf16 rows on the Equality library, HSS/BSS run as HHS/BBS, bf16 TN parser gap, 52 skips are
  M==1/N==1 vacuous axes, 58 no-incumbent are a library artifact). Steering S1 sent to all four targets (10:17).
- Structural regime rule (tools/steer8/regime.py) replayed on wave 1 (tools/steer8/wave1.py): one effective start 712/712
  exact; starts>=2 preserved 746/746, exact 382/746.
- Wave-2 libraries (BBS/HSS/BSS GridBased, 12 Logic files) building on CPU.

## Next
- Fit and freeze the visibility layer (half-precision rounding absorption), sample a kernel-disjoint wave 2 with bf16 TN
  and f32-output strata, commit the freeze with hashes, then gate on the MI300X pool.

## Blockers
- None.

## Last-updated
2026-12-17T10:19:00-08:00

Summary:
Wave-1 defects: bf16 ran 6 Equality kernels (not incumbents); HSS/BSS ran as HHS/BBS; TN parser gap; skips are vacuous.
Structural rule (effective starts along the driver axis) on wave 1: starts==1 exact 712/712; preserved 1458/1458.
starts>=2: driver axis broke only 382/746 at 16-bit output (rounding absorption), so exact set needs a visibility layer.
Next: freeze rule + kernel-disjoint wave 2 (bf16 TN, f32-out strata) before any wave-2 decode; first results 11:30.
Steering S1 sent 10:17 to split8, poolbatch, gfx1201-axis, review-9.
