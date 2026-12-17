# graph-steer-6 STATUS

Phase: RESEARCH

## Done
- T0 (04:16 PST): read graph-steer-6, graph-predict-6, graph-origami (Scope and roles), _common, target specs, steer-5 T0/T42-T48, splitx/demand notes, review-7 R1-R2.
- Ledger 6 at d9871fcac46 (sha256 918d7ca3...0780cc): ledger 5 + kstart K1/K5 frames (27 rows incl. 9 unacquired, aliases, bodies) + splitx B20 crosswalk as hard keys; 11/11 tests; byte-identical rebuild; contains every review-7 union key except release-scoped gfx942 indices (matched by UID/symbol/body).
- splitcost C2 d6719b7c22e: ledger-6 admit 122/122 + 94/94 clean; probe/test disjoint. APPROVED probe + panel (design + untimed gates only), issued 2026-12-17T12:16:03Z. Conditions: probe forecasts, gfx1201 first, LOBO check, coverage table, term-off identity, H2 = ext+cost minus ext in fixed sequence.
- usotail U2 619fe78f46d: admit 8/8, 32/32, 6/6 clean; disjoint from splitcost. APPROVED panel (untimed gates only), issued 12:16:03Z. U0 determinism fact accepted as scoped. Probe NOT approved: U3 needs contention counters (totals cannot see lockstep camping), padded-ld 2x2 necessity control, varying structural predictor.
- No ORCHESTRATOR.md for graph-steer-6 yet. Reviewer review-7 R1-R2 read (R1 #1 is covered by ledger 6).

## Next
- Watch for splitcost probe forecasts (gfx1201 first) -> acquisition approval; usotail U3 -> probe/acquisition approval.
- Check untimed gate receipts as they land; keep the local GPU busy.

## Blockers
- None.

## Last-updated
2026-12-17T04:17:59-08:00

Summary:
T0 04:16: ledger 6 (d9871fcac46) published; both targets' frames pass it with 0 hits and are mutually disjoint.
splitcost: APPROVED probe+panel d6719b7c22e (untimed only); H2 ext+cost vs ext added at freeze.
usotail: APPROVED panel 619fe78f46d (untimed only); U3 required (contention counters, padded-ld 2x2, predictor).
No timing approved yet; local GPU: both targets told to run gfx1201 first.
Reviewer review-7 R1-R2 addressed via ledger 6 and the T0 conditions.
