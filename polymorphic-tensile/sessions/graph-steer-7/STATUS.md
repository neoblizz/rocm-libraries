# STATUS: graph-steer-7 (Claude steering for graph-predict-7)

Phase: RESEARCH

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

## Next
- Underfill: review F3 (leverage floor, both-boundary stop, panel bounds, item 2 per-arm cycles, estimator test), then the acquisition grant.
- Detaxis: E1g decode (after the R9 #17 consistency check), the recovery pattern and handoff note, then the E1g timing freeze grant.
- Underfill: no push since F2 (06:26:56); gates and F3 expected.

## Blockers
- None. This session has no ORCHESTRATOR.md.

## Last-updated
2026-12-17T06:59:13-08:00

Summary:
Ledger 7 revision 2 (55a3897b...), tool 2.1: no reservation; any soft hit fails; HHS/BBS normalized.
chanphase DONE: USO1 -> TIME unpriced on MI300X (two invalid captures); descriptive P17 0/41,888 wrong (law intact).
detaxis: D3 PASS (0/136 protected; both drivers discriminate); pattern authorized (not NN); E1g gates decoding.
underfill: gates approved but not yet run; the MI300X L2 cap has no leverage; F3 + item 2 cycles per arm expected.
1/3 targets DONE. GPUs: 2 detaxis; 0 and local idle (underfill asked to run its gates); GPU 1 free.
