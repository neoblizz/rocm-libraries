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

- S18 (07:23): owner escalation (07:03/07:05, my ORCHESTRATOR.md) acknowledged and acted on. Launched codex-sweep12p (pool coverage), codex-sweep12s (Slurm MI300X coverage), codex-cov12 (coverage builder) and codex-harness12 (harness upgrade); disk 85 -> 58 GB. D17 (mechanical-forecast reveals), D18 (shared registration lock, alias-level exclusivity, per-node Slurm primaries; review-13 R43-R45), D19 (adopt the LK-regime F2+GA3 and the FB fabric edge for the next forecaster; LK replication secondary in the sweeps). Idle watchdog running (ALERT: POOL_IDLE / SLURM_IDLE). LK long passes (-.0905 [-.1236, -.0668]) and FB passes (-.0103 [-.0135, -.0055]), both replayed exactly. DR drift is small (+.0001 signed). P2b final decline; model12 and fabric12 DONE. review-13 R36-R46 acknowledged.

- S19 (07:33): sweep P01/P02 pass (P1 - zero -.315, -.335; replayed exactly); supply in bindable classes, not scheduling, now limits the pool; cov12 froze X4e/X4p bindings for 7 uncovered Equality files and a fixed rule for the 311 unkeyed files; Slurm arrays pending; filler F1 (exposed counters) preregistration requested; review-13 R50-R54 acknowledged.

- S20 (07:43): watchdog ALERT: POOL_IDLE (07:26-07:36 pool clock) acted on: sweep12p pipelines larger mixed batches and starts F1 now as a preemptible exposed-counter filler (preregistered be58f6bd2a0); sweep12s released all unclaimed files to the pool. P03/P04 primaries and D19 batches (n=25, 41; descriptive) replayed exactly. cov12 C5 ACKed as kernel coverage only; C4 lists frozen 188dae4fb64. M3000108 ACKed as its own stratum, tightened per review-13 R57. P5 resume ACKed under the R54 closure. harness12 DONE, history clean; audit lists five rules the slim template drops (owner merge). review-13 R55-R57 acknowledged.

- S21 (07:51): P05/P06 replayed exactly (-.348, -.374); D19 batches checked with my own plan-row eligibility filter (105 eligible rows; decisive only at 15:00); review-13 R60 (X2 GA3 out of D19, X2i uses Fp) relayed. Files 149/859 (P05 +6 Equality). Coverage ceiling: 296 files unreachable here (180 CU-count, 100 StreamK skipped by default selection per ExactLogicLibrary.hpp:88,114,203,309, 16 Experimental) and 39 grouped FreeSize need new tooling: at most 524 reachable; 400 today unlikely. Pool idle since 07:05 58.61%; > 60% busy unattainable with microsecond timing. review-13 R60-R61 acknowledged.

- S22 (08:08): owner SLA (07:52) and no-filler clarification (07:58) acted on: generic F1 queue stopped (2c6f9063047); sweep12s admitted an all-complete M3000108 node on the other allowed cluster as its own stratum and started S01 (08:04), with S02 (X1-F) queued; codex-cov12b (unreleased, then side-output pricing) launched 07:59 and codex-sign12 (sign mechanism, SG2 test) 08:06; P07/P08 replayed exactly; files 150/859; coverage ceiling about 229 under current rules and tools (cov12 C4/C4-W/C12/C14 +0); corrections per review-13 R64; review-13 R62-R76 acknowledged.

- S23 (08:10): harness12 restorations ready: handoff/harness12-restorations.patch applies cleanly to harness12's _common.md (no retuning or brute force; substitution only as a baseline; explicit secret-file list; two-track gfx1201 line with timing and Origami-prediction clauses separated; never claim unmeasured results); S20 audit item 4 wording corrected.

- S24 (08:14): P09 (1,024 X1-F) replayed exactly (-.094); D19 batch n=176 descriptive (322 cumulative); P09 active window 60.7% busy, so earlier 19-31% windows were not a ceiling (R64). Fresh pool supply exhausted after P14; no filler. Ceiling corrected to 222 files (320 with output prices) per review-13 R80. R77-R81 relayed (Slurm D19 cutoff, fp8/bf8 predicate; sign12 paired net by integer subtraction).

- S25 (08:22): P10 replayed exactly (-.046, 1,024 X1-F); S01, the first Slurm stratum (an M3000108 node on the alternate cluster), replayed exactly (P1 - zero -.281, 1,200); D19 eligible rows 565 pool + 16 Slurm, descriptive until 15:00; panel_replay reads sweep12s's prices layout.

