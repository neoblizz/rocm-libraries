# claude-steer-11 STATUS

Phase: RESEARCH

## Done
- S0 (19:56-20:00 PST): read steer-10 S26-S29, the five phase-11 target specs and practices.md. Pool sampler started
  (1-min, read-only, until 06:15 PST; untracked ~/pt-data/claude-steer-11/pool-use.jsonl). Pool at 19:57: 8/8 GPUs idle,
  no KFD PIDs, all pool locks free.

- S1 (20:05): plan of record (notes/claude-steer-11.md:S1). Finding [V, tools/steer11/abi_census.py]: fp8 types and
  scalar scale ABI must be bound together (79 fp8 files, 23.0 M keys vs 6.13 M in today's 30 files). D1 owners, D2
  panels GA2c/L3/A and primaries, D3 commit-reveal, D4 pool lanes + HOLD rule, D5 deadlines. Sent to add11, cover11,
  eval11 at 20:04-20:05.

- S1 also sent to cpu11 and review-12 (20:05). Smoke at dfcad6a9bee with /dev/dxg hidden: exit 0, 33 suites, 893 passed,
  145 s.
- S2 (20:09): review-12 R1 adopted: frozen Fp = F0 outside f16/bf16 (tools/busyrate9/reduction.py:55-58), so L3's
  primary becomes adopted GA3 price (Fp=F0 on fp8) - zero (D7), optional Fp8 (fp8 array microbenchmark) and PA as
  declared secondaries. R2: GA2c dropped, no fresh GA2 1->2 batch-1 supply (eval11 E2) (D6). Contracts accepted:
  cover11 C1, add11 A1/A2, eval11 E1, cpu11 A. D8: no held-out timing possible before PA/X1 forecasts (~23:30).

## Next
- Check add11's P1 replay and edit record; eval11's A registration (21:45) and my disjointness spot check; cover11's
  X1 progress (23:00); pool idle at each checkpoint.

## Blockers
- None.

## Last-updated
2026-12-17T20:09:33-08:00

Summary:
RESEARCH. S1-S2 out: X1 = fp8 types + scalar scales (79 files, 23.0 M keys; today 30 files, 6.13 M). GA2c dropped (no supply).
L3 primary = adopted GA3 price (Fp=F0 on fp8) vs zero; A (additions, PA) is the first held-out panel; none timed yet.
Kernels covered phase 11: 0 held-out so far (phase-10 baseline 4,394 from 26 of 859 files).
Pool: exposed captures/proofs only until forecasts exist (~23:30); idle % reported at each checkpoint.
No local GPU use (user 19:37); smoke green (33 suites, 893) with /dev/dxg hidden.
