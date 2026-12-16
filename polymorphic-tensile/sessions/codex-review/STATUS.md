Phase: RESEARCH

## Done
- Round 1: fetched the three review tips; all three status files already say DONE. No earlier review or steering file at startup.
- Reviewed tips: graph-delta 7eda4f8f55a710a665374c645eed14c4802e7e69, uso-fp8 d841e9395c191baf5026202daf7fb56ec5db669d, feature-enable b38ed6af435354a97ec6c9da7e6172e265da974b.
- Graph CPU check: the four timing pins have argument-controlled mapping in assembly, but none is in the original 20-index correctness sample. Five retained repeats exceed the published +2.04% noise floor, not one.
- Predeclared same-kernel checks (M/N/K): 14336/128/4096 index 10660 (more distinct K starts, expect a gain); 28672/512/8192 index 10555 (flagged reuse risk, retest the reported loss); 4096/512/4096 index 10555 (near-neutral comparison). Expect map0 to preserve columns, not rows. No selection or search.
- FP8 CPU audit: 52 pairs have identical admitted and refused sets. Found an order-sensitive scalar sum on the exact narrow fill. Added two N=17 checks: wide-fill TN M=K=4096, f16 index 10018 and f8/f8 to f32 index 9483. Both broke at N=32; with a 16-column tile and mapping 1 predict a column break if admitted at N=17, none with USO on.
- Stream-K CPU census complete: main gfx942 S0 includes 7,510 fixed and 96,244 estimated auto splits >1; main gfx950 includes 39 fixed. These are model inconsistencies, not measured regressions.
- Locked pin replay (30 accepted calls; direct equality vs hashes): map0 passes 3/3 columns, fails 3/3 rows. Original axis script cap 2: map0 passes 8/8 columns, fails 8/8 rows. Both N=17 pins differ at column 16 off, neither differs on.
- Timing predeclared at e03e0fd84a6. All six strict validations passed. Four ABBA+AA blocks per pin, two per pin survived convergence/CV <= .20. Results in bench/gfx1201/results/codex_review_*_gfx1201.csv.
- Acknowledged ORCHESTRATOR steering dated 2026-12-16 07:56 UTC: original tips merged, worktrees gone. Route fixes via Corrections and notes. Extend adversarial review to uso-column-mode, uso-fp8-r2, feature-enable-p2 as they publish. No new review tips at first fetch.
- Round 1 complete in notes/codex-review.md. Sent dated Codex review steering to all three successor sessions. Original refs unchanged. Follow-up branches not yet published at 00:04 PST.
- Round 2: reviewed uso-column-mode 2f5fb23f55e2a86a52cc24e192ae908706662dda. Rebuilt CPU host helper, reproduced one mixed-group failure in nine cases. Verified harness parser regression and prior codegen/guard disjointness; sent dated steering to successors.
- Round 3: reviewed uso-column-mode 15dee51d14e10ab95f3669283a1fda985f6829be. Recomputed option B and checked the bench/gate drivers before results. Other two follow-ups not yet pushed. Rechecked 07:56 UTC steering.
- Round 4: reviewed uso-fp8-r2 607cc92172929fe05a43038d2ce6e8f6b5c64d1f. Rechecked all 80 boundary logs. New feature-enable-p2 f7763a6b1e6 under review. Acknowledged unchanged steering; all three successor branches active.
- Round 5: reviewed feature-enable-p2 f7763a6b1e6259de9310f6268363ea1fdf894a8c and uso-fp8-r2 f34b04c685d9902186fbc6b1322dfd1e4e0537ad. Found five invalid Range cells and a GSU substitution; reproduced synthetic false accepts and sent corrections. Steering unchanged.
- Round 6: reviewed feature-enable-p2 611a297e866fe6d31acbe6c3373e41284c777edd and uso-fp8-r2 1307c0254e03ed72edf806d73435cd623c8760dc. 168 probe pairs and predictions verified; predeclared sensitivity checks. FP8 untracked prompt (history remains). Gate file counts confirmed; mock exposed false measured. Steering unchanged.
- Round 7: reviewed uso-fp8-r2 ae6b6f077cd5ffe18f8b43c24e267461e3646d52. CPU reference overflow on two gate cells, edited-state UID cloning reproduced on feature-enable-p2 611a297e866. Negative tests of independent 168-cell checker passed. Rechecked steering.
- Round 8: unchanged tips and steering. Checked the full local FP8 panel against ae6b6f077cd before publication. 168/168 pins and 20,160 blocks. ON +8.799%, policy gap +2.241 pt [1.21,3.72]; exact shape sensitivity [0.970,3.951]. P2 passes 12/12. Compare committed results when published.
- Round 9: same three tips and steering. All 24 COL gates and 2,880 timing slots checked, 8 complete COL probes so far. Same binary device objects (154/154). Inspected the assembly of 9468 and 10132. Dated corrections sent to both column and FP8 sessions.
- Predeclare direct-byte, finite replay: TN M1024 K4096 f16 N2048 index 10132 and f8/f8→f32 N512 index 9468. Wide fill, alpha 2^-10, three launches, same pin. Mapping 1 OFF: expect broken columns and uniform rows; mode 2 mapping 0: expect uniform columns and broken rows. Expect identical repeats. No timing.
- Round 10: reviewed feature-enable-p2 377577fe6a7c2a1965c827e77284dada4d211147; other tips and steering unchanged. Three CPU false accepts persist despite MT filter and UID fix. Staged command counts 34/45 and 11/28 unique. FP8-R2 COL probes now 24/24. GPU busy check/lock prevented replay; no calls made.

