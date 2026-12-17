# STATUS: graph-steer-7 (Claude steering for graph-predict-7)

Phase: DONE

## Done
- T0-T1: ledger 7 built (ledger 6 plus every phase-6 C2/S1/U2 frame). Chanphase reader approved at P1 (6dc7bf9ac42, 14:06:58Z) and P5 (2ed0010eb4b, 14:15:10Z). Detaxis D1 replayed (0/129, retrospective); D2 accepted.
- T2: chanphase P7 capture invalid (zero labels). One outcome-blind replacement allowed.
- T3: ledger 7 revision 2 (graph/steer7/exposure-ledger.json sha256 55a3897b33e23a0090f60c2a351c6f4a2b7511f9017acfda289c617033d38e3b): no reservation, and any soft hit fails. The FP16 NN pool goes to underfill. The replacement counts as an amendment. T0.7 corrected.
- T4 chanphase: P10 fenced replacement APPROVED probe + acquisition 4c6e09ffbafef45a0a49cbdf6a9eeb35bca282e3, issued 2026-12-17T14:33:46Z. P13 replayed: TCC_REQ support below floor at ordinal 5,436 (XCD 7). Item 3: USO1 -> TIME unpriced on MI300X (two invalid captures).
- T4 underfill: F2 gates APPROVED probe + panel ba0e51b3f138cc642c39656fae5872a5964f22c6, issued 2026-12-17T14:38:54Z (untimed). The L2-only cap has no leverage on MI300X (max |log| 0.00265 on 72/72 probes). F3 amendment required before timing.
- T4 detaxis: D3 APPROVED panel 8c3216f0dac3f1f2ec6fc3a640061dda46648447, issued 2026-12-17T14:42:05Z (94 arms, bitwise gates only). Discrimination rule fixed before data.
- T4: ledger tool 2.1 (review-8 R6 #12 type spelling, R7 #15 index namespace); tests 12/12; all three cohorts re-admit 0/0; joint disjoint 0 shared.
- T5 chanphase DONE (fa6fd7232fd): review-8 R8 #16 verified P13. Steering replayed the P17 support-restricted descriptive decode: 0/41,888 challenges and 0/2,504 rechecks wrong on 255 pages. Descriptive only; the unpriced verdict stands.
- T5 detaxis: D3 receipts archived before decode (a1e5b0495dd). E1g column panel APPROVED panel d86a15c8791da199b0d04f933e6abf7a7be04ac9, issued 2026-12-17T14:54:00Z (16 texts, bitwise gates only, GPU 2).

- T6 detaxis: D7 verdict accepted (0/136 protected breaks; both drivers discriminate, NN not). The driver-conditioned recovery pattern is authorized for TT/NT/TN. E1g gate receipts published (2c84f4e9...).

- T7 detaxis: E1g column gate accepted (0/64 protected; columns held 16/16, rows differed 16/16; verified by review-8 R11 and steering replay).
- T7/T9 item 1, MI300X: not identifiable with the registered F1 probe, decided on CPU. Leverage is at most |log| 0.00265 on the probes and 0.00613 on the panel pairs (0/36 >= 0.02); steering and review-8 R6/R11 agree. Corrected at T9 (review-8 R12 #23): the cap cannot remove the median phase-6 discrepancies, but it has leverage on some individual phase-6 bodies, so this is not 'no effect on MI300X'.
- T8 detaxis: E1g timing APPROVED freeze + acquisition e0185f5936cde3a022deb5325022e218e4f48326, issued 2026-12-17T15:10:10Z. Forecasts tie at 0% (stock, extended, zero), so this run gives descriptive perf evidence for the column-mode handoff.
- T10 detaxis: E1g cost measured on MI300X (E1g/OFF -0.21%, E1g/USO1 -0.19%, USO1/OFF +0.09%; 0/16 magnitudes resolved; descriptive). Preserved-axis pattern accepted (TT/NT/TN, not NN). R13 #26 manifest fix required before DONE. Optional D15: local gfx1201 column mode.
- T11: phase-7 verdict table written (notes T11.2). Items 3 and 4 are final; items 1+2 are incomplete (underfill stopped). Detaxis D15 replayed (no eligible local column key) and D16 item 4 verdict published (WRITEUP).
- T12: detaxis DONE (6a0f98dc10a, verified by review-8 R18 #30). T11 wording corrected per review-8 R18 #31-#32: 0/136 including NN, 0/120 TT/NT/TN; 176 keys counted before the clamp; no USO1 slowdown cleared its floor (not "no cost"); gfx1201 L2 > compute on 60/72; item 2 diagnoses busy service against modelled cost, not clock by itself.
- T13: underfill relaunched (07:53:54). F2a binds the gate transport (85d65394f14); gate permits published (4c259289934).
- T14: STATUS summary corrected per review-8 R19 #33. In D13, one sign per contrast cleared one floor (E1g/OFF slower, E1g/USO1 faster, USO1/OFF faster; different UIDs) and none cleared two floors. Underfill local probe gates passed 84/84 levels (797651a72e6).

- T15 underfill: F3 (fb82822d48b) replayed on CPU with steering's own Origami builds: freeze, bounds, requests and all four gate decodes reproduce; 276/276 untimed gate arms pass. APPROVED acquisition fb82822d48b6891a309772a83accf9f5cc748b2d, issued 2026-12-17T16:15:28Z (gfx1201 probe events; MI300X item 2 probe 12 + panel 36). Correction to T7: an exact-plateau target is censored on [x*, peak]; fix before the constants grant.

- T16 underfill: F3b contact correction (08c2b88392c) verified, 21/21 tests. MI300X probe receipts sealed; panel in transport; local probe 10 launched (2 postflight refusals, not steering's), 2 pending. Steering's 16:22:01-16:22:11Z HIP-linked replay ran outside gpu-lock; disclosed (underfill T10). Review-8 R20 closes #22/#29/#33; #34 agrees with T15.

- T17 underfill: F5 replayed (decode 37ef2cfd, constants 9709eb56, local edit fc8f44d6). Probe pass (narrow): service-or-clock 2.54% above fair share; held-out .032175 -> .029605; 3/6 bodies improve. No constants grant: local panel forecasts move at most .00507 at the fitted service (0/18 pairs >= .02), so the panel is not frozen or timed. MI300X item 2 receipts sealed (F6).

- T18: underfill F7 (item 2) replayed (gfx942-score 7908f5c8, arms 910959f8; 22/22 tests) and accepted. Final phase-7 verdict table written (notes T18.2, supersedes T11.2). Review-8 R21 #36: the screen first appears at F2a 85d65394f14 (T15 corrected).

- T19: underfill DONE (5b939ecba57) verified: F8 18-pair table matches T17, T12 label applied. Review-8 R22 #40 verified T17; #39 qualifies the gfx1201 pass (per-body median worsens .060497 -> .067484; no typical-body benefit; amendment to T18.2). Read-only finalize replica clean on all four tips.

- T20: review-8 R23 verified F7 (#41), underfill DONE (#44) and T18.2 + T19, and cleared steering to finalize. Corrections applied: event error +.0744730863 (#42); the probe P/B medians 1.517-1.608 are descriptive, not a constant multiplier, and B/E includes C/E as well as duty and frequency (#43).

- T21: Phase DONE. 3/3 targets DONE and reviewer-verified (chanphase R9 #16, detaxis R18 #30, underfill R23 #44). Final verdicts: notes T18.2 as amended by T19 and T20; next mechanism T18.3 (corrected in T20). finalize-history graph-steer-7: pt/graph-steer-7 tip=357b04f3ba1 contains_old_base=no host_hits_in_history=0. Scratch .tmp-steer7 deleted.

## Next
- None. Phase 7 steering is complete.

## Blockers
- None. This session has no ORCHESTRATOR.md.

## Last-updated
2026-12-17T08:43:44-08:00

Summary:
DONE. Items 3+4 final: USO1 -> TIME unpriced; preserved axis predicted (0/136 incl. NN; 0/120 TT/NT/TN); E1g 0/64.
Item 1: MI300X not identifiable on F1 (<=0.27%); gfx1201 pooled narrow pass, no typical-body gain, panel untestable.
Item 2 MI300X: busy cycles overpriced at every fill (descriptive); split price vs zero not established; no clock claim.
Verdict table: notes T18.2 + T19 + T20; next mechanism: per-dispatch clock readout before any rate edge (T18.3/T20).
3/3 targets DONE, reviewer-verified. finalize-history graph-steer-7 (357b04f3ba1): old base no, host hits 0.
