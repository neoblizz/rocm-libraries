# Uniform summation order (USO): row- and column-wise equivalence on gfx1201

Session `uso` (branch `pt/uso`), phase 3 of case study 1.

**Scope.** Batch-size (across-M) invariance is out of scope (see [decisions.md](decisions.md)). The
determinism target is row-wise / column-wise equivalence: identical rows of op(A) must give bitwise
identical rows of D, and identical columns of op(B) must give bitwise identical columns of D.

**Evidence tags.** `[V]` verified from source (file:line). `[M]` measured on hardware. `[H]`
hypothesis, not yet established.

---

## Headline

USO is **not a feature this project needs to invent**. It already exists in hipBLASLt as a
first-class, documented, publicly exposed mode whose contract is *exactly* the row/column
equivalence this phase was asked to achieve, with a two-site enforcement gate and a dedicated
numeric test suite (`clients/tests/src/row_uniformity_gtest.cpp`, ~4000 lines). The useful questions
are therefore not "can we build USO" but: what does its gate actually refuse on gfx1201, does the
documented column half of the contract hold there as well as the row half, and what does it cost.

---

## Q1 — What USO is, exactly

### The user-facing surface `[V]`

| Surface | Where | Meaning |
|---|---|---|
| `HIPBLASLT_MATMUL_DESC_UNIFORM_SUMMATION_ORDER_EXT = 105` | `library/include/hipblaslt/hipblaslt.h:442` | per-matmul-descriptor `int32_t`: `-1` inherit handle (default), `0` off, `1` on. Other values → `HIPBLAS_STATUS_INVALID_VALUE`. |
| `hipblasLtSetUniformSummationOrder(handle, v)` / `hipblasLtGetUniformSummationOrder` | `hipblaslt.h:845,853`; impl `library/src/amd_detail/hipblaslt.cpp:823,838` | handle-level default. |
| `GemmPreference::setUniformSummationOrder(int32_t)` / `get…` | `library/src/amd_detail/hipblaslt-ext.cpp:119,128` | the C++ ext API's equivalent. |
| resolution of `-1` → handle value | `rocblaslt/src/rocblaslt_auxiliary.cpp:3924-3927` | desc value wins when not `-1`; otherwise `handle->uniform_summation_order`. |

So it **is** exposed to users, at three levels (handle, matmul descriptor, ext preference), and is
reachable from a framework without touching hipBLASLt internals.

Internally it is carried on the problem as
`ContractionProblemParameters::m_uniformSummationOrder` (default `-1`), with
`setUniformSummationOrder()` validating the `[-1,1]` range —
`tensilelite/include/Tensile/ContractionProblem.hpp:188-200,264`. It is deliberately **not** reset
by the parameter-reset path (`ContractionProblem.hpp:146`), and it participates in the problem's
equality/hash used for solution caching (`ContractionProblem_Detail.hpp:185-186,272`) — so a cached
selection made with the mode off cannot be reused with it on. `[V]`

### The documented contract `[V]`

Quoting `hipblaslt.h:442` (the normative statement of what USO promises):

> When enabled, hipBLASLt guarantees that if every row of op(A) is the identical vector, every row
> of the output matrix D is bitwise identical, and that if every column of op(B) is the identical
> vector, every column of D is bitwise identical (provided C, any bias or scale vectors, any block
> scales of op(A) (for rows) or op(B) (for columns), and the auxiliary buffer a gradient epilogue
> reads are uniform along the same dimension). This is uniformity within a single run; it is **not**
> run-to-run determinism.

Three things to notice, because they bear directly on this phase's framing:

1. **The contract is explicitly two-sided — rows *and* columns.** The spec's question 2 ("can USO
   be applied to get row-wise and/or column-wise equivalence") is answered affirmatively *by
   design*; what remains is to check the implementation delivers it on gfx1201. Note the asymmetry
   in the premise: rows are guaranteed against uniform **op(A)**, columns against uniform **op(B)**.
2. **The guarantee is within-run, not run-to-run.** This matches, rather than contradicts, the
   `su0-retune` E1(a) measurement that gfx1201 is already run-to-run deterministic with the stagger
   on, off and pinned (`su0-retune.md` §E1(a) `[M]`). USO is aimed at the defect that *does* exist
   (E1(b): the stagger splits 4096 identical rows into 16 distinct bitwise groups on solution
   10555), not at one that does not.
