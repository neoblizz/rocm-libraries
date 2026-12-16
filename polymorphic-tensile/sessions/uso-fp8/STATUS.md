# uso-fp8 session status

Phase: BENCH

## Done
- **Task 1 COMPLETE.** Logic-filename type codes are unparseable (`F8B8SS` = A fp8/B bf8, but
  `F8B8S` = A=B fp8 with bf8 *output*; `B8BH`/`B8BS` byte-identical ProblemTypes).
  `tools/logic_dtype_map.py` reads the ProblemType dict instead: **all 550 benchset rows resolve**
  (round 1: 262). Mixed fp8/bf8 needs only `--a_type f8_r --b_type bf8_r`
  (`tensile_host.cpp:853-861`); verified end to end on GPU.
- **Task 4 COMPLETE** (re-analysis, no new runs). The +24% vs +14% 128-token divergence is not
  physical: on the 5 shapes both studies share they agree to 1.5 points (+19.06% vs +20.59%).
  Remainder is shape set (~5 pts) plus aggregation sensitivity (su0-retune's own raw data spans
  +14.70%..+30.05% across plausible recipes).
- **Fill dependence (new).** Narrow fill makes fp8 E4M3 look perfectly uniform (40/40) because the
  K-long f32 accumulation is *exact*. CPU: 200 random orders give 1 distinct f32 result for E4M3,
  4 for E5M2. GPU: same cell 0/20 narrow vs 11/20 wide. Harness grew `--fill narrow|wide`.
- **P5/P6/P7 confirmed** on the fp8/bf8 strata incl. both mixed pairs: USO refuses nothing (identical
  refusal counts off vs on in every cell measured); exactly-one-axis partition exact per solution
  (21 row + 19 col = 40, 0 neither, 0 both); narrow D masks breakage (1-byte D gives 0 everywhere
  while f32 D gives 19-21).
- **The broken axis is NOT predictable from layout or macro-tile** (5 solutions sharing
  MT128x128x64 split 1 row / 4 col). Round 1's "TN => token axis" was an f16 sampling artifact.
- **P8 RESOLVED — round 1's `tokens >= 128` policy threshold is UNSAFE.** With no algo cap (782
  admissible f16 solutions vs round 1's first 60), the column clause breaks at **32 tokens on
  127/782** solutions — a quarter of the proposed threshold, and on round 1's own dtype. Round 1's
  "0/60 at 32 and 64 tokens" was a sampling artifact. USO repairs every break (782/782, 40/40).
- **The conservative rule is validated**: 0 misses over **3 288 solution-verdicts**
  (N ∈ {16,32,64,128,4096}), and its boundary is exact — at N=16 (= MT_N_min) it predicts 0 breaks
  and 0 break; at N=32, 127 break. Corrected policy: `axis_extent > MT_min_along_axis`, i.e.
  **tokens >= 17** on gfx1201, not 128.
- **Task 3 analytical half**: replaying round 1's 87 measured per-cell deltas, always-on +5.87% vs
  policy +4.88% — the policy recovers ~1 point, not the bulk, because the expensive band
  (128 tokens, +24.06%) is also where the defect is real.

## Next
- Task 3 end-to-end 3-arm run (OFF/ON/POL) RUNNING on the GPU: f16 then mixed fp8/bf8,
  7 shapes x tokens {16,64,128,512,2048} x 2 repeats = 140 cells, ~2h. At cell ~19.
  64 tokens covers the [17,127] gap round 1 never sampled.
  An early partial analysis at 19 cells left only 3 usable cells (40 runs non-converged at
  16 tokens, median noise floor 1.76% vs round 1's 0.80% — the GPU is shared with
  pt-graph-delta's concurrent runs). **No perf numbers are claimed from it.**
- Task 2 (fp8 cost by token band) after it, GPU permitting; the policy run's OFF-vs-ON arm
  supplies it for f16 and the mixed f8/bf8 pair.
- Finish wide-fill cells for bf8/bf8 and the two mixed pairs.

## Steering acknowledged
Three decisions landed on origin/polymorphic-tensile during this session (notes/decisions.md):
- **~22:45 — the column-only (one-axis) USO variant is IN SCOPE.** Directly relevant; answered in
  notes/uso-fp8.md "What this says about the column-only USO variant". Key input from this session:
  the broken axis is a PER-LAUNCH property, not a property of the call or the macro-tile, so a
  one-axis mode must pin `StaggerUMapping` rather than clamp `StaggerU`. On fp8 TN it would re-aim
  19 of 40 admissible solutions and leave 21 untouched. The P8 threshold result carries over
  unchanged (`tokens > MT_N_min`, not 128).
- **22:16 — no kernel substitution; recover performance within the SAME kernel; even ~6% is
  unacceptable.** Reinforces this session's finding: the per-GEMM policy recovers only ~1 point, so
  USO's cost cannot be dodged by policy. Same-kernel parameter recovery is the route that matters.
  That work is pt/graph-delta's and pt/staggeru's; not duplicated here.
- **22:37 — new features on incumbent tuned kernels** (Stream-K scope; no action here).

## Blockers
- None. The GPU is shared with pt-graph-delta (multi-hour locked runs); earlier starvation was
  worked around by cutting GPU scope from 48 cells to the decisive 16. All runs go through
  gpu-lock.sh and are resumable.

## Last-updated
2026-12-15T23:55:00-08:00

Summary:
- Phase BENCH. Tasks 1 and 4 COMPLETE; P5/P6/P7 confirmed; P8 RESOLVED.
- Headline correction to round 1: the proposed `tokens >= 128` USO policy threshold is UNSAFE --
  127 of 782 f16 solutions break the column clause at 32 tokens. Round 1 missed it by capping its
  sweep at 60 algos, which excluded every small-MT_N solution.
- Corrected, validated policy: enable USO when tokens > MT_N_min (= 16 here), 0 misses over
  3288 solution-verdicts, boundary exact.
- Second correction: the policy recovers only ~1 of the 5.87 points, because the expensive band
  and the necessary band are the same band.
- Task 3's correctness half is VALIDATED (0 violations where the policy says OFF, over the
  complete 782+40 admissible set at N=16); its perf half and Task 2 remain unmeasured, with the
  3-arm run in flight and noisy from GPU sharing.
