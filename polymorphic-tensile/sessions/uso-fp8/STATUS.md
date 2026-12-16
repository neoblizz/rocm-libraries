# uso-fp8 session status

Phase: BENCH

## Done
- **Task 1 (mapping) complete.** The logic-filename type codes are unparseable: `F8B8SS` is
  A=fp8/B=bf8 but `F8B8S` is A=B=fp8 with a bf8 *output*, and `B8BH`/`B8BS` have byte-identical
  ProblemType dicts. `tools/logic_dtype_map.py` reads the ProblemType dict out of each logic YAML
  instead and emits bench args. **All 550 benchset rows now resolve** (round 1 had 262);
  `data/logic_dtype_map_gfx1201.csv`.
- Mixed fp8/bf8 is reached with plain `--a_type f8_r --b_type bf8_r`; the host derives the combined
  Tensile computeInputType at `tensile_host.cpp:853-861` and the predicate splits it back at
  `ContractionProblemPredicates.hpp:1500-1516`. `--compute_input_type*` is NOT needed (it is for
  storage != MAC type, which gfx1201 does not ship).
- `rowcol_equivalence_harness.cpp` extended to per-tensor dtypes (f16|bf16|f8|bf8|f32,
  `--a-type/--b-type/--d-type`); fp8 uses the library's own OCP wrappers. Backward compatible:
  reproduces round 1's solution 10555 result exactly (16 groups, first_diff=256; USO on -> 1).
- Predictions P5-P7 stated below BEFORE the fp8 measurements.

## Next
- fp8/bf8 rowcol sweep running (48 cells: 4 input pairs x 3 output widths x row/col x uso off/on).
- Then Task 2 (ABBA cost on fp8 strata), Task 3 (end-to-end per-GEMM policy driver), Task 4, Task 5.

## Blockers
- None.

## Predictions stated before measurement
- **P5 (gate)**: USO refuses nothing for fp8/bf8/mixed on gfx1201. No refusal clause is
  dtype-dependent except the four MX* clauses, which sit inside `streamKUniformSummationOrderObstacle()`
  (Stream-K scope) and need MX block scaling; gfx1201 ships 0 MX logic files and no Stream-K fp8.
- **P6 (numerics)**: the exactly-one-axis partition and the `ceil(axis/MT) >= 2` threshold hold
  unchanged for fp8/bf8 including mixed. The mechanism is a per-macro-tile K-loop offset
  (StaggerUMapping), which is dtype-independent; the only dtype-sensitive term is
  `min_bpe -> strideShift -> max_staggerU` (origami.cpp:696-709, cited as implementation), and
  `max_staggerU` is dominated by `L2Tile = min(|WGM|, numMT_axis)` in this regime. The benchset
  confirms fp8 solutions ship live effective StaggerU (2..32).
- **P7 (output-quantization confound, new)**: for the same (A,B) and shape, a NARROW D (f8/bf8,
  1 byte) will show fewer non-uniform solutions than a wide D (f32) -- not because the summation
  order is uniform but because the output rounding grid absorbs the difference. If true, narrow-D
  "uniformity" is a precision artifact, not a guarantee, and USO's necessity must be judged on
  wide-D variants.

## Last-updated
2026-12-15T23:15:00-08:00

Summary:
- Phase BENCH. Task 1 mapping SOLVED: all 550 benchset rows now decode (round 1: 262).
- Key trap documented: logic filename type codes are ambiguous; read the ProblemType dict instead.
- Harness extended to fp8/bf8/mixed per-tensor dtypes; round-1 results reproduce exactly.
- fp8/bf8 row/column sweep running; predictions P5/P6/P7 recorded before measuring.
- No blockers; GPU shared with pt-graph-delta, all runs via gpu-lock.sh.
