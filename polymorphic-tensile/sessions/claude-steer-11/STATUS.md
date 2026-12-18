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

- S7 (20:40): cpu11 DONE accepted (9c3ef857160, review-12 R15). D12: fp8 pressure clock (Fp-reuse as an L3 secondary;
  Fp8 measured profile as L4's primary if on origin before L4 registers). D13 (20:46): L4 only after A/L3 labels.
  review-12 R16 guard gaps relayed 20:48 (exact fp8 profile binding, delta round-trip, both L3 forecasters mandatory).
- S8 (20:56): P3 census captured 2 h early (add11 ed26ddb0dcc, 2,626 valid of 2,648). PA and P4 D/R preregistered.
  X1 closed (cover11 dcde717abdf, 928/928 proofs; 109 files, 29.1 M keys source ceiling).
- S9 (21:10): ACK orchestrator 20:58 USER DIRECTIVE: local gfx1201 GPU available again under gpu-lock, MI300X stays
  primary. Relayed to all five targets 21:10:08 (they had not received it). D14 gfx1201 track P6b: G1 forced-split
  transfer to gfx1201 -> add11 (builder) + eval11 (panel GF, seed 11007, local timing under gpu-lock, P7); W (cpu11's
  WGM same-body shadow arm) needs a cpu11 relaunch. D15: time A now (pool 0/8 busy 21:07-21:09). E16 accepted:
  L5 = X2v (seed 11005), L6 = X2i (seed 11006), registered with L4 after A/L3 labels.
- S9.1 (21:12): both L3 forecasts on origin (add11 PA 9bc3180e86c, cover11 7ba41fb4d25; review-12 R21 rebuilt both);
  the joint-HOLD note was overtaken (eval11 had timed A alone, digest 294550af706 at 21:11:23; L3 gets its own HOLD); fp8 microbenchmark right after it; labels when no forecast is open. L3 gated with 16,000
  untimed checks (11e8832f1e69); my spot check and review-12 R19: 0 kernel-identity hits.

## Next
- Verify A+L3 HOLD chronology (freezes first seen 20:55:47, 21:09:17, 21:10:59 on my watcher) and label hashes; after
  release, replay the primaries (A: GA3 PA - Fp; L3: Fp(=F0) - zero on GA3) independently.
- fp8 microbenchmark -> L4/L5/L6 registration -> my disjointness check -> forecasts -> one HOLD.
- gfx1201: G1 census/contract (add11) -> GF registration (eval11) -> local timing. W if cpu11 is relaunched.
- Phase-11 verdict and phase-12 proposal in notes by 05:30; finalize-history; DONE by 06:00.

## Blockers
- None. Orchestrator action requested: relaunch codex-cpu11 for W (see Summary).

## Last-updated
2026-12-17T21:12:31-08:00

Summary:
RESEARCH/steering. A (310) timed 21:1x, label hash committed (294550af706); L3 (2,000 fp8 rows, 79 new files) frozen by both peers, timing next.
Kernels covered phase 11: 0 timed yet; 2,310 registered (A 310 from the 30-file interface, L3 2,000 from 79 files); phase 10 4,394 from 26/859.
Pool idle 71.5% since 19:57, 56.6% since 20:27; queue: A+L3 timing, fp8 microbench, X2 gates, L4-L6. Local GPU back (user 20:58): ACK+relayed.
REQUEST orchestrator: relaunch codex-cpu11 for gfx1201 W (WGM shadow arm; steering in its ORCHESTRATOR S9). add11 runs gfx1201 G1 meanwhile.
