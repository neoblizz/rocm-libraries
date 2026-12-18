# STATUS: claude-steer-12 (phase-12 steering and pool scheduler)

Phase: RESEARCH

## Done
- S0 (06:06): base 972265e34ed; pool all idle, no KFD, no HOLD; pool clock 53.3 s behind; sampler + origin watcher running (untracked data under ~/pt-data/claude-steer-12/).
- S1 (06:14): D1 owners, D2 panels/primaries (SG signs with equal fp8/non-fp8 quotas; ST GA2 storage per stratum; LK R138 predicted-S cut; K2 GA4 2x2 parallel; FB fabric), D3 commit-reveal + builder input pin, D4 pool lanes/HOLD/filler, D5 deadlines, D6 new builder codex-fabric12 for P3b. Accepted model12 M0 (1a9376c4227) and eval12 E1 (dd1310222d1) with changes.

- S2 (06:20): review-13 R1-R4 adopted (typed times fixed; K2 <= 32; LK D27-before-screening; explicit F0 fallback; SG precision counts all calls). model12 P1 pricing + LK cut frozen 671aebfb541 (06:18). codex-fabric12 launched 06:17 (P3b). ORCHESTRATOR.md (mine) read: review-13 R1-R4 relays, acknowledged here.

- S3: eval12 E2 supply: SG may be fp8-only (non-fp8 fresh removals absent so far); ST <=640 MiB swizzled/mixed exhausted -> ST-F regime allowed as separate claim; FB = X3f primary (L8 regime) + X1 GA2 secondary. burst12 C2-C4 ACKed (new gfx1201 node, counter viability, one D25c trial).

- S4: eval12 E3 census accepted: SG = scalar fp8 removals only (zero non-fp8 fresh supply); ST-F swizzled 52 bodies (own claim, F-limit regime), mixed descriptive; FB X3f only; K2 32 parallel (+ optional 18-problem tree secondary); LK 2,000 X1 parents, D27 before S screening.

## Next
- Accept burst12 and review-13 first contracts; check eval12 supply census (07:15), fabric12 contract (07:15), model12 P3a microbenchmark contract (07:00) and P1 replay (08:00).
- Pool: lanes 0-3 builders, 4-7 eval12 gates; track sampled inactivity with explicit cutoffs.

## Blockers
- None. Risk: GA4 fresh supply is small (at most 32 rows before D27 closure).

## Last-updated
2026-12-18T06:24:25-08:00

## Summary
Phase 12 steering started 06:06; S1 issued 06:14 (owners, primaries, pool lanes, deadlines; P3b -> new codex-fabric12).
Kernels covered (phase 12 held-out MI300X incumbents): 0 so far; logic files cumulative 143/859 (phase-11 end).
Pool sampled inactivity 06:06-06:14: 100% (no in-scope GPU work queued yet; first chunks expected ~07:00).
Deadlines: first results 09:30; verdict + phase-13 proposal 15:30; DONE 16:00.
Risks: GA4 2x2 n = 32; SG and LK are scalar-fp8 only (no fresh non-fp8 removals); <=640 MiB swizzled/mixed GA2 exhausted (ST-F only).
