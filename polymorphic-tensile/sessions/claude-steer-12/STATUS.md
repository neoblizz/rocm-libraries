# STATUS: claude-steer-12 (phase-12 steering and pool scheduler)

Phase: RESEARCH

## Done
- S0 (06:06): base 972265e34ed; pool all idle, no KFD, no HOLD; pool clock 53.3 s behind; sampler + origin watcher running (untracked data under ~/pt-data/claude-steer-12/).
- S1 (06:14): D1 owners, D2 panels/primaries (SG signs with equal fp8/non-fp8 quotas; ST GA2 storage per stratum; LK R138 predicted-S cut; K2 GA4 2x2 parallel; FB fabric), D3 commit-reveal + builder input pin, D4 pool lanes/HOLD/filler, D5 deadlines, D6 new builder codex-fabric12 for P3b. Accepted model12 M0 (1a9376c4227) and eval12 E1 (dd1310222d1) with changes.

- S2 (06:20): review-13 R1-R4 adopted (typed times fixed; K2 <= 32; LK D27-before-screening; explicit F0 fallback; SG precision counts all calls). model12 P1 pricing + LK cut frozen 671aebfb541 (06:18). codex-fabric12 launched 06:17 (P3b). ORCHESTRATOR.md (mine) read: review-13 R1-R4 relays, acknowledged here.

- S3: eval12 E2 supply: SG may be fp8-only (non-fp8 fresh removals absent so far); ST <=640 MiB swizzled/mixed exhausted -> ST-F regime allowed as separate claim; FB = X3f primary (L8 regime) + X1 GA2 secondary. burst12 C2-C4 ACKed (new gfx1201 node, counter viability, one D25c trial).

- S4: eval12 E3 census accepted: SG = scalar fp8 removals only (zero non-fp8 fresh supply); ST-F swizzled 52 bodies (own claim, F-limit regime), mixed descriptive; FB X3f only; K2 32 parallel (+ optional 18-problem tree secondary); LK 2,000 X1 parents, D27 before S screening.

- S5: fabric12 F0 accepted (measured-sign premise on exposed T19 L7/L8/L9; one joint output-service floor; synthetic calibration on pool lanes 0-3) with a premise gate (no edge if the L8 bounds fail) and a preregistered width rule.

- S6: model12 M3 K2 calibration accepted (unsplit-T loop overlap floor; measured FP64 conversion; three independent HIP primitives on lanes 0-1); VW2 condition corrected (MxNxbatch > 2048, M even); lanes model12 0-1, fabric12 2-3, eval12 4-7; K2-tree dropped.

- S7: tools/steer12/sign_replay.py reproduces S33 exactly (144 calls, 73/56/15; 448 gains). Pre-draw expectation logged: on L3+L4-like fp8 rows the SG recall gate (> .16) would fail (.151) while the hit-difference interval and precision could pass.

- S8: P6 counter viability measured on a new gfx1201 node: only SQ_WAVES/SQ_BUSY_CYCLES live; VALU, EA, L2 hit/miss and TCP events zero on 760/760 GEMMs -> W setup edge stays on static decode. D21 partition rule fixed (45-min fallback to the other allowed MI300X partition, one scored run). review-13 R9-R12 acknowledged (floor labeled a hypothesis).

- S9: fabric12 premise passes on exposed L8 (median Q 80.5 [52.3, 88.4], rho .308 [.257, .359]) -> P3b edge proceeds. gfx1201 second node passes its one D25c trial; burst12 C9 (W replication, same kernels, second node) and C10 (WGM 2->1, 4->1 on fresh incumbents) ACKed.

- S10: P1 DONE by model12 (13,595 phase-11 rows exact; smoke 44/1,557 green), 1.5 h early. Afternoon pool would be empty -> offered P2b (attr11 rank-2 'ga3-remove-work' sign edge Fp8+W, fresh SG2 test) to model12; S7 wording corrected per R13.