3. **It fails closed, loudly.** "hipblasLtMatmul() returns `HIPBLAS_STATUS_INVALID_VALUE` when no
   uniform-safe configuration exists for the resolved launch rather than silently producing a
   non-uniform result."

### How it is enforced `[V]`

Two gates share one implementation, so selection and launch cannot disagree:

- **Selection gate** — `ContractionSolution::uniformSummationOrderSupported(problem, hardware)`,
  `tensilelite/src/ContractionSolution.cpp:7006-7085`. Returns `true` immediately when the mode is
  off. Called from every library layer's filter: `SolutionLibrary.hpp:128-136,165`,
  `SingleSolutionLibrary.hpp:218-222,341`, `PredictionLibrary.hpp:275,344`,
  `MLPClassificationLibrary.hpp:174`, `GranularitySelectionLibrary.hpp:247`. It passes
  `requireSynchronizer=false` because the Synchronizer pointer is not allocated at heuristic time.
- **Launch gate** — `ContractionSolution::checkUniformSummationOrder(...)`,
  `ContractionSolution.cpp:7371+`, with `requireSynchronizer=true`.
- Both call **`ContractionSolution::uniformSummationOrderLaunchObstacle(...)`**,
  `ContractionSolution.cpp:7122-7369`, which returns an empty string when nothing objects and
  otherwise a prose reason plus a machine-readable `obstacleToken`.

Two diagnostics exist and are worth reusing rather than re-deriving:
- `TENSILE_DB` bit `0x400000` turns on a **refusal tally** (`uniformSummationOrderSelectionTallyReset` /
  `…TallyReport`, `ContractionSolution.cpp:7087-7110`, declared `ContractionSolution.hpp:504,514`).
  It counts solutions examined vs refused and histograms the refusal tokens — this is the direct way
  to answer "what does USO refuse on gfx1201", without writing a new sweep.
- `HIPBLASLT_USO_BYPASS_REFUSALS` bypasses a refusal and warns once per kernel+clause
  (`ContractionSolution.cpp:6845-6864`). Useful to *measure* a refused solution's non-uniformity
  rather than merely trusting the gate.

### What the mode changes, beyond filtering `[V]`

USO is not purely a filter; it also **re-aims the launch**:

- **StaggerU is clamped to 0.** `calculateAutoStaggerU()` sets
  `defaultStaggerUMapping = defaultStaggerU = defaultStaggerUStrideShift = 0` when the mode is on —
  `ContractionSolution.cpp:1705-1710`. The clamp's placement is load-bearing and commented as such:
  it sits *after* the `TENSILE_FIXED_STAGGERU*` env overrides (so an env override cannot reintroduce
  a stagger) and *below* the `staggerUParamsCache` write (so the cache keeps the real origami
  prediction for concurrent callers who did not ask for USO). The grouped variant
  `calculateGroupedAutoStaggerU()` (`:1722-1730`) applies the clamp if *any* problem in the group
  requests USO.
- **Stream-K grid steering.** `tensilelite/src/StreamK.cpp:66-144,266,295,377,451` takes a
  `uniformSummationOrderActive` flag through the magic-division and grid-selection path, and warns
  when the mode steered (`:266`) or could not steer (`:295`) the grid.

This is the crux of the tie-in with case study 1: **on a generated kernel, USO does not exclude
solutions for carrying StaggerU — it forces their StaggerU to 0 at launch.** The gate's
`ResolvedStaggerU` clause checks the *post-clamp* value, so for generated kernels it is unreachable
by construction; it only bites a handwritten custom kernel with a compiled-in stagger, which the
separate `CompiledInStaggerU` clause also catches (`:7339-7366`). The comment at `:7344-7357`
explains why this is sound: a generated kernel takes StaggerU exclusively from a packed internal
argument, so two solutions differing only in StaggerU emit byte-identical assembly — which
independently corroborates this project's Task 0 finding that StaggerU is codegen-inert
(`su0-retune.md` Task 0, `staggeru.md` §3). `[V]`

---

## Q3 (part) — The complete refusal taxonomy

Every clause of `uniformSummationOrderLaunchObstacle()` (`ContractionSolution.cpp:7122-7369`) plus
its StreamK helper `streamKUniformSummationOrderObstacle()` (`:6878-7004`). This is the library's
own answer to "which solution parameters break row equivalence", stated as code rather than
inferred. `[V]`

