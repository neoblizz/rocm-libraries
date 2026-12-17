# STATUS: claude-steer-9 (phase 9 steering)

Phase: DONE

## Done
- S0: read spec/practices/phase-8 notes; all six targets alive; pool idle at 12:20 PST (8/8 GPUs 0%, locks free), pool clock 51.5 s behind workstation; base smoke exit 1 at the known catalog check (graphfix9 owns).
- S1 steering round posted to all six targets (12:21-12:22 PST): D1 GPU allocation, D2 perfwave9 tranche A/B embargo for busyrate9, D3 handoff base = develop 9adc6cf7502, fast-forward only.
- S1.4/S1.5 pre-registered next-mechanism rule and GA2/GA3, fill-saturation, duration contrasts (3fe1b486f69, before any label); label-free covariates + analysis tool tools/steer9/residuals.py (14230e0cd94, pool idle at commit).
- perfwave9 freeze ca39d019f5b (12:23:42 PST) verified: tranche B = 193 (independent re-derivation agrees); S1.6 independent disjointness spot check (0 UID/symbol/body overlap with waves 1-3, split8).
- S1.2: relayed review-10 R4 (tranche-B release binding to busyrate9 forecast hash + exact IDs + origin time; AG/ST reuse; proposal exclusions).
- S2: busyrate9 clock ladder (10.9% drop quarter->full) explains a small part of split8 optimism (-23.9 -> -21.4 pp); exploratory split8 residual tracks fill change (rho .58), not 1/T.
- S3/S4.1: freeze precedence verified from run records: perfwave9 A 12:31:14 after ca39d019f5b/079c535fa8f; B 12:33:29 after busyrate9 c50bc78913c + release 40f857223da.
- S4: perfwave9 first results 12:35 (5,046 pairs, 778/778 gated): GSU ext .197 vs zero .618 (rho .79); SU0/USO ~free on MI300X (median .67%, p90 1.9%); WGM recovery 0/553. busyrate9 B: rate term -.0108 [-.0326,-.0011] (R0 passes narrowly).
- S4.5 decision D4 (frozen rule applied): keep rate term; next mechanism = split-K reduction service per accumulation path (GA2 helper/partials, GA3 inline proxy), attribution first; power-representative clock probe. Ledgered (steer9_next_mechanism).
- S2 steering round 12:43 PST: perfwave9 -> SK freeze+timing, panel C frame (embargoed), replication; busyrate9 -> attribution + power probe, C freeze by 16:30; gfx1201-9 -> separate K-start term gap / edge weight / recovery; review-10 -> replay B and S4.3.
- Merged graphfix9 3da32409cae; ptgate smoke green on my branch (exit 0, 110 s, 650 passed).
- S4.6/S4.7: GPU not the bottleneck (pool ~90% idle; batched worker ~154k pairs/h); GA2 implied split-arm extra ~+19 us vs naive helper bill.
- S5: review-10 R7 replayed S2/S4.3 exactly; graphfix9 DONE (d162528748, replica clean).
- S6.1 SK on incumbents: freeze a0a1ecb9580 precedes first launch by >= 11 s; 771/778 measured; Q/A +7.49% median, ext .0405 vs zero .0741, but sign no better than always-slower; measured negative, no enablement.
- S6.2 exploratory: SK residuals point the same way as D4 (GA2 split arm underpriced; SK fixup/GA3 tree mispriced); reduction service has three paths.
- S6.3 replication: my precomputed 378-pair set equals perfwave9's; launch after freeze; 28% drift beyond summed floors, GSU signs 89/89, SU/USO 7/16 -> mirror floor is not a between-run bound.
- S6.4 panel C: 512 (4 x 128) disjoint by my 1,536-token scan (0 hits) and review-10 R9; embargoed pending busyrate9 freeze (16:30, fallback 17:00 -> phase-10 held-out).
- S6.5 busyrate9 probes: mixed MFMA+stream clock 1.22 GHz at full fill (-40.8%; MFMA-only 1.86) matches R6 split mains; partial write+reduce excess ~14 us.
- S6.6 gfx1201-9 DONE (4b64a2331be, replica clean): no improvement over zero; max(L2, lower) composition hides the lower-level change on 113/206.
- S3 steering 12:55: GPUs 0-6 lent to busyrate9 until C; perfwave9 graph records (WGM negative, SU/USO weight, SK negative); review-10 replay order.
- S7.1 busyrate9 R11 (freeze precedes launch by ~59 s, all 8 GPUs): GA2 split-arm gap +19.1 us = main +9.3 + helper +10.7 (review-10 replay); exposed, sets no magnitude.
- S7.2 perfwave9 R2 same-GPU audit (freeze precedes launch): 25.1% beyond summed floors on the same GPU vs 28.3% across GPUs -> between-run term needed in every floor.
- S7.3 predicted gains: GSU 5/12 wins, Q/A 7/46, W/A 6/40 -> sign accuracy comes from losses; no enablement from predicted gains.
- S7.4 handoff9 grouped-cache test broken (spurious 8/8); test-only fix on new -r9 refs accepted within D3 (S2 steering 13:03). Smoke green on my branch (650 passed).
- S8 panel C (512 held-out, all steps verified in order: forecast 13:22:11 < release 13:23:36 < worker amendment 13:25:11 < first launch 13:25:33): perfwave9 ext .2315 vs zero .5976 (magnitude transfers; always-slower 509 > 503 signs). busyrate9 primary F2-F0 -.02665 [-.07078, +.00617] NOT met (my bootstrap reproduces review-10 to 5 digits). Cells: GA2 improves (attributed path), GA3 worsens (structural-only path).
- D5 (13:34): confirmatory GA2-only panel D, the frozen 1d39f7aea2a forecast code unchanged, primary F2-F0; frame by 14:15, untimed past 16:30 -> phase-10 held-out. Steering S4 to perfwave9, busyrate9, review-10.
- handoff9 DONE (8b77e09d88f, replica clean): three -r9 refs differ from old refs only by one 7-line test file; old refs untouched; 8/8 grouped discrimination withdrawn.
- S8.6 panel D (186 fresh GA2, chronology verified: forecast 13:45:07 < release 13:46:19 < launch 13:46:49): F2-F0 -.11942 [-.19160, -.02926] PASSED (my bootstrap = review-10); F1-F0 n.s.; magnitude only, GA2 only, known geometries; all 186 slower, no enablement.
- S9 phase-10 proposal written (GA3 attribution first; F2 decomposition; between-run floors; enablement gate; MI300X/gfx950/gfx1201 coverage; gfx1260 path). Ledger steer9_heldout_verification.
- S10: merged new base c9f2eda0f4e (merge commit 54e400026d0, ledger union 101 lines); smoke green (28 suites, 667 passed). Panel E (506 GA3, embargoed for phase 10) disjoint by my 1,518-token scan. GA3 calibration started on the idle pool per the orchestrator.
- S10.1 GA3 calibration checked: busyrate9 synthetic probe attempt 3 (freeze df57bc8fcea on origin 14:17:46 < pool start 14:18:45-47; attempts 1-2 rejected in full, unused) and perfwave9 P20 timing (380f41c9e88 on origin 14:23:44 < first batch 14:23:56-58, 3,411 exposed pairs); no overlap between runs; panel E untouched (0/2,024 tokens, positive control finds C's 256 GA3). R29: synthetic handoff grows with g (E-W 5.5/14.9/35.0 us) but R30a: increment exceeds the whole measured GEMM in 337/668 bodies -> not a price. P21: F0 errs in opposite directions by regime at g=2-4 and overprices g=8 in both (natural-one +584% vs +186%; natural-split +5% vs -21%); R30d (post hoc): F2 shortfall grows with g in both regimes, tracks synthetic handoff growth in direction (rho .66) but not size (277/528 within 2x). D6 (revised): attribute the real GA3 kernel first, then price, freeze, test on E; perfwave9 P23.1 (7ccc92c2d24, untimed): stochastic PC sampling works on gfx942/ROCm 7.2.0 and maps to code regions (occupancy, not wall-time cost); ATT blocked (trace decoder missing); instrumented copy remains the wall-time fallback. R30b pin followed review-10 R26 medians by 16 s (post-hoc, disclosed).
- S10.1 follow-ups: perfwave9 P22 graph records (ga2-magnitude, ga3-negative, ga3-exposed); busyrate9 R30d post hoc (F2 shortfall grows with g; shape supported, size not); P21 reading corrected (opposite directions only at g=2-4).
- All six targets DONE, each checked with my finalize replica and base ancestry: graphfix9 d162528748, gfx1201-9 4b64a2331be, handoff9 8b77e09d88f, busyrate9 8feabed87aa, perfwave9 16e99ecf382, review-10 b512e3524fe; all contains_old_base=no, host_hits_in_history=0; c9f2eda0f4e in every unmerged tip.
- All 14 busyrate9 pool ledgers start after their freezes reached origin (uncorrected +7-10 s, retry +59 s). Pool sampler stopped 14:54; pool idle .893 over 12:22-14:54.
- S11 phase verdict written (notes/claude-steer-9.md S11); ledger steer9_ga3_calibration_check and steer9_phase_verdict.
- Final smoke on my branch: exit 0, 28 suites, 0 failed, 667 passed, 107 s.
- orchestration/finalize-history.sh claude-steer-9 (exit 0): pt/claude-steer-9 tip=b6e13616bfd contains_old_base=no host_hits_in_history=0

## Next
- None for phase 9. Phase 10 follows S9 as amended by D6, with S9.7 giving the launch order; the orchestrator launches it.

## Blockers
- None.

## Last-updated
2026-12-17T14:57:59-08:00

Summary:
Verdict mixed: GSU sizing magnitude edge validated on 3 held-out MI300X panels (C ext .232 vs zero .598); GA2 F2 confirmed on D (F2-F0 -.119 [-.192,-.029]).
Not achieved: enablement. Always-slower ties or beats the sign on every panel; predicted gains mostly lose; no edit passes the S9.4 gate.
Negatives: D4 pooled C failed (-.027 [-.071,+.006]); structural and synthetic GA3 prices; SK; WGM repair; gfx1201 ties zero; floors need a between-run term.
Process clean: every freeze preceded its timing; B/C/D/E kernel-disjoint, E never priced or launched; all six targets DONE with clean history; pool 89% idle.
Next (phase 10, S9/S9.7): attribute the real GA3 kernel (PC sampling works, ATT blocked), then freeze F0<F1<F2<F2+GA3 and test on embargoed E.