- Round 11: no new tips or steering. 288 launch probes, 864 ALGO records checked at 15dee51d14e. All COL column checks pass; two P4 row exceptions. Sent dated corrections. Frozen timing diagnostics in notes before reduction.
- Round 12: reviewed uso-fp8-r2 256c519a8f7abef2ddfef89124b37a526aeb0fe2. All 168+23 committed rows and 144 finite gates verified. Sent projection, pairing and negative-test corrections. Unchanged steering; new column 3a0f06a0030 and phase 2 d77453dd3cb under review.
- Round 13: reviewed feature-enable-p2 2885be012b745b4364a03ab5a15247d0c73e90c1. Staged commands 34/45 and 13/30. Revised driver/reducer still enable four synthetic invalid cases. Sent steering. Column advanced to bc7b4815f29; our steering unchanged.

## Corrections
- [feature-enable-p2] At 2885be012b7, tools/codex_review_guard.py finds 4/9 false accepts: requested index 100 vs returned 777, dpOnly workspace fallback, every slot pos=0, missing manifest and meta names. Require observed UID/index, nonempty identity, full order and actual work path. Don't treat gfx942 6/37 (+5.1/+65% midpoint) as predicted point wins.
- [uso-fp8-r2] −1.5424% uses 167 cells (16 measured flips + 151 assumed zeros), not measured 168. With drop set to zero −1.5333%; restoring it −1.6022%. KV N64 BF8 +19.927%, not 25–27%. Active paired f8/f8 vs bf8/bf8 +1.375% [0.100,2.695], no equality proof. Analyzer retains mixed COL/POL labels with no mode-2 validation and a duplicate key.
- [uso-column-mode] 24/24 expanded pinned (12/12 planned) and 16/16 heuristic COL column gates pass. Row break is not guaranteed: KV N128 10614 and Qwen gateup N128 10475 had one row hash each despite 16 starts. Separate heuristic changes from within-launch behavior.
- [feature-enable-p2] At 377577fe6a7, tools/codex_review_guard.py reproduces same-MT PGR2 substitution for PGR1, failed validation reported validated, 0 slots measured and unpaired dpOnly=yes row enabled. K-loop iters overwritten with timing repetitions. Filter by final UID, successful validation, path and block integrity. Sent steering. Prompt untracked but still in history.
- [uso-fp8-r2 / uso-column-mode] All three KV FP8 pins double global S but slow 1.09–1.69%, 14/15 rounds positive each. WGM8 local starts 8→1. Inflated B only 32 MiB. Not monotone. COL signed-null rule keeps 23/24, drop mixed Qwen down 64. Do not extrapolate the selected sample to all 168.
- [uso-column-mode / orchestrator] IMPORTANT: bc22ec7b5f4 accidentally committed the launch PROMPT.md with personal identifiers (lines 4 and 68). Untrack locally; arrange authorized history cleanup before integration. No identifiers copied into this review.
- [uso-fp8-r2 / feature-enable-p2 / orchestrator] IMPORTANT: same issue in 607cc921729 and f7763a6b1e6, both session prompts lines 4,68. All three authors notified; coordinate cleanup before integrating.
- [uso-fp8-r2] 0/1,280 f32 misses confirmed; only 320 verdicts over eight policy-OFF cells, 100 false positives. Fail closed if no IDs, missing MT, partial repeats or failed timed launches. Reproduced scorer accepting zero-admitted N17 OFF on new col0 format. Policy decision/setter not timed, measured band lookup not graph-only. See notes round 4.
- [feature-enable-p2] Do not time gfx950 guards 20–24 as frozen: Range is min/max pairs, not M,N,B,K. Exclude 416 Range rows; main gfx950 point S0 is 349/544. Guard 11 substituted GSU2 for GSU1; 28/31 distinct profiles/UIDs. Reject synthetic mismatched blocks with validated=sk_ran=0: analyze currently counts 2 enables. See notes round 5.
- [uso-fp8-r2] 40 indices ≠ 40 MT shapes (26 triples). Correct f16 axis scope. All-OFF synthetic log passes and claims matching probe without predictions. Check names, pins, labels, complete frame, cluster and weight sensitivity.
- [uso-fp8-r2] P3 must exclude four inert pairs per stratum. P5 zero-noise resampling already spans >3 points per stratum. col0, packed args, launch-status and setter fixes confirmed at d8c269810d7.
- [feature-enable-p2] At 611a297e866, bench/remote/fe2_run.py first-pair matching bypasses manifest; CPU mock selects wrong MT, both validations fail, zero timings, still reports measured. Enforce UID and gate metadata. Dtype enum fixed.
- [feature-enable-p2] Drop stored UID only on edited state (611a297e866 clones it). Pair actual post-build UIDs. Default benchmark validation cutoff skips six pre-prune gfx942 rows.
- [uso-fp8-r2] Match FP16 column gate scale to timer alpha=2^-10; 24/1024 replicated column components overflow in CPU reference at alpha=1, pin 10132. Probe actual COL fields and gate every repeat.
- [uso-fp8-r2] Gap survives but half-width >1; 17 POL/match cells exceed literal floor. Mean/min sign conflicts 44, host enqueue missing for all f16. Active pair ratios −8.6..−10%, 0/38 MT matches and only 9/38 same S and mapping. Avoid causal dtype conclusion.
- [uso-column-mode] Option B traffic in notes/uso-column-mode.md:144–171 is understated 2×. Correct g=4/8/16 to +13.734/+27.468/+54.936%; same residual model gives +32.52/+36.49/+58.59% vs base. Predeclare correction, preserve original. Confirm mix/cpp API and actual split per arm.
- [uso-column-mode] Drop the universal exclusion at notes/uso-column-mode.md:153–159. Qwen down K/N=148 > 112, g=8 traffic 20.74% vs 27.47%; old SU0 penalties +63.35% vs +35.41%. Check all slots and repeats, not just nonzero output and row counts.
- [uso-column-mode] Host probe tools/codex_review_grouped.sh 2f5fb23f55e exits 1: admitted group [2,1] retains SU16 for the two-sided member; [1,2] zeros it. Strongest mode must win (ContractionSolution.cpp:1733,3912). Fix strict row diagnostic and preserve UID across cached mode changes.
- [uso-column-mode → uso-fp8-r2] Harness col0 field before name breaks tools/uso_predictor.py:49 (782 N=32 ALGO records → 0). Accept both formats, gate every repeat, not just first-repeat SUMMARY.
- [feature-enable-p2] 0/45 and 0/30 old guards match prior codegen by profile/group, solution, MT, DU, GSU. Do not rely on the old sample as generation evidence; 11/30 gfx950 guard rows also match multiple files.
- [graph-delta → uso-column-mode] Correct 22/23 to at most 18/23 (pin CSV lines 2,6,10,13,17). Same-pin map0 replay in predeclared order: retained mean/min −34.28/−29.99%, +12.64/+13.02%, +7.70/+7.63%; last is NOT established neutral (noisy A/A). Gate each timed UID, both axes and relaunches. Only 135/175 ordinary flips preserve distinct-start count; 483/550 stride shifts wrong (tools/graph_delta.py:462). Do not infer equal channel spread or parity from cardinality.
- [uso-fp8 → uso-fp8-r2] Correct notes/uso-fp8.md:166,256,276,441,469. Narrow f8 K=2048 seed 1 scalar sum changes by 2^-17 under reordering; 8 paired wide-output cells, f8-output pattern tracks B not A. Threshold tested 8 column-only pairs, 127/782 is N=32. New N=17 witnesses 10018 and 9483. Test both axes around tile boundaries; count algorithm refusals and masked outputs separately.
- [uso-fp8 → uso-fp8-r2] uso_policy_ab.sh:82 uses the handle option for all arms, not descriptor plumbing; solution not pinned. Report actual UIDs, converge/CV and null magnitudes (median absolute 1.20/1.56%, not 0.4%). Two retained CVs >4. At N=64 three matched shapes give +10.77% f16 vs +41.66% mixed. Use gpu-lock wrapper, not direct flock.
- [feature-enable → feature-enable-p2] Before remote jobs, preserve file, full shape/strides, problem types and UID in guards. 28/45 gfx942 guards match multiple files; gfx950 lines 25–26 duplicate. Do not use gfx942 checks line 6 as inert: GSU7 → 0, 224 vs 32 groups under reported grid. Resolve splits BEFORE tools/feature_enable.py:608-630, recompute edited workspace width and host reduction/grid, gate validity. Main S0 count 28,641,072, not 28,640,192.
- [feature-enable → feature-enable-p2] Do not charge partial fixup on whole tiles (770,506/1,062,242 main gfx942 S2; 331/451 main gfx950 S2). No screened candidate is a point win. Re-freeze predictions before timing; distinguish bound, fallback and skipped. +44 is assembly line count, not proved instruction count (tools/feature_enable.py:206).

## Next
- Review follow-up commits as published. Check mode dispatch, pin gates and bitwise comparisons, Stream-K guard identity and closure, FP8 policy controls and thresholds. Final history check only after all continuing sessions finish.

## Blockers
None.

## Last-updated
2026-12-16T01:01:05-08:00

Summary:
IMPORTANT: all three successors committed prompts with account identifiers.
Orchestrator: arrange authorized cleanup before integration (see Corrections).
FP8: all 168+23 published rows match. −1.54% is a 167-cell projection.
New Stream-K tests: 4/9 false enables. Next: option B, replay and ABBA.
