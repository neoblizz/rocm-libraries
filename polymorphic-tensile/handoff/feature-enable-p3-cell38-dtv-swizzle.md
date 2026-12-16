<!--
Copyright Advanced Micro Devices, Inc., or its affiliates.
SPDX-License-Identifier: MIT
-->
# Handoff: swizzle MI factor in the GSU=0 K step and the Stream-K start (classic DirectToVgpr swizzle)

Branch: `pt/handoff-cell38-dtv-swizzle`, based on `polymorphic-tensile`. It has three commits:
1. the fix;
2. the tests;
3. this note.

The first two commits also apply cleanly to `develop`. Their four files are identical on both
bases. On develop 9adc6cf7502, the two test files pass (53 tests).

Research record: `polymorphic-tensile/notes/feature-enable.md` §12.6 on `pt/feature-enable-p3`
(session fix 7b38f497b2a). Graph records:
- `graph/edits/feature-enable-p3-cell38-dtv-swizzle.json`;
- `graph/patterns/feature-enable-p3-cell38-dtv-swizzle.json`.

Independent replay: codex-review-2 rounds 53–54 (`notes/codex-review-2.md` on `pt/codex-review-2`).

## What it changes

A host-swizzled A or B operand read through the classic DirectToVgpr (non-subtile) path is
stored as a run of MI-row swizzle blocks along K:
- device side: `swizzleGeometry` and the swizzled offsets of `graUnrollOffsets`;
- host side: `clients/common/include/testing_matmul.hpp:440-468`.

So one DepthU step covers MI × DepthU elements. `GSUOn.graIncrements` (GSU > 1) already applies
that factor. Two GSU = 0 paths did not, and every persistent and Stream-K kernel is GSU = 0:

- **`Components/GSU.py`, `GSUOff.graIncrements`.** The K step of a classic-swizzled A or B now
  scales by `MatrixInstM` (A) or `MatrixInstN` (B), as GSU > 1 does. Unchanged:
  - the subtile read, which keeps its own K step;
  - swizzled-TDM, already scaled by `SWIZZLE_BLOCK_ROWS`;
  - MX-scaled operands.
- **`Components/StreamK.py`, `_preShuffleRows`.** The start offset of a partial tile
  (`StreamKLocalStart × DepthU`) now carries the same factor on the classic path. Before, it was
  applied on the subtile path only. Both callers pass `tP` so that swizzled-TDM is identified
  exactly; TDM's start goes through the descriptor address, and `GlobalReadIncs` already scales
  it. MX-scaled operands stay unscaled.

[V] Generated-code effect on the measured kernels, gfx942 bf16, swizzled A, MI 16, DepthU 256.
Exactly two immediates change in each Stream-K variant:
- the Stream-K start: 256 → 4096 elements per iteration;
- the A global-read increment: 512 → 8192 bytes.

The re-emitted incumbent (GSU > 1) is byte-identical. No shipped classic-swizzle solution is
GSU = 0, so shipped kernels do not change. codex-review-2 checked this independently on the
machine code: reverting only the two A immediates in each post-fix Stream-K object reproduces the
pre-fix object exactly.

## Evidence (an MI300X node, gfx942)

**Validation.** The problem was a K sweep of the cell 38 shape:
- M = 16, N = 7424, TN, batch 1;
- bf16 A/B/C/D with f32 compute, `--swizzleA`;
- 118 784 outputs.

Arms:
- the incumbent (GSU > 1);
- three Stream-K variants of it: static (sk3), dynamic queue (sk4), dynamic queue plus work
  stealing (sk4_ws).

Each arm runs under `--verify_strict`, against compiled identities. The tables are
`feature_enable_p3.py ids` output, one for each of the pre- and post-fix builds.

