# Which duplicate axis survives StaggerU on gfx1201?

**Verdict, December 17, 2026.** The graph correctly predicted **1,833/1,833
protected axes** on 1,297 distinct incumbent kernels. USO1 preserved both
axes in **1,297/1,297** cases. The prediction is a lower bound, not an
exact description of which sums round identically. In 163 cases the
at-risk axis also matched, all with 16-bit output. There were no other
exact-set misses. Three attempts failed the diagnostic check and are not
passes. [Scores](../orchestration/libsample/gfx1201/summary.json) ·
[All 823 strata](../orchestration/libsample/gfx1201/strata.csv) ·
[Gate receipts](../orchestration/libsample/gfx1201/receipts.jsonl).

**Question.** On the library's own selected kernel, which identical input
rows or columns yield bitwise identical output rows or columns? Does setting
uniform summation order to 1 (USO1) on that same kernel protect both?
OFF means USO **off**, with the usual stagger. This is a bitwise test, not
a timing study, a kernel search, or a test across batch sizes.

## Measured results

The graph adds one protection on each of 761 valid multi-start cases.
**598 had an observable difference to repair**: 296 on rows with an M
driver, 302 on columns with an N driver. The number passing both checks
rose from 699 to 1,297 on the same kernels. The other 163 had no observed
difference to repair on these inputs; that does not make OFF safe for both
axes on other data. All 536 valid single-start cases passed both checks
with OFF despite nominal `StaggerU=32`.

| Destination | Starts | Valid / tried | Protected axes passed | Exact sets | USO1 both |
|---|---:|---:|---:|---:|---:|
| f32 | 1 | 291/292 | 582/582 | 291/291 (100%) | 291/291 |
| f32 | ≥2 | 391/392 | 391/391 | 391/391 (100%) | 391/391 |
| f16 or bf16 | 1 | 245/246 | 490/490 | 245/245 (100%) | 245/245 |
| f16 or bf16 | ≥2 | 370/370 | 370/370 | 207/370 (55.95%) | 370/370 |
| **All** | | **1,297/1,300** | **1,833/1,833** | **1,134/1,297 (87.43%)** | **1,297/1,297** |

Among active f16 outputs the driver broke in **140/184 (76.09%)**;
among bf16 outputs, **67/186 (36.02%)**. All 163 misses were *at-risk
driver held*: 44 f16, 119 bf16, 0 f32. At the 600-attempt checkpoint,
512/597 sets were exact and all 85 misses were of this same kind (25 f16,
60 bf16, 0 f32). `summary.json:exact_misses,first_600_misses` lists each
ID; both `other` lists are empty. **Hypothesis:** rounding to a narrower
destination can hide a change in the accumulated sum. This comparison
does not isolate rounding: the typed kernels and problems also differ.

### Coverage and throughput

All 823 sampled joint strata had a valid incumbent, across 31 macro tiles
and 80 tile/depth triples. Each had **100% protected-axis and USO1 pass
rates**. There were 349 strata with one valid kernel and 474 with two;
these are small checks, not precise population estimates. `strata.csv`
reports counts, rates, failures and worker throughput per joint stratum.
Here are its input/layout margins (`summary.json:by_layout`):

| Input | Layout | Valid / tried | Protected axes passed | Exact sets | USO1 both | Valid / worker h |
|---|---|---:|---:|---:|---:|---:|
| bf16 | NN | 26/27 | 35/35 | 26/26 | 26/26 | 4,289.9 |
| bf16 | NT | 133/133 | 187/187 | 133/133 | 133/133 | 4,387.4 |
| bf16 | TN | 226/226 | 305/305 | 157/226 | 226/226 | 2,747.1 |
| bf16 | TT | 267/267 | 391/391 | 217/267 | 267/267 | 4,983.9 |
| f16 | NN | 26/27 | 35/35 | 26/26 | 26/26 | 4,055.3 |
| f16 | NT | 121/121 | 171/171 | 121/121 | 121/121 | 4,336.5 |
| f16 | TN | 226/227 | 309/309 | 202/226 | 226/226 | 2,712.3 |
| f16 | TT | 272/272 | 400/400 | 252/272 | 272/272 | 4,978.5 |

Both natural drivers were active in TN and TT. **Only N** was active in
NN and NT (34 and 150 valid cases). Both latter layouts had only f32
destinations. Do not turn their 100% exact rates into a layout rule.
Among cases without a prior UID or symbol hit, 1,630/1,630 protected axes,
1,019/1,135 exact sets and 1,135/1,135 USO1 pairs passed
(`summary.json:by_layout_driver,by_type_layout,by_prior`).

