# Which duplicate axis survives StaggerU on gfx1201?

**Question.** On the library's own selected kernel, which identical input
rows or columns yield bitwise identical output rows or columns? Does setting
uniform summation order to 1 (USO1) on that same kernel protect both?
OFF means USO **off**, with the usual stagger. This is a bitwise test, not
a timing study, a kernel search, or a test across batch sizes.

## Registered prediction

The [graph edit](../graph/edits/codex-gfx1201-axis-uso1.json) and
[per-case predictions](../orchestration/libsample/gfx1201/predictions.jsonl)
were committed at `6c9f4bd0b13` before the first dispatch. The
[freeze](../orchestration/libsample/gfx1201/freeze.json) pins the sample,
worker, assembled probe, executable, host libraries and device manifest.

* With one batch and one split, start at `s = StaggerU = 32`. Halve `s` until
  `s << shift <= floor(K / DepthU)`. Mapping 0 uses the M tile index;
  mapping 1 uses N. The number of distinct starts is `min(max(s, 1), T)`,
  where `T` is the tile count along that driver (round up). All sampled
  prefetch depths are 1 or 2. These are the existing graph predicates, not
  a gfx1201 fit: `tools/graph_core.py:effective_su,tiles_along,correctness`,
  `tools/gfx1201_axis/frame.py:forecast`. See also `9adc6cf750:projects/hipblaslt/tensilelite/tensilelite/KernelWriterAssembly.py:8487-8561`
  and `SolutionStructs/Solution.py:5531-5548` under the same directory.
* **One start protects both axes.** Otherwise M can change the summation
  order across rows, so predict **columns**; N protects **rows**. An at-risk
  axis can still pass on particular inputs. A mismatch on a protected axis
  falsifies the prediction. Exact agreement asks the stronger question:
  did *only* the predicted axes pass?
* USO1 clears stagger, mapping and shift. Predict **both**, adding one
  protected axis on each multi-start case. See `9adc6cf750:projects/hipblaslt/tensilelite/src/ContractionSolution.cpp:1683-1709,2066-2079`.
  The stock Origami projection is unchanged (`shared/origami/include/origami/types.hpp:config_t,staggerU_t`);
  this says nothing about elapsed kernel time.

The frozen OFF counts are 538 both (511 clamped to 0/1 and 27 limited by
one driver tile), 439 columns only, 323 rows only. A separate
[S1 forecast](../orchestration/libsample/gfx1201/driver.json), `46767528691`,
predicts at least 95% driver breaks for active **f32 destinations** in the
previously unlaunched suffix: 391 candidates before refusals. The threshold
is not part of the protected-axis rule.

## What was sampled

The inventory root `projects/hipblaslt/library/src/amd_detail/rocblaslt/src/Tensile/Logic/asm_full/gfx1201`
has 162 YAMLs and 13,928 `SolutionIndex:` occurrences (`rg --files -g '*.yaml'`
and `rg --count-matches 'SolutionIndex:' -g '*.yaml'`). This study uses the
12 GridBased HHS/HSS/BBS/BSS tables, not the whole tree. They cover f16
and bf16 inputs with f32 output in NN/NT/TN/TT, and same-type output in
TN/TT. N/T refer to the two input transpose flags, not the stagger driver.

`tools/gfx1201_axis/frame.py:read_table,describe,frame` reads positional
YAML via `tools/graph_origami/fresh.py:equality` and checks **every** exact
problem-to-source-index pair against the corresponding compressed release
table. It checks typed solution metadata, including macro tile, DepthU,
stagger and splits, rather than guessing from a name. Static-grid checks:
`tools/graph_origami/panel.py:local_kernel`. In contrast the wave-1 worker
used the same destination precision as the inputs and an Equality library
for bf16 (`orchestration/libsample/libsample_worker2.py:problem,libname`).
Wave 1's 1,458 `ok` rows contain 803 distinct `uid` values and 536 unequal
`logic_name_mt`/`kernel_mt` pairs (`orchestration/ledger/libsample_mi300x_wave1.jsonl`).
Those rows do not count toward this test.

