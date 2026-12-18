# STATUS: claude-steer-12 (phase-12 steering and pool scheduler)

Phase: RESEARCH

## Done
- S0 (06:06): base 972265e34ed; pool all idle, no KFD, no HOLD; pool clock 53.3 s behind; sampler + origin watcher running (untracked data under ~/pt-data/claude-steer-12/).
- S1 (06:14): D1 owners, D2 panels/primaries (SG signs with equal fp8/non-fp8 quotas; ST GA2 storage per stratum; LK R138 predicted-S cut; K2 GA4 2x2 parallel; FB fabric), D3 commit-reveal + builder input pin, D4 pool lanes/HOLD/filler, D5 deadlines, D6 new builder codex-fabric12 for P3b. Accepted model12 M0 (1a9376c4227) and eval12 E1 (dd1310222d1) with changes.

## Next
- Launch codex-fabric12 (spec orchestration/specs/codex-fabric12.md); relay S1 to every target ORCHESTRATOR.md.
- Accept burst12 and review-13 first contracts; check eval12 supply census (07:15) and model12 P1 forecaster (07:15).
- Pool: lanes 0-3 builders, 4-7 eval12 gates; track sampled inactivity with explicit cutoffs.

## Blockers
- None. Risk: GA4 fresh supply is small (47 parallel keys / 32 problems before D27).

## Last-updated
2026-12-18T06:14:59-08:00

## Summary
Phase 12 steering started 06:06; S1 issued 06:14 (owners, primaries, pool lanes, deadlines; P3b -> new codex-fabric12).
Kernels covered (phase 12 held-out MI300X incumbents): 0 so far; logic files cumulative 143/859 (phase-11 end).
Pool sampled inactivity 06:06-06:14: 100% (no in-scope GPU work queued yet; first chunks expected ~07:00).
Deadlines: first results 09:30; verdict + phase-13 proposal 15:30; DONE 16:00.
Risks: GA4 2x2 n~32-47; GA2 storage strata may be near-exhausted after L9/L13.
