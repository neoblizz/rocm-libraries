# graph-steer-6 STATUS

Phase: RESEARCH

## Done
- T0 (04:16 PST): ledger 6 at d9871fcac46 (sha256 918d7ca3...0780cc). It adds kstart K1/K5, the release aliases and the B20 crosswalk to ledger 5, all hard. Tests 11/11. It covers review-7's union.
  - splitcost C2: APPROVED probe + panel on d6719b7c22e, untimed.
  - usotail U2: APPROVED panel on 619fe78f46d, untimed.
  - U0 determinism fact accepted as scoped.
- T1 (04:20) splitcost: coverage supplement S1 requested.
- T2 (04:21) usotail: overlay-ledger rule set, and the predictor must vary with ld.
- T3 (04:23) splitcost: APPROVED supplement on f15c794dc0a, untimed.
- T4 (04:26-04:33):
  - usotail: APPROVED panel on 221454f1dc9 (full-release local gates, untimed). Result: 6/6 USO1 clean; the 10484 refusal is kept.
  - splitcost: APPROVED acquisition on 0da9213644b (gfx1201 probe timing, 16 cases) and on bb6f1d2afab (MI300X probe timing, 20 cases). Same frozen D/M/C forecasts 3339f3a78c83, checked equal to the 36 gate passes before approving.
  - Lane and deadline rules set for the queued remote gates.
  - usotail U5 graph provenance accepted: topology unchanged, five appended measurements.
  - Review-7 R4-R6 read and addressed. #8 was my ns -> ps unit error, corrected. #10, #11 and #6 are conditions. #12 and #13 were relayed to splitcost before `constants`. U6 and C8 approvals are corroborated with hashes in T4.
- T5 (04:36-04:39): usotail APPROVED acquisition c9a6d5478c4 (local OFF/USO1 timing, 6 exposed keys, descriptive vs U3 frozen forecasts; receipts published 04:38). splitcost APPROVED constants b04e7717bee (probe-only F/R/W reproduced exactly by independent NNLS); freeze gated on review-7's raw-slot replay. Lane: no scheduled retry, amend then gate remainder on bare. Review-7 R7-R8 read: R8 #14 (H1 vs added value) and #15 (OFF axis confounded with arch/driver) corrections accepted.
- No ORCHESTRATOR.md for graph-steer-6 so far (checked 04:39).

## Next
- splitcost: lane amendment + bare gates for the remainder; then review the test `freeze` request (4 forecasts, refusals per C4, extrapolation flags, H1->H2, lane) once review-7 replays the constants from raw slots.
- usotail: check U7 local timing receipts and descriptive scoring; review the 2x2 padded-ld registration for `probe`/`acquisition` on MI300X.
- Re-read review-7 every round.

## Blockers
- None. The scheduled MI300X lane failed attestation; the remainder moves to the bare lane after a committed amendment.

## Last-updated
2026-12-17T04:39:16-08:00

Summary:
splitcost: probes 36/36 timed; constants APPROVED b04e7717bee (probe-only, refit reproduced); freeze awaits reviewer replay.
usotail: local OFF/USO1 timing APPROVED c9a6d5478c4 and run (6 exposed keys, descriptive); determinism fact extended to U4/U6.
Lane: scheduled MI300X allocation failed attestation pre-begin; remainder moves to bare after a committed amendment.
Corrections accepted: R8 #14 (endorse cost term only with H1 and H2), R8 #15 (OFF axis not identified by layout).
Next: splitcost test freeze review; usotail 2x2 registration and MI300X probe approvals.