[Inventory](../orchestration/libsample/gfx1201/inventory.json): 6,371
solution records, 96,096 exact problems. Sequential exclusions: 3,030
non-unit batches or degenerate axes, 24,564 auto/split GSU, 632 over the
80 MiB A+B+D limit. No vacuous axes or inexact unit references in the sample.
The remaining 67,870 keys cover 5,321 solution indices and 869 strata.

Strata cross input, destination, layout, `(MT0, MT1, DepthU)` and size.
Each of `max(M,N)` and K uses bins ≤512, 513–4,096 and >4,096. Two passes
in increasing stratum population take at most one available case per pass,
ranked by seeded SHA-256 (1217). Never reuse a UID or a kernel symbol.
Result: **1,300 candidates in 823 strata**, 31 macro tiles, 80 tile/depth
triples. These are not frequency-weighted library rates. The frozen
`prior_uid_or_symbol` flag matches 162 candidates against
`graph/steer7/exposure-ledger.json:keys`; no match is not proof of an
unseen code body or problem.

## Gate and accounting

On the local Radeon RX 9070 XT (gfx1201, WSL, ROCm 7.2), the shared release
is the baseline from `9adc6cf750` (`notes/baseline-gfx1201.md:3-6`). No
generator change, so no assembly A/B. `tools/gfx1201_axis/build.sh` adapts
`tools/detaxis/assemble.sh` and `tools/detaxis/frame.cpp:sample,fill,main`
with `tools/gfx1201_axis/local.patch:gate`. For each problem:

1. Ask for one OFF heuristic result (128 MiB workspace ceiling, f32 zero
   bias, f32 compute). Require the predicted release index, UID and kernel
   symbol hash. Refuse a different pick **before** dispatch; never replace it.
2. Require support for both descriptors with the same algorithm. Intercept
   one packed dispatch per call, check actual symbol, buffers, grid, sizes,
   strides, scalar and stagger/split words. Require identical launch metadata
   and packet bytes outside stagger bytes 6–7 across arms; also require
   stability across fills (`tools/graph_origami/fresh_probe.cpp:Packet,hipExtModuleLaunchKernel`,
   `tools/gfx1201_axis/local.patch:gate`).
3. Check all ones against `K / 1024` (alpha 2⁻¹⁰, beta 0), then repeat A
   rows or B columns with deterministic mixed-magnitude inputs. Compare every
   output bit pattern to row zero or column zero, respectively, **within**
   each arm. Require finite, nonempty output and identical replay from a
   different buffer poison. This does not require equal OFF/USO1 outputs.

`tools/gfx1201_axis/worker.py:decode,classify,gate,run` records each attempt
once in the [ledger](../orchestration/ledger/libsample_gfx1201.jsonl).
The first three attempts (g0000–g0002) returned zero but failed the original
empty-stderr rule. They remain **invalid**. Before g0003, `6e719b8d326`
[registered](../orchestration/libsample/gfx1201/termination.json) only the
exact two-signal warning from `tools/splitx/protocol.py:WARNING` as acceptable
nonempty stderr on successful exit. This does not clear the warning, replay
the three attempts, or change the packet and numerical tests.

Every batch runs under `orchestration/gpu-lock.sh` with `rocm-smi --showuse`
and WSL device and workload checks (`tools/gfx1201_axis/worker.py:LOCKED`).
SMI utilization, idle fraction and power cap are unavailable, not zero.
No counters or kernel timings. Rates count distinct valid incumbents, not
launches. Wall rate includes all gaps from first attempt to last exit;
per-stratum worker rate charges that stratum for all its probes, including
refusals, but excludes gaps (`tools/gfx1201_axis/score.py:tally,report`).
