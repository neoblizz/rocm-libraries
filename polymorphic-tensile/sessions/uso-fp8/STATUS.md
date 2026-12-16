# uso-fp8 session status

Phase: DONE

## Done

**Task 1 — the fp8/bf8 bench and API mapping: COMPLETE.** The logic-filename type codes cannot be
parsed (`F8B8SS` = A fp8 / B bf8, but `F8B8S` = A=B fp8 with a bf8 *output*; `B8BH` and `B8BS`
have byte-identical ProblemTypes). `tools/logic_dtype_map.py` reads the ProblemType dict instead:
**all 550 benchset rows resolve, all bench-expressible** (round 1: 262). Mixed fp8/bf8 needs only
`--a_type f8_r --b_type bf8_r` — the host derives the combined computeInputType
(`tensile_host.cpp:853-861`), the predicate splits it back
(`ContractionProblemPredicates.hpp:1500-1516`); no `--compute_input_type*`. Verified on GPU.

**Task 2 — cost on the fp8/bf8 strata: PARTIAL [M].** 16 and 64 tokens, f16 and mixed f8/bf8,
ABBA with measured noise floor. The mixed fp8/bf8 stratum costs about what f16 costs (+9.1% vs
+10.4% at 16 tokens; +31.8% vs +25.1% at 64). **The 64-token band, which round 1's grid skipped
entirely, is as expensive as 128** — USO's expensive region is a band, not a spike. Not measured:
the f8/f8 and bf8/bf8 pairs, and the 128/512/2048/8192 bands.

**Task 3 — end-to-end per-GEMM policy: correctness COMPLETE, cost PARTIAL.**
- **P8 resolved: round 1's `tokens >= 128` threshold is UNSAFE.** With no algo cap (782 admissible
  f16 solutions vs round 1's first 60), the column clause breaks at **32 tokens on 127/782** — a
  quarter of the proposed threshold, and on round 1's own dtype. Round 1's "0/60 at 32 and 64
  tokens" was a sampling artifact.
- **Corrected rule validated**: `axis_extent > MT_min_along_axis` (= `tokens >= 17` here) scores
  **0 misses over 3 288 solution-verdicts**, with an exact boundary — 0 break at N=16, 127 at N=32.
- **Correctness half validated**: 0 violations where the policy says OFF, over the complete
  admissible set.
- **Cost half**: the driver is verified (POL reproduces the corresponding global arm to 0.4% at the
  median) but the run is too heavy-tailed to resolve a few-point policy difference, so the
  three-arm geomean is **not** claimed. What is claimed needs no POL arm: the policy saves the
  always-on cost on the cells it switches off, measured at +10.4% (f16) / +9.1% (fp8) at 16 tokens
  and nothing elsewhere — about a point overall, not the bulk.

**Task 4 — the 128-token divergence: COMPLETE**, by re-analysis, no new runs. Not physical: on the
5 shapes both studies share they agree to 1.5 points (+19.06% vs +20.59%). The published gap is a
shape-set effect (~5 pts; qwen2.5-7b-down at +64% is uso-only) plus aggregation sensitivity
(su0-retune's own raw data spans +14.70%..+30.05% across plausible recipes).

**Task 5 — `notes/uso-fp8.md` written** (743 lines, 12 sections), registered in `notes/README.md`,
with a reproduce section and an explicit remaining-gaps section.

### Findings beyond the task list
- **Measured fp8 uniformity is fill-dependent.** The narrow fill makes fp8 E4M3 look perfectly
  uniform (40/40, identical whole-matrix hash) because the K-long f32 accumulation is *exact*.
  CPU: 200 random summation orders give 1 distinct f32 result for E4M3, 4 for E5M2. GPU: same cell
  0/20 narrow vs 11/20 wide, refusals unchanged. Harness grew `--fill narrow|wide`.
- **P5 confirmed**: USO refuses nothing — identical refusal counts off vs on in all 24 wide-fill
  cells, all 20 narrow-fill cells and all 16 threshold cells, across all four input pairs.
- **P6 confirmed**: the exactly-one-axis partition is exact per solution (19 col + 21 row = 40 in
  every f32 cell; 0 break neither, 0 break both). USO repairs every break: 0 non-uniform with the
  mode on, in every cell measured.
- **P7 refined, not simply confirmed**: under the narrow fill a 1-byte output masked breakage
  completely; under the wide fill it masks about **one axis**, not both, and which one tracks the
  A operand's type. The directional claim stands, the magnitude was an artifact.
- **The broken axis is NOT predictable from the layout or the macro-tile.** Five solutions sharing
  `MT128x128x64` split 1 row / 4 column. Round 1's "TN => token axis" was an f16 sampling artifact.
  A per-GEMM policy cannot discriminate by axis.

## Steering acknowledged
Three decisions landed on origin/polymorphic-tensile during this session (notes/decisions.md):
- **~22:45 — the column-only (one-axis) USO variant is IN SCOPE.** Answered in a dedicated section
  of notes/uso-fp8.md. Key input from this session: the broken axis is a PER-LAUNCH property, so a
  one-axis mode must **pin `StaggerUMapping`**, not clamp `StaggerU`. On fp8 TN it would re-aim
  19 of 40 admissible solutions and leave 21 untouched; it forfeits the row clause on those 21.
  The P8 threshold result carries over unchanged.
- **22:16 — no kernel substitution; recover within the SAME kernel; even ~6% unacceptable.**
  Reinforced by this session: the per-GEMM policy recovers only ~1 point, so USO's cost cannot be
  dodged by policy. Same-kernel parameter recovery is pt/graph-delta's and pt/staggeru's; not
  duplicated here.
- **22:37 — new features on incumbent tuned kernels** (Stream-K scope; no action here).

## Blockers
None.

## Notes on process
- The GPU is shared with pt-graph-delta's multi-hour locked runs. GPU scope was cut from 48 cells
  to the 16 decisive ones when starved, and `uso_policy_ab.sh` was changed to take the lock **per
  cell** rather than for the whole sweep, so a ~3 h hold would not starve that session.
- One force-push: the branch was rebased onto the updated `origin/polymorphic-tensile` as the
  finalization step requires, then pushed with `--force-with-lease` (own session branch only).
- `finalize-history.sh uso-fp8`: `pt/uso-fp8 tip=66360c53ae9 contains_old_base=no
  host_hits_in_history=0`; branch confirmed based on current `origin/polymorphic-tensile`.

## Last-updated
2026-12-16T01:05:00-08:00

Summary:
- Phase DONE. Tasks 1, 4, 5 complete; Task 3 correctness complete; Task 2 and Task 3 cost partial
  (GPU shared; the bands and dtype pairs left unmeasured are listed explicitly in the note).
- Biggest result is a correction: round 1's `tokens >= 128` USO policy threshold is UNSAFE --
  127 of 782 f16 solutions break the column clause at 32 tokens; round 1 missed it by capping its
  sweep at 60 algos. Replacement `tokens > MT_N_min` validated with 0 misses over 3288 verdicts.
- Second correction: the policy recovers ~1 point of USO's 5.87%, not the bulk, because the
  expensive band and the necessary band are the same band.
- New methodological finding: fp8 uniformity measurements are fill-dependent; a benign fill makes
  the f32 accumulation exact and hides the defect entirely.
- Branch rebased onto current origin/polymorphic-tensile, finalize-history clean, pushed.
