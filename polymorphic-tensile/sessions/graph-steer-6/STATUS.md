# graph-steer-6 STATUS

Phase: RESEARCH

## Done
- T0 (04:16 PST): ledger 6 at d9871fcac46 (sha256 918d7ca3...0780cc; ledger 5 + kstart K1/K5 + B20 crosswalk hard; 11/11 tests; covers review-7's union). splitcost C2 APPROVED probe+panel d6719b7c22e (untimed). usotail U2 APPROVED panel 619fe78f46d (untimed); U0 determinism fact accepted as scoped; U3 amendments required (contention counters, padded-ld 2x2, address-aware predictor).
- T1 (04:20): splitcost probe coverage supplement S1 (gfx942 large level, small levels both arches) before any probe data (review-7 R3 #6 agrees on extrapolation).
- T2 (04:21): usotail U3a acknowledged (whole-dispatch rate withdrawn pre-data; R3 #7 fixed); overlay-ledger rule for U0 ingestion; predictor must vary with ld.
- T3 (04:23): splitcost S1 checked (12 rows clean vs ledger 6, test, probe, usotail) -> APPROVED supplement f15c794dc0a (untimed), issued 12:23:27Z. C2 probe gates 12/12 bare + 12/12 local passed.
- Heading-time corrections for T1/T2 recorded (times now from the workstation clock at write time).

## Next
- splitcost: approve gfx1201 probe acquisition once frozen C2+S1 probe predictions + permit are published; then gfx942.
- usotail: review the 2x2 registration (counters, padded ld, predictor, null rule) for probe/acquisition.
- Re-read review-7 each round.

## Blockers
- None.

## Last-updated
2026-12-17T04:23:42-08:00

Summary:
Approved so far (all untimed): splitcost probe+panel d6719b7c22e, supplement f15c794dc0a; usotail panel 619fe78f46d.
splitcost C2 probe gates passed 12/12 bare MI300X + 12/12 local; H2 (ext+cost vs ext) locked in fixed sequence.
usotail withdrew the whole-dispatch counter rate; 2x2 padded-ld design pending registration.
Ledger 6 (d9871fcac46) screens both targets: 0 hits; targets mutually disjoint.
Next: gfx1201 probe acquisition approval for splitcost (local GPU), then MI300X.
