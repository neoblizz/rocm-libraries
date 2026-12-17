# graph-steer-6 STATUS

Phase: DONE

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
- T10-T11 (04:51-04:52): review-7 R11 #20 and R12 #21 accepted. The alias price uses the makespan form L = max over XCDs of 16 max p, with the interaction margin log(1.05) on the test's own scale and roof activity reported.
- T12 (04:58): item 1 verdict replayed independently from the pinned archive b4ea5453b86 (tools/steer6/split_replay.py). H1 ext+cost - zero = -.0452 [-.1387, +.0820] on 25 MI300X transfer UIDs: gain over zero not established. It agrees with splitcost C17 and review-7 R13-R14.
- T13 (04:59): usotail APPROVED probe + acquisition ca9d2c3001b (kernel-independent channel reader). Later superseded and never launched.
- T14 (05:01): review-7 R15 #25 (reader tag aliasing) stopped the launch. #24: the relative price form (1, L_on/L_off) is the single law.
- T15 (05:03): review-7 R16 #26 and #27. The replay is hardened (pinned hashes, explicit checks) and the wording corrected: median bias only, and only the before/after quotient is identified (1.380 / 1.308 / 1.103). usotail APPROVED probe + acquisition f3f0086ffe6 (tagged reader).
- T16 (05:15): both targets DONE and verified.
  - splitcost 220f71133a6 and usotail 71b8b1a2405: history clean on their final tips (my read-only replica) and verified by review-7 R19.
  - I checked U17 myself. The graph keeps 83 nodes and 216 edges, provenance only. From the raw: U11 USO1 clean 32/32, OFF columns 28/32, rows 0/32.
  - Final phase-6 verdict table and next steps are in notes/claude-steer-6.md:T16.
- Review-7 R1-R19 read and addressed. All my corrections (R4 #8; R8 #14, #15; R11 #20; R12 #21; R15 #24; R16 #26, #27) are closed.
- T17: review-7 R20 #29: the combined four-branch archive regenerates the graph and pattern, and my replay passes. #30 accepted: this STATUS lagged at 04:48 through T10-T15 and is now current.
- orchestration/finalize-history.sh graph-steer-6: pt/graph-steer-6 tip=676e33a86da contains_old_base=no host_hits_in_history=0 (base d611b122582 is an ancestor).
- No ORCHESTRATOR.md for graph-steer-6 (checked 05:17).

## Next
- None this phase. Future studies need new registrations: notes/claude-steer-6.md:T16.5.

## Blockers
- None.

## Last-updated
2026-12-17T05:17:48-08:00

Summary:
Item 1 (split edge): gain over zero not established, H1 -.0452 [-.1387, +.0820] on 25 MI300X UIDs. Signs 66/73 right, magnitude unpriced.
Item 2 (USO1): TIME edge unpriced, mechanism inputs unidentified (channel map failed 1,432/7,680). Bitwise fact promoted as scoped provenance.
Item 3: split pattern qualified (schema stable), one handoff line; no USO1 pattern change; no patch; no fitted weight installed.
Both targets DONE and verified (review-7 R19); every approval was issued before its step, with constants probe-only and forecasts frozen.
Next mechanisms (notes T16.5): underfilled-base bandwidth cap; per-allocation channel phase; graph-predicted preserved axis.