| K | SK grid (items for 116 tiles) | pre-fix SK norm error (all three) | outside allclose [R] | post-fix norm, every arm = incumbent |
|---:|---:|---:|---:|---:|
| 256 | 116 | 6.20859e-07 (pass) | – | 6.20859e-07 |
| 512 | 116 | **0.71339 (FAIL)** | 108 200 | 1.55083e-06 |
| 1024 | 116 | **0.918258 (FAIL)** | 111 788 | 8.42918e-07 |
| 65536 | 232 | **1.00372 (FAIL)** | 117 079 | 0.00019338 |

**Sources.**
- Norms [M]: `~/pt-data/feature-enable-p3/remote942v5/cell38/k38{pre,post}/meta.csv` and logs
  (untracked); the cells are 3801, 3802, 3803 and 3800.
- Grid and the outside-allclose counts [R]: codex-review-2 rounds 53–54. Their check covered all
  72 calls, 32 strict validations, and both builds bound to their compiled machine code.

**Why K = 512 fails without a split.** At K = 512 and 1024 no tile is split: skTiles = 0 and the
grid is 116 items for 116 tiles. They still fail because the A advance is wrong on every K
iteration after the first. K = 256 is a single DepthU iteration, so it passes. At K = 65536, tiles
split and the start offset is wrong as well.

**Performance.** No speedup is claimed: an invalid result has no meaningful denominator. After the
fix, the production cell 38 (K = 65536) was timed in the v5 ABBA recording. Source:
`data/feature_enable_p3_measured_gfx942.csv`, cell 38.

| arm | mean (µs) | vs incumbent |
|---|---:|---:|
| incumbent | 272.654 | – |
| sk3 | 277.252 | +1.69% |
| sk4 | 273.169 | +0.19% |
| sk4_ws | 273.707 | +0.39% |

All three arms are inside the frozen bound and none is enabled. The fix makes these variants
correct; it does not make them faster.

## Costs

None at run time on the affected kernels. Only two immediates change: no added instructions,
registers, workspace or launch arguments. Kernels that do not take the new branch emit identical
code.

## Limitations

- Classic swizzle of a plain A or B only. Subtile, swizzled-TDM and MX-scaled operands keep their
  existing step and start. No Stream-K kernel of those kinds was measured, so their correctness
  under GSU = 0 is not established here.
- The GPU evidence covers one family: gfx942, bf16, swizzled A, MI 16, DepthU 256. The B-side and
  MI 32 cases are covered by the CPU codegen tests only.
- Validation is by `--verify_strict` norm. A displayed norm equal to the incumbent's is not a
  bitwise comparison.
- No shipped kernel exercises the path today. The fix matters for new GSU = 0 (persistent or
  Stream-K) variants of swizzled DirectToVgpr kernels, such as those that feature enablement
  creates.

## Tests

Characterization tests under `tensilelite/Tests/unit/characterization/_codegen/`:

- `test_r7_gsu_reduce_char.py`, `TestGSUOffGraIncrementsSwizzlePath`:
  - `test_classic_swizzle_steps_mi_rows[16|32-A|B]`: the GSU = 0 increment scales by MI, as GSU >
    1 does;
  - `test_unswizzled_subtile_and_mx_step_one_row`: the other paths are unchanged.
- `test_r9_preshuffled_char.py`:
  - `test_r9_stream_k_start_offset_scales_classic_swizzle_by_mi_rows` replaces the old test,
    which asserted an unscaled classic start;
  - `test_r9_stream_k_start_offset_is_unscaled_off_the_subtile_gate` keeps the unscaled cases.

On the pre-fix sources, 5 of the new tests fail: the four `test_classic_swizzle_steps_mi_rows`
cases and the classic start test. With the fix, all 53 tests in the two files pass.

```bash
cd projects/hipblaslt/tensilelite
PYTHONPATH=<rocisa build dir>:. python3 -m pytest \
  tensilelite/Tests/unit/characterization/_codegen/test_r7_gsu_reduce_char.py \
  tensilelite/Tests/unit/characterization/_codegen/test_r9_preshuffled_char.py -q
```
