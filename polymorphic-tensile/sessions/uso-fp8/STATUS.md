# uso-fp8 session status

Phase: BENCH

## Done
- **Task 1 complete.** Logic-filename type codes are unparseable (`F8B8SS` = A fp8/B bf8, but
  `F8B8S` = A=B fp8 with bf8 *output*; `B8BH`/`B8BS` byte-identical). `tools/logic_dtype_map.py`
  reads the ProblemType dict instead: **all 550 benchset rows resolve** (round 1: 262).
  Mixed fp8/bf8 needs only `--a_type f8_r --b_type bf8_r` (host derives the combined
  computeInputType, `tensile_host.cpp:853-861`); verified end to end on GPU.
- **New finding (dominates everything else on fp8): measured uniformity is fill-dependent.**
  With the original narrow fill, fp8 E4M3 looks perfectly uniform (40/40, identical hash) because
  the K-long f32 accumulation is *exact*. Confirmed on CPU (200 random orders -> 1 distinct f32
  result for E4M3, 4 for E5M2) and GPU (same cell: 0/20 narrow vs 11/20 wide non-uniform,
  refusals unchanged). Harness grew `--fill narrow|wide`.
- **P5 confirmed**: USO refuses nothing on the fp8/bf8 strata, both fills, including both mixed
  input pairs — refusal counts identical off vs on in every cell. Closes round 1's gate gap.
- **P6 confirmed** (wide fill): exactly-one-axis partition holds on fp8 (19 col + 21 row = 40 ran;
  30 + 21 = 51), and USO repairs every break (0 non-uniform on both clauses).
- **P7 confirmed**: a 1-byte D gives 0 non-uniform in every cell while the same inputs with f32 D
  give 19-21 — narrow-output "uniformity" is a precision artifact.
- **Task 4 complete, by re-analysis, no new runs.** The +24% vs +14% 128-token divergence is not
  physical: on the 5 shapes both studies share they agree to 1.5 points (+19.06% vs +20.59%).
  The gap is a shape-set effect (~5 pts; qwen2.5-7b-down at +64% is uso-only) plus aggregation
  sensitivity (su0-retune's own raw data spans +14.70%..+30.05% across plausible recipes).
- Tooling: `tools/uso_predictor.py`, `bench/gfx1201/{uso_fp8_rowcol_sweep,uso_fp8_threshold_sweep,
  uso_fp8_perf_ab,uso_policy_ab}.sh`, `bench/gfx1201/analyze_uso_fp8_perf.py`.

## Next
- Threshold sweep (queued behind pt-graph-delta on the GPU lock): does the round-1 policy
  threshold "tokens >= 128" hold once the admissible set's smallest MT_N (measured: 16, not 64)
  is taken into account? This is the precondition for Task 3.
- Task 2: ABBA cost of USO on the fp8 strata by token band.
- Task 3: end-to-end policy validation (off / on / predictor arms).
- Finish wide-fill cells for bf8/bf8 and the two mixed pairs.

## Blockers
- None blocking, but **the GPU is held by the pt-graph-delta session** (`graph_delta_pin_ab.sh`,
  `graph_delta_optionb.py`, multi-hour locks). All my GPU work is queued behind it via
  gpu-lock.sh with a 14400s wait. This is correct etiquette, not a fault; it is the pacing limit
  on Tasks 2 and 3.

## Last-updated
2026-12-15T23:10:00-08:00

Summary:
- Phase BENCH. Tasks 1 and 4 COMPLETE; predictions P5/P6/P7 all confirmed.
- Headline: fp8 uniformity measurements are fill-dependent; the narrow fill makes the f32
  accumulation exact and hides the defect entirely (0/20 narrow vs 11/20 wide).
- USO refuses nothing and repairs every break on fp8/bf8 incl. both mixed pairs.
- Task 4: the 128-token +24% vs +14% divergence is shape-set + aggregation, not physical.
- Tasks 2/3 queued behind pt-graph-delta's multi-hour GPU lock; no blockers otherwise.