- S26 (08:34): P11-P14 and Slurm S02 replayed exactly (all pass vs zero; gain calls 0/18, 0/24, 0/39); D19 eligible rows 779 pool + 210 Slurm node (descriptive); the pool has drained all frozen held-out batches and waits for new bindings (cov12 X3 Equality, cov12b unreleased, sign12 SG2), with no filler; review-13 R90 relayed to sign12, R90-R94 acknowledged.

- S27 (08:46): S03 (Slurm, -.321, 1 win of 15 gain calls) and P15 (cov12's X3 Equality release, 16 rows, 4 files, -.085) replayed exactly; files 154/859; kernels 35,828 pool + 3,600 Slurm = 39,428; P1 sign failures decomposed over 19,041 revealed sweep rows (additions 330 calls/3 wins; removals .415 precision; GA2 removal gains 139 with 2 calls), descriptive only and relayed to sign12 as diagnosis; outputs ceiling 320 is an upper bound (0 bindable output files today); review-13 R101-R104 acknowledged.

- S28-S29 (08:51-08:52): D28 preregistered (X1 GA2 additions, F2+GA3 vs P1, fresh Slurm rows from S06, seed 12298, decisive at the 15:00 publication if n >= 32) from an exposed pattern (-.045 to -.051 in S01/S03/S04); S04 replayed exactly (-.347, 0/22 gain calls); sign_cells.py fixed to join labels and prices (matches every score file); denominators corrected per review-13 R112.

- S30-S32 (08:54-09:01): D28b (optional FB fabric replication on fresh Slurm X3f rows) preregistered; R117 tightenings accepted; codex-ga2r12 launched (GA2-removal mechanism on exposed rows, phase-13 candidate by 13:30, DONE 15:30); cov12 DONE verified (finalize replica clean).

- S33 (09:02): P16 singleton (one B3 FNUZ Equality first pass; descriptive only) -> 155/859 files, 40,629 distinct first passes; S06 (886 X1, 674 potential D28 rows) and S07 (160 X3f, D28b only if both fabric arms are frozen) registered; sign_cells skips declared singletons.

- S34 (09:05): owner 09:03 direction acknowledged (15:30 verdict = crisp conclusion + coverage envelope; phase 13 = one integrated product: pure analytical where proven vs graph screen + fast verification, handoff patches, gfx1260 path). Exposed design evidence: ranking removals by P1 and verifying the top 50% captures 95% of removal gains (3.7% of all candidate edits); additions hold 1.4% of gain size.


- S35-S36 (09:07-09:09): D29 (SG2 screen concentration: the share of resolved gains in the top half by frozen P1; seed 12008), D29b (fresh Slurm additions: resolved-gain rate with an exact 97.5% bound < .01, per node) and D29c (P1 vs a no-fit M*N area ranking at a 20% budget; seed 12009) were preregistered with a frozen scorer before SG2 registration. S34 numbers were corrected per review-13 R128-R131.

- S37 (09:13): D29/D29b scope pinned per review-13 R132, before any SG2 or Slurm timing. S05 is included. The scorer requires explicit P1 and exact plan order, reports "untestable" without gains, and discloses discarded draws.

- S38 (09:20): SG2 authorized at 09:16 (sign12 G2 sealed 09:06:18, no model change; pool idle since 09:04). D29b node groups pinned: S05/06/08/09 on one binding, n 1,100, pass iff x <= 4; S07 descriptive. cov12b B5 credited under D13 (R138). Product integration facts: all 20,258 revealed rows sit on custom-GSU kernels; verification runs through hipblaslt-bench --splitk without a rebuild; tuning rows carry no GSU/WGM column. review-13 R132-R139 acknowledged; the owner's 09:03 direction is in progress.

- S39-S40 (09:24-09:28): E1 preregistered and pinned per review-13 R141. It asks whether the shipped library's split-K path (`hipblaslt-bench --solution_index --splitk`) reproduces the research labels: 272 exposed pool pairs (all 136 resolved gains plus a seed-12010 loss draw, `b12ea63e990f`). An identity witness is required, and the run passes iff >= 255/272 agree. sweep12p runs it after SG2 and reports by 13:30 ("not feasible" by 11:30 is allowed).

- S41 (09:31): SG2 revealed and replayed exactly. P1+S fails the sign primary: -.002 [-.007, +.003], 2 wins / 4 losses / 3 unresolved of 9 calls, recall .0286. Paired vs P1 +.002 [-.011, +.015], and its magnitude is worse (+.0686). D29 passes (70/70 gains in P1's top half) and D29c passes (20% budget: P1 67/70 vs area 30/70). Post hoc, a no-fit queue (natural GSU, then M*N) matches P1 (68/70), so the graph is not shown to be needed for screening. Kernels 41,629.

- S42-S44 (09:34-09:45): coverage envelope recomputed (`tools/steer12/envelope.py`: 704 uncovered by first reason). E1 judged feasible: pinned release roots, a hooked-loader witness and 272/272 archives. Its timing conventions are pinned (R156). S05 and S06 replayed exactly: S05 adds 3 Equality files (158/859). D28 replicated on fresh S06 rows, F2+GA3 - P1 -.049 [-.061, -.038], decisive at 15:00. D29b stands at n 898 with 0 gains. sign12 DONE verified (finalize replica clean).

- S45-S49 (09:46-09:58): E1 failed as preregistered by an execution error: the frozen argv passed a value to the `--use_gpu_timer` switch, and nothing was measured. E1b was authorized as a new record with the corrected argv and the same rules. D30 moved S07's 160 unstarted rows to the pool as P18. S08/S09 replayed exactly (kernels 42,729). On current publications D28b does not replicate (fabric - F2+GA3 -.005 [-.021, +.001]), and D29b passes: 2 gains in 1,100, upper bound .0066. Both are final at 15:00. Cumulative D19 is descriptive (pool -.053, Slurm -.040).
- S50 (10:13): Orchestrator check-in 09:57 acknowledged. D31: no HOLD while E1b runs (R174). D32: E1b stopped after 16 complete pairs when its local controller ended without a receipt. The 16 pairs stand; P18 is timed first; E1b then resumes at pair 16 with 4-pair windows and a detached controller, and any further stop ends the run. Directive 2 has no real work to run: S08/S09 already ran on the alternate node, Slurm supply is released, and D21's M3000100 binding excludes that node. The pool idles for lack of supply, not capacity. Q1 (P1 vs the structural queue per machine, exposed, descriptive) pre-specified with its tool before running. S41's pooled pool+Slurm queue table is superseded by per-machine figures.
- S51 (10:15): Q1 per machine (exposed, descriptive): at a 10% budget P1 - queue is +.008 [-.090, +.079] on pool P01-P16, -.057 [-.189, +.097] on SG2 and -.048 [-.194, +.037] on the alternate Slurm node; at 20% the queue captures more in all three. P1 does not out-rank the no-fit structural queue on GSU removals anywhere. P18 replayed exactly (P1 - zero -.542 [-.603, -.331]; 160 X3f GA2 additions, 0 resolved gains). Kernels 42,889; files 158/859.
- S52 (10:18): `tools/steer12/final1500.sh` fixes the 15:00 replays (D19 pool and Slurm node, D28, D28b, D29b) in advance; its dry run on current tips matches S44-S49 exactly. Per-machine P1 gain calls through P18/S09: pool 21 wins / 329 calls, Slurm node 17 / 129 (additions 4 of 376).
- S53 (10:21): H1's frozen probe refused at 10:16 (cause not established; S54), so H1 gets one attempt when E1b ends and P17 timed waits up to 6 minutes for it. Envelope unions Slurm coverage: 158 covered of 368 in-scope files (491 hold no default MI300X SPX incumbent: FreeSize 195, CU 180, Stream-K 100, Experimental 16). Repeat labels reproduce (pool gains 16/16, non-gains 1,553/1,569; Slurm 3/3, 595/598).
- S54 (10:47): D33: no HIP process on the pool until E1b exits, because every E1b window needs GPU 0 to read idle; cov12b's b9g gate ran during E1b at 10:38-10:42 and E1b survived. S53 corrected: E1b owns KFD on GPU 0 only, and the cause of H1's 10:16 refusal is not established.
- S55 (10:48): D34 approves P19, a descriptive singleton for cov12b's B9e odd Half gradient-B row (seed 12119, no claims beyond |ln| error), queued after E1b, H1 and P17. D35: sweep12s's S29 B3 allocation-bound offer, left unregistered since about 09:35, becomes P20 (descriptive singleton, seed 12120).
- S56 (11:07): owner go-ahead (10:47/10:50) acknowledged; phase 13 launched now. Phase-12 wind-down sent: sweep12p finishes E1b then closes (P17/P19/P20/H1 withdrawn); sweep12s, ga2r12, cov12b and burst12 close (burst12 DONE 11:07; sweep12s final decisions at 10:57; ga2r12 closed 10:57). pt/phase13-product bc8f6349532 (CONTRACT.md + three specs) cut from e08c461685e; codex-p13-tensile, codex-p13-origami and codex-p13-cli launched on pt/p13-* by 11:06 (CPU only). harness12-restorations.patch not applied: it targets the unmerged slim template; the base _common.md already has the rules. Disk 50 GB.
- S57 (11:19): E1b ends with no verdict: the runner stopped at 184/272 (exit 141, plausibly SIGPIPE), and the frozen identity parser refused all 184 completed pairs (spaced custom-tuning names, '; '-joined kernel names), so the bench path's label equivalence remains untested. The lessons are now Track C requirements, and E1c (the product verifier on E1's 272-pair roster) is planned after M2. Decisive replays at the closing publications match each sweep's own decision files: D19 pool -.05257 and Slurm node -.04039 pass, D28 -.04935 passes, D28b -.00483 [-.02118, +.00138] inconclusive, D29b 2/1,100 passes. sweep12p, sweep12s, cov12b, burst12 and ga2r12 DONE with clean history.
## Next
- Phase 13 (owner 10:47, EOD today): steer and integrate the three tracks (A tensile, B origami, C cli) per `phase13/CONTRACT.md`; merge candidates into pt/phase13-product only after review-13 checks; milestones M1 12:30, M2 15:00, M3 17:30 (end-to-end CLI dry run on a real gfx942 logic file), EOD 18:30.
- Phase 12 close-out: all wind-downs DONE and verified (S57). At 15:00, recheck that the sweep tips have not moved (ba0e25cf448, cde917b2e15); the decisive values are already final (S57).
- E1c: preregister after Track C's M2 (product bench verifier on E1's 272-pair roster, eight lanes, >= 255/272), then authorize pool timing.
- 15:30: phase-12 verdict (S-V) from verdict-draft.md, with the phase-13 product architecture as launched (S-P).
- EOD: integration summary (hipblaslt-pr-quality guidance; no PR without owner approval); finalize-history; DONE.
## Blockers
- Owner decision: of the 180 CU-count files, only 28 match an MI300X partition mode: 21 need CPX (38 CU) and 7 need DPX (152 CU). The other 152 need CU counts no MI300X mode gives: 80 (70 files), 20 (32), 228 (30) and 64 (20); those need other SKUs. Source: cov12 residual-census.json:by_required_cus. Every reachable MI300X is SPX/NPS1 304 CU, and no session will change partition modes.
- Owner awareness: under current rules and tools the default library never dispatches, or P1 cannot price, most uncovered files (StreamK 100, Experimental 16, FreeSize 195, outputs 98, other 42). The ceiling is 222/859 (320 if side outputs get priced; review-13 R80), so 400+ today is not reachable.
- Disk: 50 GB free after the three phase-13 worktrees (floor 50). Track builds need space: removal of the closed phase-12 worktrees (sweep12s, ga2r12, cov12b, burst12; about 6.5 GB each) by the integrator would restore about 26 GB.
- Risks: the bench path's label equivalence is untested (E1 argv error; E1b runner stop and parser refusals); E1c depends on Track C's parser and runner fixes.