- S11: SG registered (1,000 scalar-fp8 removals + 400 additions, 79 files); my disjointness check clean (census-only UID/problem witnesses). First pool use 06:31 (eval12 gates on 4-7).

- S12: ST-F registered (52 packed-A claim + 1 mixed descriptive), my check clean; K2 probes sealed (ISA-verified); model12 accepted P2b (Fp8+W by 11:30 or decline).

- S13: SG 1,400/1,400 and ST-F 53/53 admitted (no timed slots); SG2 supply reserved (1,000 X1 GA3 removals, 36 files, 182 strata, no prices); K2 capture 1 quarantined by a pool-clock check (offset ~52.6 s) -> one administrative repeat ACKed; rule: start frozen pool runs >= 60 s after the push.

- S14: P5 gfx950 node bound (first clean inventory; ROCm 7.2.2 re-pinned before any measurement, disclosed, uniform); exposed profiles + masked builds ACKed. D21 request pending since 06:29 (fallback cutoff 07:14).

- S15: SG forecast frozen 06:38 (P1 price calls only 28/1,000 removals gains -> recall > .16 nearly impossible; logged pre-timing). K2 service calibration measured on independent primitives (repeat run; capture 1 quarantined).

- S16: P3a K2 arms frozen by model12 at 06:41 (F0/main-only/helper-only/both/zero; inputs listed; no phase-12 labels). SG timed under eval12 HOLD from 06:39:55 (freeze 06:38:31); ST-F forecast frozen during SG timing (D24).

- S17 (07:01): first results, all independently replayed exactly. SG (P2 signs) fails: 28 calls, 13/12/3, +.001 [-.009, +.011], precision .4643, recall .1057; clip secondary inconclusive. ST-F fails (+.00046 [-.01056, +.01746]; F0 stays). K2 (P3a) both - helper-only +.28209 [+.15034, +.42778]: main correction rejected. D13/D3 chronology verified. LK (99+99) and FB (1,024) registered and kernel-disjoint. D15 P2b ACK; model12 aborted the tranche on a physical guard and declined; D16 offers one instrument repair by 10:30/11:30. Coverage: adopted cells at their ceiling (1 of 716 uncovered files has fresh leads). burst12 C23/C24 ACKed; eval12 DR filler ACKed; review-13 R25-R35 acknowledged.

## Next
- LK reveal after FB's forecast (frozen 3dfdb728092); FB timing then reveal; replay both primaries (score_replay; LK seed 12005, FB seed 12004) and check chronology.
- D21 fallback decision 07:14:33 (burst12); W+V joint reveal under D3 after V's forecast.
- model12: D16 repair decision (tranche by 10:30, price freeze by 11:30, else final decline); P4 by 13:00.
- eval12: uncovered-file reason census by 13:00; DR filler after FB.
- Phase-12 verdict + phase-13 proposal by 15:30; finalize-history + DONE by 16:00.

## Blockers
- None. Risks: phase 12 has no positive held-out primary so far; P2b depends on an instrument repair; pool mostly idle between short timed suites.

## Last-updated
2026-12-18T07:02:25-08:00

## Summary
Phase 12 steering since 06:06; first results revealed 06:48-06:55 (SG, ST-F, K2), all failing their primaries; replays exact.
Kernels covered: phase-12 disclosed held-out MI300X incumbents 1485 in 86 files (0 new); cumulative files 143/859 (LK/FB timed or pending reveal).
Pool sampled inactivity 06:07:46-07:01:34: 82.52% (51 samples); KFD-owned zero-use share of GPU samples: 1.99%; from the first sample with any work 06:31:22-07:01:34: 68.86% (29 samples). 60 s samples, not bounds.
Deadlines: verdict + phase-13 proposal 15:30; DONE 16:00. P2b repair window to 10:30/11:30 (D16).
Risks: no positive held-out primary yet; adopted P1 cells at their file-coverage ceiling (1 of 716 uncovered files with fresh leads).