From first probe start to last exit, 10:13:18–10:49:11 PST, the wall rate
was **2,168.7 valid kernels/h** (2,153.028 s). The probes occupied
1,240.164 s, **3,765.0 valid kernels/worker h**. The remaining 912.864 s
include the first device-busy stop, lock gaps and checkpoints. This is
process throughput, **not** GPU utilization or GEMM speed. All accepted
receipts report HIP runtime and driver `70226015`, nominal clock property
2,520,000 kHz and the registered two-signal warning. No incumbent mismatches.

**Sensitivity.** The lock reported busy on the *postflight* of g0592–g0599,
after eight complete bitwise receipts with idle preflight. Acquisition
stopped, then resumed at g0600 with a new idle check. Keeping the untimed
results, as registered, does not enter a performance claim. Removing all
eight leaves 1,822/1,822 protected axes, 1,127/1,289 exact sets (87.43%),
1,289/1,289 USO1 pairs and 390/390 active f32 driver breaks
(`orchestration/ledger/ledger.jsonl:libsample_gfx1201_guard`,
`summary.json:guard_sensitivity`).

### Which f32 forecast was prospective?

The ≥95% driver-break prediction **passed on both denominators**:

| Registration | Active f32 candidates | Refused | Breaks / gated |
|---|---:|---|---:|
| Steering: `5ec8ac6967c:polymorphic-tensile/orchestration/libsample/wave2/freeze.json:cross_arch`, frame `6c9f4bd0b13` | 392 | g0001 | 391/391 |
| Local S1: `46767528691`, unlaunched suffix g0003–g1299 | 391 | none | 391/391 |

**g0001 was exposed**, not a fresh test of steering's forecast. It was
f16 → f32 NN, 1,024 × 768 × 1,024, UID `0uR2wM99RuKM`, N driver, eight
starts. Its probe completed at 10:13:19.561286 PST, before steering's
10:28:36 freeze. It remains invalid under the first stderr rule. The two
other refusals, g0000 and g0002, were single-start and outside both f32
claims (`predictions.jsonl` and `orchestration/ledger/libsample_gfx1201.jsonl`,
rows 1–3). There were no replacements.

The steering record is later than local S1. Of its 392 candidates, 97
probes had finished by 10:28:36 and g0263 straddled that instant. Counting
all started probes as exposed, the remaining **294/294** broke the driver.
Restricting further to probes not started at the 10:29:02 steering commit
gives **286/286**. These are nested checks, not independent replications
(`summary.json:cross_arch,driver_forecast`; `tools/gfx1201_axis/score.py:cross_arch`).
The source MI300X wave measured 310/313 on its active f32 cases
(`7f5a3304f92:polymorphic-tensile/orchestration/ledger/libsample_mi300x_wave2.jsonl`,
`status=ok`, `out=f32`, `prediction.starts>=2`, OFF driver `FAIL`).
The two architectures have different samples; no pooled or timing claim.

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

## Reproduction

From `polymorphic-tensile/`, these commands run on CPU. The score command
checks the accepted probe text against the ledger digests, reconstructs
the predicted and observed axes, and compares both report files byte for
byte. `--logs` additionally requires the original local logs, including
the three refusals. The original WSL build is not needed for offline replay.

```sh
export PYTHONPATH=tools:tools/demand
python3 -B -m unittest gfx1201_axis.test_axis detaxis.test_axis detaxis.test_frame
python3 -B tools/graph_core.py check
python3 -BO -m gfx1201_axis.score
```

The 24 direct tests and graph checks passed. With the local release from
`notes/baseline-gfx1201.md`, `python3 -B -m gfx1201_axis.frame` regenerated
the frozen inventory and sample byte for byte. Both local and offline
receipt replays matched `16ab2d79d9c`. A separate CPU check hashed the
typed `K/1024` reference repeated M×N times and matched all 2,594 exact
output digests. The 11 cumulative `ptq` ledger hashes matched their
respective attempt prefixes; **do not sum** those snapshots.

Acquisition entry points (historical, **not** instructions to relaunch):
`tools/gfx1201_axis/build.sh`, `python3 -B -m gfx1201_axis.frame --write`,
`python3 -B -m gfx1201_axis.worker freeze`, then after registration
`python3 -B -m gfx1201_axis.worker run [--until N]`. The worker obtains the
lock for each group of at most 24 attempts. The original worker at
`6c9f4bd0b13` ran only the first three; `6e719b8d326` governs the suffix.
After the last attempt, `python3 -B -m gfx1201_axis.score --logs --write`
published the accepted receipts and scores. The gate does not change
library code or propose a new product patch.
