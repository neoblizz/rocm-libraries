<!--
Copyright Advanced Micro Devices, Inc., or its affiliates.
SPDX-License-Identifier: MIT
-->
# Fix the K step for classic swizzled Stream-K operands

`pt/handoff-cell38-dtv-swizzle`: `9adc6cf7502` → `f0345c9ecef` (code) →
`ee0657f88a4` (tests). Standalone correctness fix, **not** a Stream-K enable.
No column-mode dependency. Evidence below is pinned to `db6dd744142`,
paths relative to `polymorphic-tensile/` unless specified.

**Change.** A pre-shuffled operand interleaves a matrix instruction's rows
in each K block. Disabling global split (GSU=0) lost that multiplier. The
second iteration could reread part of the first block, even on a whole tile.
In `projects/hipblaslt/tensilelite/tensilelite/Components/`,
`GSU.py:GSUOff.graIncrements` and `StreamK.py:StreamK._preShuffleRows` now
scale both the classic DirectToVgpr advance and the partial-tile start
by MatrixInstM (A) or MatrixInstN (B). Subtile, swizzled TDM and MX are
not new coverage. See `graph/edits/feature-enable-p3-cell38-dtv-swizzle.json:edges`.

**Correctness, not bitwise identity.** On gfx942, bf16 TN 16×7424,
batch 1, swizzled A, MI 16, DepthU 256, all three Stream-K variants failed
strict validation at K=512/1024/65536 before the fix (norm errors
0.71339/0.918258/1.00372). All passed after, matching the incumbent's
reported norms 1.55083e−6/8.42918e−7/0.00019338. Both passed K=256.
Only the longest case split tiles. `notes/codex-review-2.md:2276–2305`
binds the 32 validations to compiled images, not just names. Raw K logs
are not in git. Equal norms are not equal output bytes or a USO test.
B and MI 32 have CPU coverage only.

**Time and cost.** No valid pre-fix speed comparison, and no StaggerU-on
control: this incumbent has StaggerU=0. Post-fix K=65536, six ABBA blocks,
mean versus 272.654 µs incumbent (`data/feature_enable_p3_measured_gfx942.csv:33–35`):
static 277.252 (+1.69%), queue 273.169 (+0.19%), stealing 273.707 (+0.39%).
Guard floors 2.39%, 2.39%, 2.82%, respectively. No guarded win. Do not
interpret the graph as rollout authority (`notes/codex-review-4.md:R68`).
The fix changes two A immediates, not instruction count, registers,
arguments, packing or workspace. The split variants themselves still use
950,272 bytes. No claim about other kernels' performance.

**Recheck.** From `projects/hipblaslt/tensilelite` with rocisa built:

```sh
python3 -m pytest -q tensilelite/Tests/unit/characterization/_codegen/test_r7_gsu_reduce_char.py \
  tensilelite/Tests/unit/characterization/_codegen/test_r9_preshuffled_char.py
```

Local CPU: 53 passed; applying only the tests to `9adc6cf7502` fails the
four MI/operand step cases and the classic start. Targeted assembly replay
(`tools/codex_review_cell38.py:generate,check`, rocisa, gfx942) left the
normalized incumbent unchanged and corrected 255/256 wrong A window
origins to zero for static Stream-K. `tools/codex_review_swizzle_scope.py
ee0657f88a4` found no plain classic GSU=0 solution among 3,490 logic
files. Not a full CI run or new device measurement.
