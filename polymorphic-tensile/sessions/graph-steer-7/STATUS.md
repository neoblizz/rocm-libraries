# STATUS: graph-steer-7 (Claude steering for graph-predict-7)

Phase: RESEARCH

## Done
- T0 (notes/claude-steer-7.md): ledger 7 built and tested (tools/steer7, 10/10; graph/steer7/exposure-ledger.json sha256 d8415bec...). It adds every phase-6 splitcost C2/S1 and usotail U2 frame (187 C rows, 41 source-only problems, 46 U rows, aliases, bodies) to ledger 6; matches review-8 R1 #1 (97 bodies, 274 problems). Reserved tier: 40 untimed U2 rows for item 3 only.
- chanphase P1 reader: APPROVED probe + acquisition 6dc7bf9ac42c00d5f6d32d1e7c1673358a4b66c0, issued 2026-12-17T14:06:58Z (no GEMM, no timing; CPU checks 8/8, registration re-encodes byte-identically).
- T1: chanphase P5 (ABI rebuild, pre-READY refusal) APPROVED probe + acquisition 2ed0010eb4bd8fdcdabece915233b145b0685306, issued 2026-12-17T14:15:10Z; detaxis D1 replayed (129 tested, 0 violations); D2 selection rule accepted with panel conditions; review-8 R3 #5 adopted for underfill.
- T0 steering written to underfill (cap form, out-of-fold stop rule, same-block cycles for arm identification, H1 then H2), detaxis (cross layout x driver, single-start stratum, column-mode MI300X check) and chanphase ORCHESTRATOR.md.

## Next
- Announce ledger 7 (commit SHA + sha256) to all targets; screen their registrations; approve probes/panels as they land.
- Replay detaxis D1 on CPU; read review-8 each round.

## Blockers
- None. No ORCHESTRATOR.md for this session.

## Last-updated
2026-12-17T06:17:33-08:00

Summary:
Phase 7 steering: ledger 7 published (22a3ab2d44c, sha256 d8415bec...); 40 untimed U2 rows reserved for item 3.
chanphase: reader approved twice (P1 spent by a pre-READY glibc refusal; P5 at 2ed0010eb4b, 14:15:10Z).
detaxis: D1 replayed 0/129 violations (retrospective); D2 crossed-driver design accepted; panel grant pending.
underfill: building FP16 NN gfx942 pool; T0/T2 set cap form, out-of-fold stop rule, cap-sensitive minimum.
No verdicts yet. Local GPU: underfill gfx1201 probe first.
