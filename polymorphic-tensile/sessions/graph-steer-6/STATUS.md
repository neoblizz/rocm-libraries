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
- T6-T7 (04:40-04:44): review-7 R9 replayed the constants from raw slots (all coefficients agree). Freeze condition 4 amended: no pacing refit. usotail moved to the bare MI300X GPU 1 with one pinned runtime. Local leg (descriptive): USO1 +6.62% median on gfx1201; stock, ext and zero tie.
- T8 (04:46): splitcost APPROVED freeze b34ec47cc06 (12:46:03Z). Before approving I recomputed all 142 ext+cost prices exactly (0 mismatches); 9 refused rows are never timed. H1: ext+cost minus zero on gfx942 transfer UIDs; H2 follows.
- T9 (04:47): usotail mechanism and price form chosen: address-aware C_eff spread on the L2 service roof, spec or microbenchmark constants, null rule, one panel test. Natural MI300X panel gates 32/32; OFF breaks only columns on N-driven TT bodies.
- No ORCHESTRATOR.md for graph-steer-6 so far (checked 04:48).

## Next
- splitcost: test timing (65 local + 77 bare) -> raw publication -> scores; independent replay of H1/H2 and stratum tables before accepting.
- usotail: padded-ld registration (new `panel` for padded gates) -> 2x2 counter probe registration with frozen forecast -> `probe`/`acquisition` -> panel freeze.
- Re-read review-7 every round.

## Blockers
- None.

## Last-updated
2026-12-17T04:48:01-08:00

Summary:
splitcost: constants (probe-only) and test freeze APPROVED; every frozen ext+cost price recomputed exactly; test timing running.
usotail: natural gates 8/8 probe + 32/32 panel + 6/6 local; local USO1 cost +6.62% (descriptive); price form chosen (C_eff alias on L2 roof).
Review-7 R1-R10 read; my unit error (R4 #8) and two framing errors (R8 #14, #15) corrected.
Lanes: scheduled MI300X lane closed for both targets; bare node GPU 0 (splitcost) and GPU 1 (usotail), pinned runtimes.
Next: splitcost scores + independent replay; usotail padded gates and 2x2 counter probe registration.