| Token | Clause | Line |
|---|---|---|
| `RocRollerStreamKBatch` | rocRoller Stream-K launches a single batch | 7149 |
| `RocRollerStreamKGrid` | rocRoller Stream-K grid unavailable | 7154 |
| `RocRollerStreamKSplit` | rocRoller Stream-K splits output tiles unevenly | 7165 |
| `CustomKernel` | handwritten custom kernel not declaring `customKernel.uniformSummationOrder` | 7170 |
| `StreamKAtomic` | `StreamKAtomic=1` — atomic fixup accumulates partial tiles in **arrival order** | 6889 |
| `UseInitialStridesCD` | disables the coordinate-agnostic store addressing the partials path relies on | 6902 |
| `PackedC0Index` / `PackedC1Index` | packed free index ⇒ per-column / per-element address VGPRs | 6914 / 6918 |
| `WaveSplitK` | `WorkGroup[2]>1` with `LocalSplitU<=1`: redundant lanes unmasked on the partials store | 6932 |
| `MXScaleFormat`, `MXBlockSize`, `MXMatrixInstK`, `MXScaleSwizzleGranule` | MX block-scaling geometries whose StreamK K-cut can land inside a scale granule | 6951-6997 |
| `StreamKGridZero` | resolved StreamK grid is 0 (guards grouped-GEMM callers) | 7190 |
| `SynchronizerNull` | Synchronizer/Flags pointer null (launch gate only) | 7215 |
| `ParallelReductionNotRowUniform` | parallel reduction not provably row-uniform — fails closed | 7232 |
| `StaticSplitNotRowUniform` | static (SK3) two-tile packing split is not row-uniform | 7284 |
| `DynamicQueueSKTiles` | dynamic queue splits only *some* tiles | 7302 |
| `UnknownReduction` | reduction neither tree nor parallel | 7310 |
| `GlobalAccumulation` | resolved GA ∉ {2,3,4} and not (GA ∈ {0,1} ∧ GSU ≤ 1) | 7326 |
| `ResolvedStaggerU` | post-clamp StaggerU ≠ 0 | 7340 |
| `CompiledInStaggerU` | handwritten kernel with a stagger the host cannot clamp | 7363 |

**Reading of the GlobalAccumulation clause (`:7315-7329`) `[V]`.** GA 2 (MultipleBuffer), 3
(MultipleBufferSingleKernel) and 4 (PartialsBuffer) are always row-uniform because each K-partition
writes its own buffer and a deterministic post-pass sums them in a fixed part order. GA 0 (none) and
1 (SingleBuffer) accumulate **atomically** once the effective GSU splits K, which is order-dependent
— so they are admitted only at effective GSU ≤ 1, where the kernel is a plain write to D. This is
the precise answer to the GSU/split-K half of question 3: **split-K does not break row equivalence
per se; atomic split-K does.** Note the gate uses the *resolved* GA, which can differ from
`sizeMapping.globalAccumulation` under AdaptiveGemmGSUA, and the *resolved* GSU including
`calculateAutoGSU` — so a solution shipping GSU=-1 is judged on what it will actually do.

**What the taxonomy does not mention is as informative as what it does.** No clause refuses on
DepthU, macro-tile size, workgroup mapping (WGM), LocalSplitU, or epilogue/accumulation dtype. The
implied claim is that these change *which* summation order is used but apply the *same* order to
every row — the order is a function of the tile, and every row of a tile shares it. That is
consistent with this project's E1(b) result that the row-uniformity break is governed by
`StaggerUMapping` (which index drives a *per-workgroup* K offset) rather than by tile geometry
(`su0-retune.md` E1(b) finding 3 `[H]`). Confirming it on gfx1201 is this session's measurement job.

---

## Open — Q2 (column half), Q4 (perf), Q5 (combined policy)

Status: in progress. Prior sessions established, on gfx1201 `[M]`:
- StaggerU does break **row** uniformity (16 distinct rows / 4096 on solution 10555, first diff at
  row 256 = macro-tile boundary); SU=0 collapses it to 1 group (`su0-retune.md` E1(b)).
- It is solution-dependent: 2 of 3 shapes stayed row-uniform with the stagger fully on.
- The existing USO gate refuses nothing on gfx1201 f16 (`batch-invariance.md`) — consistent with the
  analysis above, since gfx1201's generated solutions reach the gate with StaggerU already clamped
  and with row-uniform accumulation modes.
- Removing StaggerU costs 7-20% on small-batch shapes, recoverable via selection
  (`su0-retune.md`).

The **column** half of the contract has not been measured by any prior session in this project; no
column-uniformity harness exists (only `row_uniformity_harness.cpp`). That is the main gap.
