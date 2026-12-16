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
  The gap is shape set (~5 pts; qwen2.5-7b-down at +64% is uso-only) plus aggregation sensitivity
  (su0-retune's own raw data spans +14.70%..+30.05% across plausible recipes).
- **Fill dependence (new, dominates fp8 results).** Narrow fill makes fp8 E4M3 look perfectly
  uniform (40/40) because the K-long f32 accumulation is *exact*. CPU: 200 random orders give 1
  distinct f32 result for E4M3, 4 for E5M2. GPU: same cell 0/20 narrow vs 11/20 wide.
  Harness grew `--fill narrow|wide`.
- **P5 confirmed**: USO refuses nothing on fp8/bf8 incl. both mixed pairs, both fills.
- **P6 confirmed**: exactly-one-axis partition exact per solution (21 row + 19 col = 40, 0 neither,
  0 both); USO repairs every break (0 non-uniform with mode on, every cell).
- **P7 confirmed**: 1-byte D gives 0 non-uniform everywhere while f32 D gives 19-21.
- **New: the broken axis is NOT predictable from layout or macro-tile on fp8** (5 solutions sharing
  MT128x128x64 split 1 row / 4 col). Round 1's "TN => token axis" is an f16 sampling artifact.
  A per-GEMM policy cannot discriminate by axis.
- **Task 3, analytical half.** Replaying round 1's 87 measured per-cell deltas through each policy:
  always-on +5.87%, policy +4.88% — **the policy recovers ~1 point, not the bulk**. The band that
  dominates the geomean (128 tokens, +24.06%) is also where round 1 measured 43/60 solutions
  breaking, so no correctness-preserving policy can switch USO off there. Round 1's token grid has
  nothing in [17,127], so it cannot distinguish the proposed threshold from the conservative one.

## Next
- P8 test (6 cells, queued on the GPU lock): does the column clause break at 32/64 tokens once
  small-MT_N solutions are included? Decides whether `tokens >= 128` is safe.
- Task 2 (fp8 ABBA cost by token band) and Task 3's end-to-end 3-arm run, both GPU-bound.
- Finish wide-fill cells for bf8/bf8 and the two mixed pairs.

## Blockers
- **GPU starvation, not a fault.** The pt-graph-delta session holds the shared lock with
  multi-hour runs (`graph_delta_pin_ab.sh`, `graph_delta_optionb.py`) and has 3 jobs queued. My
  GPU work is queued behind it via gpu-lock.sh with a 14400s wait and is resumable. GPU scope was
  cut from 48 cells to 6 to fit whatever slot opens. If no slot opens, Tasks 2 and 3's measured
  halves will be reported as explicitly not measured.

## Last-updated
2026-12-15T23:35:00-08:00

Summary:
- Phase BENCH. Tasks 1 and 4 COMPLETE; P5/P6/P7 confirmed; Task 3's analytical half done.
- Headline: fp8 uniformity is fill-dependent (narrow fill makes f32 accumulation exact and hides
  the defect entirely); USO refuses nothing and repairs every break on fp8 incl. mixed pairs.
- Qualifies round 1: broken axis is not predictable from layout, and the per-GEMM policy recovers
  only ~1 of the 5.87 points because the expensive band and the necessary band are the same band.
- Remaining GPU work (P8 threshold test, Tasks 2/3 measured halves) is queued behind
  pt-graph-delta's multi-hour lock; scope already cut to 6 cells.
- No correctness blockers; all deliverables committed and pushed.