## Last-updated
2026-12-18T11:19:35-08:00

## Summary
Phase 12: SG, ST-F, K2 and SG2 (P1+S: 2/4/3 of 9 calls) fail as sign or mechanism tests; LK and FB passed once. Sweeps P01-P18 and Slurm S01-S09 pass on magnitude (P1 - zero -.019 to -.542), all replayed exactly. As a screen, P1 passes D29/D29c on SG2, but per machine it never out-ranks a no-fit GSU-then-area queue on removals (Q1, exposed). Final at the closing publications (S57): D19 passes (pool -.053, Slurm -.040), D28 passes (-.049), D29b passes (2/1,100) and D28b is inconclusive (-.005 [-.021, +.001]). E1 and E1b gave no verdict (argv error; runner stop and parser refusals).
Kernels covered: 36,989 pool + 5,900 Slurm = 42,889 distinct held-out MI300X first passes; files 158/859, which is 158 of the 368 files that hold default MI300X SPX incumbents (S53). The other 491 files hold none: FreeSize 195, CU count 180, Stream-K 100, Experimental 16.
Pool sampled inactivity 06:07:46-10:43:53: 75.09% (254 samples); since 07:05: 73.75% (200 samples). Since 10:12 E1b's bench processes hold KFD on the pool at about 1% GPU use: the run is launch-bound, not padding. These are 60 s samples, not bounds. Supply-bound, not capacity-bound; no filler. Order: P18 timed, E1b from pair 16 (GPU 0), H1 (GPU 2/3), P17.
Owner directives acted on, including the 09:57 check-in (S50): sweeps (pool and Slurm M3000108; Slurm supply exhausted), coverage (cov12 DONE; cov12b E offers), sign (sign12 DONE), GA2 (ga2r12), harness restorations patch; product framing (09:03): runtime-expressible edits, about 0.9 GPU-s per verified pair, E1b tests the library path.
Next: phase 13 launched 11:06 (three Codex tracks, EOD target; M1 12:30, M2 15:00); E1c after M2; tip recheck 15:00; verdict 15:30; integrated product and DONE at EOD.
