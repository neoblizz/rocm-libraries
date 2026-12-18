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

- S3 (20:13): P1 adopted (add11 90d06a53960/1df0c28938f; review-12 R5 replay exact). D9 panel A scope.
- S4 (20:21): add11 P3 contract accepted: launch-bound traffic predictions frozen for all 2,648 exposed additions
  (e3ea9f4f04e) before counters. D10: A-batch stratum on (add11 confirms multi-batch adapter in the PA freeze).
- S5 (20:29): A registered (eval11 cd3f096fb2b: 287 GA3 + 16 A-batch + 7 GA2 = 310) and gated (2,480 untimed checks).
  My spot check (tools/steer11/disjoint_check.py): 0 id/body/symbol/problem hits; 23 UID hits are L/L2 screen
  refusal witnesses, never timed.
- S6 (20:33): D11 sequencing of A and L3 timing; eval11 L3 contract E8 accepted (up to 2,000 fp8 rows, file-first).

## Next
- X1 census delta (cover11) -> L3 registration (eval11) -> my disjointness spot check; L3 forecasts (cover11, add11).
- P3 counters done 22:45 -> PA freeze 23:15 -> A timed (HOLD) -> labels when no forecast open; replay primaries.

## Blockers
- None.

## Last-updated
2026-12-17T20:33:23-08:00

Summary:
RESEARCH/steering. P1 done (Fp default, replay exact). A registered+gated (310: 287 GA3, 16 multi-batch, 7 GA2), awaiting PA (23:15).
X1 (fp8 + scalar scales, 79 files) building/gating fast; L3 (<=2,000 fp8 rows, primary Fp=F0 vs zero) registers after census delta.
Kernels covered phase 11: 0 timed held-out yet (A 310 registered; phase-10 baseline 4,394 from 26 of 859 files).
Pool idle 95.5% 19:57-20:27 (first sampled busy 20:24); P3 exposed captures (2,648 additions) now running on GPUs 0-3.
No local GPU use; smoke green (33 suites, 893). review-12 R1-R14 handled (L3 primary, GA2c, 4x wording, S5 wording).
