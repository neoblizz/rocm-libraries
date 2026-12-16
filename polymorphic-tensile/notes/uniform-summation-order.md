# Uniform summation order (USO): row- and column-wise equivalence on gfx1201

Session `uso` (branch `pt/uso`), phase 3 of case study 1.

**Scope.** Batch-size (across-M) invariance is out of scope (see [decisions.md](decisions.md)). The
determinism target is row-wise / column-wise equivalence: identical rows of op(A) must give bitwise
identical rows of D, and identical columns of op(B) must give bitwise identical columns of D.

**Evidence tags.** `[V]` verified from source (file:line). `[M]` measured on hardware. `[H]`
hypothesis, not yet established.

---

## Graph-edit framing (standing directive, 2026-12-15)

Per the orchestrator's standing directive, USO-mandatory is stated as a **graph edit** with deltas
**predicted from the graph structure** and GPU runs used only to *validate* those predictions. No
re-tuning was performed in this session.

**The edit.** `E = (clamp, StaggerU, 0)`, applied at *runtime* rather than in the logic files:
setting `HIPBLASLT_MATMUL_DESC_UNIFORM_SUMMATION_ORDER_EXT=1` clamps the `StaggerU`,
`StaggerUMapping` and `StaggerUStrideShift` nodes to 0 (`ContractionSolution.cpp:1705-1710`) and
rewires the selection edge by inserting the `uniformSummationOrderSupported()` filter into every
library layer.

Four predictions were derived from the graph **before** the corresponding measurement, and each was
then checked:

| # | Prediction (from graph structure) | Basis | Validation | Verdict |
|---|---|---|---|---|
| P1 | The edit is **codegen-inert**: StaggerU reaches the kernel only as a packed runtime argument, so no assembly changes and USO's numeric effect is identical to removing StaggerU. | `ContractionSolution.cpp:7344-7357`; phase-2 Task 0 | control arm `TENSILE_FIXED_STAGGERU=0, mode off` vs `mode on` | **confirmed** — identical (60/60 both) |
| P2 | The **selection edge is inert on gfx1201**: every refusal clause requires Stream-K, atomic accumulation, a packed index, MX scaling or a handwritten kernel — none of which gfx1201's shipped generated solutions carry. So the filter removes nothing. | the 19-clause taxonomy, Q3(a) | 780-algo sweep + 8 layout cells + 120 benchset cases | **confirmed** — 0 refusals everywhere |
| P3 | Equivalence breaks **iff** origami issues a stagger ∧ the resolved mapping selects that axis ∧ the axis spans ≥ 2 macro-tiles. | `origami.cpp:618-829`, `:627` | per-solution outcomes at 64/128/256 tokens | **confirmed** — 180/180 |
| P4 | Because of P1, the edit's **performance delta equals the StaggerU-removal delta** already measured in phase 2 (geomean ≈ +7%). | P1 | independent ABBA A/B via the runtime flag | **confirmed** — +5.87% vs +6.81%/+7.92% |

P1 and P2 together are why this edit is cheap to reason about: the only live wire is the stagger
itself. P3 is the part that is genuinely new — it turns "which GEMMs need the edit" from a
measurement question into arithmetic. P4 is a cross-method replication, not a fresh cost.

**Ownership.** This note covers row/column-equivalence correctness and the cost of USO itself.
The reusable graph-edit *procedure* and the *compensation* for the stagger's removal are owned by
session `staggeru` (`notes/graph-edit-procedure.md`, branch `pt/staggeru`) and are deliberately not
duplicated here; §Q5 points at them rather than restating them.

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

## Q2 — Does USO deliver row *and* column equivalence on gfx1201?

**Answer: yes, on every solution tested, for both halves of the contract. And it is not optional —
with the mode off, every solution the library can run breaks one of the two axes.**

### The harness, and a correction to how prior results were labelled

`bench/gfx1201/rowcol_equivalence_harness.cpp` (new) tests both clauses explicitly in
hipBLASLt-native terms, where `D = op(A)[M,K] · op(B)[K,N]` and D is `[M,N]` **column-major**:

- `--mode row`: every **row of op(A)** is filled with one identical K-vector ⇒ all M rows of D are
  the same mathematical product. Row *i* of D is **strided** (`d[j*M+i]`).
- `--mode col`: every **column of op(B)** is filled with one identical K-vector ⇒ all N columns of
  D are the same product. Column *j* of D is **contiguous** (`d[j*M …]`).

It sweeps fp16/bf16, all four transpose combinations, USO off/on, and **every algo
`hipblaslt_ext::getAllAlgos` returns** — applying `matmulIsAlgoSupported()` per algo, which is where
the USO selection gate actually runs. Build with `bench/gfx1201/build_rowcol_harness.sh`; sweep
driver `bench/gfx1201/uso_rowcol_sweep.sh`.

**Correction worth recording.** `bench/gfx1201/row_uniformity_harness.cpp` (phase 2) fills every row
of the PyTorch activation matrix X and compares contiguous blocks of D. In the TN mapping it uses, X
is the hipBLASLt **B** operand and those blocks are hipBLASLt **columns** of D. So despite its name
it measured the **column** clause. The new harness reproduces its headline number exactly —
solution 10555 at 4096×2048×4096 f16 TN gives **16 distinct groups, first difference at index
256** — under `--mode col`, and shows that same solution is perfectly **row**-uniform. `[M]`
This does not change any phase-2 conclusion about StaggerU; it relabels which axis was measured.

### Full solution-space sweep `[M]`

4096×2048×4096, f16, TN, every algo (`--all`), 1 repeat. Raw per-solution CSV:
`bench/gfx1201/results/uso_rowcol_4096x2048x4096_f16_TN.csv`.

| | row clause | column clause |
|---|---|---|
| USO off — uniform | 589 / 780 | 191 / 780 |
| USO off — **non**-uniform | **191** | **589** |
| USO on — uniform | **780 / 780** | **780 / 780** |
| refused by `matmulIsAlgoSupported` | 827 | 827 |

Cross-tabulating the two columns per solution index gives the striking structural result:

- solutions breaking **both** axes: **0**
- solutions safe on **both** axes with USO off: **0**
- solutions breaking **exactly one** axis: **780 / 780**

So on gfx1201 the choice with USO off is not "most solutions are fine, a few are not" — it is
**every single runnable solution sacrifices one axis or the other.** Row/column equivalence is
unobtainable by solution selection alone; it requires the mode. `[M]`

The breakage is also quantized, not noisy: the distinct-group counts are only ever 1, 8 or 16
(col: 191×1, 589×16; row: 589×1, 19×8, 172×16), and the first difference lands on a macro-tile
boundary. That is the signature of a per-workgroup K-loop offset — i.e. StaggerU — and not of
anything else. `[M]`

### Across dtypes and layouts `[M]`

`bench/gfx1201/results/uso_rowcol_layout_grid.csv`, 4096×2048×4096, first 150 admissible algos per
cell. `ran` = algos actually launched; `refused` = rejected by `matmulIsAlgoSupported()`.

| dtype | layout | ran | USO off: row non-unif | USO off: col non-unif | USO on (both axes) | refused off → on |
|---|---|---|---|---|---|---|
| f16 | TN | 150 | 0 | **150** | 0 | 790 → 790 |
| f16 | NN | 36 | 13 | 23 | 0 | 666 → 666 |
| f16 | NT | 19 | 2 | 17 | 0 | 525 → 525 |
| f16 | TT | 150 | **129** | 21 | 0 | 1 → 1 |
| bf16 | TN | 150 | 0 | **150** | 0 | 400 → 400 |
| bf16 | NN | 17 | 13 | 4 | 0 | 665 → 665 |
| bf16 | NT | 18 | 2 | 16 | 0 | 524 → 524 |
| bf16 | TT | 150 | **136** | 14 | 0 | 0 → 0 |

Three results, all consistent across every cell:

1. **The exactly-one-axis partition holds universally.** In every cell,
   (row-uniform count) + (column-uniform count) = `ran`. fp16 and bf16 behave identically in kind.
2. **USO achieves 100% uniformity on both axes in every cell** — 8/8 dtype×layout combinations,
   every algo. `[M]`
3. **USO refuses nothing.** The `refused` count is *identical* with the mode off and on, in all 8
   cells and in the full 780-algo sweep. The refusals are ordinary problem/layout support
   rejections, not USO rejections. This confirms `batch-invariance.md`'s observation and extends it
   to bf16 and all four layouts. **On gfx1201 the USO gate is inert as a filter** — which follows
   directly from the Q1 source analysis: gfx1201's generated solutions reach the gate with StaggerU
   already clamped to 0, with no Stream-K, and with row-uniform accumulation modes, so no clause
   fires. `[M]` + `[V]`

### "USO refuses nothing" extended to the stratified benchset `[M]`

The sweeps above cover f16/bf16 only, because the harness encodes those. The narrower *gate*
question — is the mode ever unusable? — can be asked for any dtype through `hipblaslt-bench`, since
the API returns `HIPBLAS_STATUS_INVALID_VALUE` "when no uniform-safe configuration exists for the
resolved launch" (`hipblaslt.h:442`). `bench/gfx1201/uso_gate_coverage.py` runs each sampled
benchset case twice, with the mode off and on; a case that runs off and fails on is a refusal.

120 cases sampled evenly across `data/benchset_gfx1201.csv`:

| dtype code | cases | refused | | transpose | cases |
|---|---|---|---|---|---|
| `BSS` (bf16→f32) | 33 | 0 | | TN | 42 |
| `HSS` (f16→f32) | 33 | 0 | | TT | 35 |
| `HHS` (f16) | 20 | 0 | | NN | 26 |
| `BBS` (bf16) | 17 | 0 | | NT | 17 |
| `I8II` (int8→int32) | 11 | 0 | | | |
| `D` (f64) | 4 | 0 | | | |
| `S` (f32) | 2 | 0 | | | |
| **total** | **120** | **0** | | | |

**Zero refusals**, across seven type codes including int8 and f64 and all four transposes. The
"USO is inert as a filter on gfx1201" result is not an artifact of the two dtypes the numeric
harness supports.

Coverage limit, stated rather than implied: 262 of 550 benchset rows have an unambiguous
`hipblaslt-bench` dtype mapping (the map is imported from `make_e2_jobs.py` rather than re-derived).
The 288 excluded rows are the mixed fp8 codes (`F8B8SS`, `B8F8BH`, …) that `su0-retune.md` also
declined to guess at, because `--compute_input_type*` is a different dispatch path and easy to
mis-specify silently. Those strata are **unmeasured here, for both the gate and the numerics**.

**Which axis breaks is set by the layout, not by chance.** TN (the PyTorch `nn.Linear` layout)
breaks the **column** clause almost universally (150/150 in both dtypes); TT breaks the **row**
clause for most solutions (129/150 and 136/150). NN and NT are mixed. The mechanism is in the
repo's own words at `clients/tests/src/row_uniformity_gtest.cpp:3835`: *"Mapping 1 staggers by the N
tile index, which keeps rows uniform but not columns."* `StaggerUMapping` selects which workgroup
index drives the K-loop offset, and the transpose decides which matrix dimension that index runs
along. `[V]` + `[M]`

This upgrades `su0-retune.md` E1(b) finding 3 from `[H]` to well-supported: it is the mapping, and
the two mappings are complementary. Note the resolved mapping is chosen per launch by
`origami::select_staggerU` for persistent kernels (`ContractionSolution.cpp:1626-1660`), so it is
not simply a property of the shipped solution record.

### Across the LLM projection shapes, by token count `[M]`

`bench/gfx1201/results/uso_rowcol_shape_grid.csv`, f16 TN, first 150 admissible algos per cell.
Shapes are the `shapes.sh` LLM projections; `tokens` is the PyTorch batch/token count
(= hipBLASLt N). Counts are **non**-uniform solutions out of 150.

| tokens | row clause, USO off | column clause, USO off | both clauses, USO on |
|---|---|---|---|
| 16 | 0 / 150 on all 6 shapes | **0 / 150 on all 6 shapes** | 0 |
| 512 | 0 (one shape: 1) | **150 / 150 on all 6 shapes** | 0 |
| 4096 | 0 | **150 / 150 on all 4 shapes run** | 0 |

**The defect is token-count dependent, and small token counts are already safe.** At 16 tokens
every solution is uniform on both axes *without* the mode; from 512 tokens up, the column clause
fails on every solution tested, on every projection shape. Two mutually reinforcing reasons: with
N=16 the whole column axis fits inside one macro-tile along N, so all columns share one stagger
offset, and there are only 16 columns to disagree. `[M]` + `[H]` for the mechanism.

Practical reading: **decode-style inference (1-16 tokens) is already row/column uniform on gfx1201;
prefill and training batches are not.** An RL workload that scores long sequences or batches
prompts is squarely in the failing regime.

Two cells (`llama3-70b-q-t4096`, `qwen2.5-7b-down-t4096`) were not run: the sweep was stopped to
release the shared GPU. Every completed cell at tokens ≥ 512 agrees, so this is a breadth gap, not
a contested result.

### What this means for the RL "zero logP difference" goal

For a PyTorch `nn.Linear` (TN), the axis that breaks is the **column** axis of hipBLASLt's D —
which is the axis along which **tokens** are laid out. In PyTorch's row-major `[tokens, features]`
view, that is: *two identical token rows in the same batch can produce bitwise different logits.*
That is a real, directly relevant defect, it is present on 150/150 solutions tested, and USO
removes it. `[M]`

---

## Q3 (a) — The complete refusal taxonomy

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
(`su0-retune.md` E1(b) finding 3 `[H]`). Q3(b) below confirms that on gfx1201 and makes it `[M]`.

---

## Q3 (b) — Predicting a stagger-free launch from origami

The resolved StaggerU is not a property of the shipped solution: for persistent kernels
`calculateAutoStaggerU()` delegates to `origami::select_staggerU()`
(`ContractionSolution.cpp:1626-1660`). That function is the analytical model this project wants to
extend, and it is small enough to state exactly. `shared/origami/src/origami/origami.cpp:618-829`. `[V]`

**Its own definition of the mapping** (`origami.cpp:626-628`): *"StaggerUMapping (SUM): which WG
dimension determines the K-offset (0=M, 1=N)"*. This is the independent confirmation of the
mechanism behind the measured row/column partition — mapping 0 varies the K-offset along M (breaking
**rows**), mapping 1 along N (breaking **columns**), which is exactly what
`row_uniformity_gtest.cpp:3835` asserts and what the sweep measured.

**The conditions under which it returns no stagger at all** — i.e. the launch is row- *and*
column-uniform without USO. Each is a cheap closed-form test on `(M, N, K, batch, MT, dtype)`:

| # | Condition | Line |
|---|---|---|
| 1 | any of M, N, K, batch < 1 | 655 |
| 2 | arch is gfx1250 | 658 |
| 3 | **`batch != 1`** — batched GEMM never staggers | 678 |
| 4 | **`numMT_K > 64`** where `numMT_K = ceil(K / MT_K)` | 681 |
| 5 | `split_factor > 1` (split-K) | 685 |
| 6 | **`max_staggerU == 1`** | 707 |
| 7 | working set > 0.95 × L2 domain capacity | 783 |
| 8 | **final `out_staggerU <= 2`** | 827 |

with

```
strideShift   = min s < 5 such that (MT_K * min(bpe_a, bpe_b)) << s  >=  128   # L2 line bytes
max_staggerU  = min( floor_pow2( numMT_K >> strideShift ), 32 )
L2Tile_N      = min(|WGM|, numMT_N)        # row-major WGM; numMT_N = ceil(N / MT_N)
L2_value      = min( L2Tile_{M or N}, max_staggerU )
```

Two consequences worth stating plainly:

- **Condition 3 means batched GEMMs are already uniform on both axes on gfx1201**, for free, with no
  mode set. `[V]`
- **Condition 8 explains the measured 16-token result.** At 16 tokens, `numMT_N = ceil(16/MT_N) = 1`
  for every shipped `MT_N` (all ≥ 16), so `L2Tile_N = 1`, so under mapping 1 `L2_value = 1`, so
  `out_staggerU = next_pow2(1) = 2`, which trips `out_staggerU <= 2` and returns
  `{0, 0, 0}`. The library issues no stagger, and both clauses hold. That is the source-level
  account of the measured "0/150 non-uniform at 16 tokens". `[V]` explaining `[M]`.

### StaggerU is the *whole* mechanism — control experiment `[M]`

The Q1 source reading says USO's only effective action on gfx1201 is the StaggerU clamp. That is a
claim about numerics, and it is testable independently of the mode: force the stagger off with
`TENSILE_FIXED_STAGGERU=0` (0 is a real value here — "unset" is `SIZE_MAX`, `AMDGPU.hpp:432-437`)
while leaving **USO off**, so the stagger is gone but nothing else about the mode applies.

`bench/gfx1201/uso_mechanism.sh control`, llama3-8b-q at 512 tokens (M=4096, K=4096, N=512), f16
TN, first 60 admissible algos. Non-uniform counts:

| arm | row clause | column clause |
|---|---|---|
| `base` — USO off, stagger as resolved | 0 / 60 | **60 / 60** |
| `su0` — USO off, `TENSILE_FIXED_STAGGERU=0` | 0 / 60 | **0 / 60** |
| `uso` — USO on | 0 / 60 | **0 / 60** |

**`su0` reproduces `uso` exactly.** Removing the stagger alone recovers every bit of the column
uniformity that the mode recovers, so on gfx1201 StaggerU accounts for *all* of the measured
non-uniformity and USO's clamp is the whole of its numeric effect. The Q1 source reading is
confirmed on the numerics side, not just by reading. `[M]` confirming `[V]`

This also resolves the `numMT_K > 64` tension noted above: since the K=4096 breakage *is* the
stagger, the solutions admissible at that shape must have `MT_K ≥ 64` (so `numMT_K ≤ 64` and
condition 4 does not fire). The earlier `DepthU=32` observation came from a different shape
(K=2048, where `numMT_K = 64`), so there was never a contradiction — only two different admissible
sets. `[M]`

The practical corollary for case study 1 is strong: **on gfx1201, "remove StaggerU" and "turn USO
on" are the same intervention numerically.** They differ only in mechanism (a library rebuild with
converted logic files vs. a runtime flag) and in blast radius (global vs. per-GEMM).

### StaggerUMapping selects the axis — direct causal test `[M]`

`bench/gfx1201/uso_mechanism.sh mapping`. One solution (10555, `MT128x256x32`), one shape
(4096×2048×4096 f16 TN), mode off, with `TENSILE_FIXED_STAGGERU` and
`TENSILE_FIXED_STAGGERU_MAPPING` pinned. Entries are distinct-group counts (1 = uniform), with the
first differing index in brackets. `bench/gfx1201/results/uso_mapping.csv`.

| StaggerU | mapping | row clause | column clause |
|---|---|---|---|
| 0 | 0 | 1 | 1 |
| 0 | 1 | 1 | 1 |
| 8 | **0** | **8** [128] | 1 |
| 8 | **1** | 1 | **8** [256] |
| 32 | **0** | **16** [128] | 1 |
| 32 | **1** | 1 | **16** [256] |

Four things fall out, all on one solution with everything else held fixed:

1. **`StaggerU=0` is uniform on both axes under either mapping.** The mapping is irrelevant when
   there is no stagger — as it must be.
2. **Mapping 0 breaks rows only; mapping 1 breaks columns only.** Perfectly complementary, which is
   the direct causal confirmation of the complementary partition measured across the solution space,
   and of `origami.cpp:627` ("0=M, 1=N") and `row_uniformity_gtest.cpp:3835`. This promotes
   `su0-retune.md` E1(b) finding 3 from `[H]` to `[M]`.
3. **The group count tracks the stagger amount** (8 → 8 groups, 32 → 16), reproducing the graded
   response phase 2 saw.
4. **The first difference lands exactly on the staggered axis's macro-tile boundary**: index 128 for
   rows and 256 for columns, and the solution's macro-tile is `MT_M=128, MT_N=256`. This pins the
   mechanism to a per-macro-tile K-loop offset with no ambiguity left.

### A closed-form predictor for the column clause `[M]`

`bench/gfx1201/uso_mechanism.sh threshold` sweeps the token count at one shape (M=4096, K=4096,
f16 TN, mode off, 60 algos). `bench/gfx1201/results/uso_threshold.csv`:

| tokens (N) | 8 | 16 | 32 | 64 | **128** | 256 | 512 | 1024 |
|---|---|---|---|---|---|---|---|---|
| column clause non-uniform / 60 | 0 | 0 | 0 | 0 | **43** | 60 | 60 | 60 |
| row clause non-uniform / 60 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |

The crossover is sharp and sits at 128 tokens, where the solution set splits. Testing the obvious
candidate rule — *a solution breaks the column clause exactly when the N axis spans more than one
macro-tile*, i.e. `ceil(N / MT_N) ≥ 2` — against the per-solution data at 64, 128 and 256 tokens:

| tokens | predicted break / actual break | predicted uniform / actual uniform | mispredictions |
|---|---|---|---|
| 64 | — | 60 / 60 | **0** |
| 128 | 43 / 43 | 17 / 17 | **0** |
| 256 | 60 / 60 | — | **0** |

**180/180 correct.** At 128 tokens the 17 uniform solutions are exactly those with `MT_N = 128`
(one tile) and the 43 broken ones are exactly those with `MT_N = 64` (two tiles). `[M]`

So the full predictor, with no measurement required, is:

> The column clause breaks ⟺ origami issues a stagger (the eight conditions above) **and** the
> resolved `StaggerUMapping` is 1 **and** `ceil(N / MT_N) ≥ 2`.
> The row clause breaks ⟺ the same, with mapping 0 and `ceil(M / MT_M) ≥ 2`.

This is the analytical-model result this project is after: whether a given (problem, solution) pair
is row/column equivalent is decidable from the parameter graph, with zero benchmarking.

---

### Q3 consolidated — per-parameter verdicts

Each parameter the spec asks about, with which axis it breaks, why, and whether USO fixes it.
"Fixed by USO" means the gate refuses the configuration, or the mode changes the launch so the
configuration becomes uniform.

| Parameter | Breaks rows | Breaks cols | Mechanism | Fixed by USO? |
|---|---|---|---|---|
| **StaggerU** (with mapping 0) | **yes** | no | per-M-macro-tile K-loop offset | **yes** — clamped to 0 (`:1705-1710`) `[M]` |
| **StaggerU** (with mapping 1) | no | **yes** | per-N-macro-tile K-loop offset | **yes** — same clamp `[M]` |
| **StaggerUMapping** | — | — | selects *which* axis the above breaks | yes — zeroed with the stagger `[M]` |
| **StaggerUStrideShift** | no | no | scales the offset's stride; does not change which WG gets which offset | zeroed too `[V]` |
| **GSU / split-K with GA ∈ {2,3,4}** | no | no | each K-partition has its own buffer, summed in fixed part order | n/a — already uniform `[V]` |
| **GSU / split-K with GA ∈ {0,1}, GSU > 1** | **yes** | **yes** | **atomic** accumulation, order = arrival order | **yes** — refused (`GlobalAccumulation`, `:7326`) `[V]` |
| **Stream-K, atomic fixup** | yes | yes | partial tiles accumulate in arrival order | yes — refused (`StreamKAtomic`) `[V]` |
| **Stream-K, tree/parallel reduction** | depends on the split | depends | uniform iff every tile splits alike | yes — refused unless proven row-uniform (`StaticSplitNotRowUniform`, `ParallelReductionNotRowUniform`, `DynamicQueueSKTiles`) `[V]` |
| **Stream-K grid** | — | — | — | the mode also **steers** the grid to a uniform one where it can (`StreamK.cpp:266,295`) `[V]` |
| **DepthU (MT_K)** | no | no | changes the order *within* a tile, identically for every row and column of that tile | n/a — no clause, and none needed `[V]`+`[M]` |
| **Tile size MT_M / MT_N** | no | no | same: order is a function of the tile | n/a — but MT_M/MT_N set the *threshold* at which a stagger becomes visible (`ceil(N/MT_N) ≥ 2`) `[M]` |
| **Workgroup mapping (WGM)** | no | no | reorders which WG does which tile, not the K order within one | n/a — but feeds origami's L2 tile and so the stagger choice `[V]` |
| **LocalSplitU** | no | no | fixed intra-workgroup reduction tree | n/a `[V]` |
| **WaveSplitK** (WG[2]>1, LocalSplitU≤1) | yes | yes | redundant lanes unmasked on the Stream-K partials store | yes — refused, **but only inside the Stream-K scope** (`:6932`); every shipped gfx1201 WaveSplitK solution has StreamK=0, and the comment at `:6925-6931` says refusing those "would buy nothing" `[V]` |
| **Handwritten custom kernels** (incl. M=1 paths) | unknown per kernel | unknown | frozen assembly | yes — refused unless the kernel declares `customKernel.uniformSummationOrder` (`:7170`), plus a separate refusal for a compiled-in stagger (`:7363`) `[V]` |
| **Epilogue / accumulation dtype** | no | no | applied elementwise after the reduction | n/a — no clause. The API instead makes it the **caller's** obligation that C, bias, scale and gradient-aux buffers are uniform along the tested axis (`hipblaslt.h:442`) `[V]` |
| **Batching (batch > 1)** | no | no | origami returns no stagger at all when `batch != 1` | n/a — already uniform `[V]` |

The short version: **on gfx1201 only StaggerU actually breaks equivalence** (confirmed by the
control experiment), and the rest of the taxonomy is the gate being correct about configurations
gfx1201 does not currently ship — but which gfx942 Stream-K work (case study 2) will.

---

## Q4 — What USO costs on gfx1201

`bench/gfx1201/uso_perf_ab.sh` + `analyze_uso_perf.py`. Same binary, same library, same shipped
logic — the only difference between arms is `--uniform_summation_order off|on`. 8 LLM projection
shapes × 6 token counts × 3 repeats, f16 TN, **ABBA interleaved** (`off, on, on, off`) so the two
arms sit symmetrically about each cell's midpoint and monotonic drift cancels. Timing is
`--adaptive`, which samples until the mean's relative standard error converges and reports a
convergence status.

**The noise floor is measured, not assumed:** each cell also runs two *extra* OFF measurements
(`N1`, `N2`) through the same interleaving, and `|N1−N2|` is that cell's floor. Median floor:
**0.80%**. Cells whose own floor exceeded 5%, and runs the adaptive timer reported as
non-converged, are dropped rather than averaged in — 87 of 144 cells survived. That attrition is
itself a result: WSL has no clock pinning, and the small-token shapes are intrinsically hard to
measure here.

Positive = USO is slower. `bench/gfx1201/results/uso_perf_cells.csv`. `[M]`

| tokens | n | geomean | median | worst | best |
|---|---|---|---|---|---|
| 1 | 9 | **−2.88%** | −0.18% | +1.58% | −19.81% |
| 16 | 12 | **+9.45%** | +5.07% | +37.24% | −0.29% |
| **128** | 15 | **+24.06%** | +18.85% | **+65.51%** | −1.38% |
| 512 | 16 | **+4.09%** | +4.48% | +12.94% | −1.63% |
| 2048 | 18 | **+0.56%** | −0.07% | +10.51% | −2.12% |
| 8192 | 17 | **+1.01%** | +0.31% | +7.56% | −0.72% |
| **all** | 87 | **+5.87%** | +0.82% | +65.51% | −19.81% |

Worst individual cells are all at 128 tokens: `qwen2.5-7b-down` **+65.5%** and **+62.7%** (two
repeats, floors 1.1% and 3.6%), `llama3-8b-gateup` **+46.7%** and **+42.2%**.

**The cost is strongly non-monotonic in token count**, peaking at 128 and falling to roughly the
noise floor by 2048. At 1 token it is zero or slightly negative — that shape takes the skinny
`wvSplitK` path, which carries no stagger for USO to remove.

### Cross-check against su0-retune `[M]`

The control experiment showed USO ≡ "StaggerU removed" *numerically*. The perf data says the same
thing *independently*: this session's overall geomean is **+5.87%**, against `su0-retune.md`'s
**+6.81%** (two-library fairpair) and **+7.92%** (same binary, `TENSILE_DISABLE_STAGGERU=1`) on its
LLM set. Three measurements, three different mechanisms — a runtime matmul-descriptor flag, an
environment lever, and a rebuilt library with converted logic files — agreeing to about one point.

The per-bucket shapes also agree, with one divergence worth stating rather than smoothing over:

| tokens | this session (USO flag) | su0-retune (two-library) | su0-retune (env lever) |
|---|---|---|---|
| 16 | +9.45% | +14.77% | +16.95% |
| 128 | **+24.06%** | **+14.18%** | **+19.97%** |
| 512 | +4.09% | +8.50% | +6.84% |
| 2048 | +0.56% | +0.01% | −0.33% |
| 8192 | +1.01% | +0.64% | +1.40% |

Same shape, same sign everywhere, same collapse to ~0 by 2048. The 128-token bucket is the one
where they differ most (+24% vs +14%), which is also the bucket with the largest spread in both
studies. Different shape sets and timing methods; not reconciled here.

---

## Q5 — The combined policy

### The finding the policy rests on

Putting Q2 and Q4 side by side gives the result this phase was really looking for:

| tokens | solutions breaking equivalence without USO | USO cost (geomean) |
|---|---|---|
| 1 | 0 / 60 | −2.9% |
| 16 | 0 / 60 | **+9.5%** |
| 32, 64 | 0 / 60 | — |
| **128** | **43 / 60** | **+24.1%** |
| 256 | 60 / 60 | — |
| 512 | 60 / 60 | +4.1% |
| 2048 | (all) | +0.6% |
| 8192 | (all) | +1.0% |

**USO is most expensive exactly where it buys nothing, and nearly free exactly where it is
indispensable.** Below 128 tokens gfx1201 is already row- and column-uniform — origami issues no
stagger at all (condition 8: `out_staggerU ≤ 2`) — yet turning the mode on still costs up to 9.5%
geomean and 37% worst-case, because the clamp also suppresses staggers that *were* helping
performance on shapes where they were harmless. From 512 tokens up the defect is universal and the
mode costs 0.6–4%.

The crossover at 128 tokens is the worst of both: the defect has just appeared (on 43 of 60
solutions) and the cost is at its maximum (+24% geomean, +65% worst).

### Proposed policy

1. **Do not enable USO globally, and do not remove StaggerU from the shipped gfx1201 logic.** Both
   are the same intervention (control experiment), and both pay the full ~5.9% geomean — including
   ~9.5% on the small-token shapes that never needed it. The case-study-1 framing of "remove
   StaggerU from the RDNA libraries" is, on this evidence, the more expensive way to get a property
   that a per-GEMM runtime flag already provides.

2. **Enable USO per-GEMM, from the predictor, not from a global switch.** The mode is a
   matmul-descriptor attribute (`HIPBLASLT_MATMUL_DESC_UNIFORM_SUMMATION_ORDER_EXT`), so a framework
   can set it per call. The closed-form rule from Q3 decides when it is needed with no benchmarking:

   > needed ⟺ origami would issue a stagger (its 8 conditions) **and** the resolved
   > `StaggerUMapping` picks the axis the caller cares about **and** that axis spans ≥ 2 macro-tiles.

   For a PyTorch `nn.Linear` (TN, token axis = hipBLASLt N) this reduces, on the measured data, to
   roughly *tokens ≥ 128*. Below that, leave it off and keep the performance.

3. **Compensation, where it is needed, is confined to the 128–512 token band — and it is
   `pt/staggeru`'s to do.** That band is where this session's cost concentrates (+24.1% and
   +4.1%); above it the edit is within a point of free and below it the edit should simply not be
   applied (point 2). The one result this session contributes to that work is a constraint that
   turns out to be vacuous: **P2 — USO refuses nothing on gfx1201 — means the compensation search
   space is unrestricted.** Candidate solutions chosen for StaggerU-off are automatically
   USO-admissible, so `notes/graph-edit-procedure.md`'s shortlist procedure needs no USO-specific
   filter on this arch. (This answers the spec's Q5 sub-question "can the su0 compensation choices
   be constrained to USO-compliant solutions, and what does that cost?" — they need not be
   constrained, and the cost of the constraint is zero. On an arch where Stream-K or atomic
   split-K ships, that would not hold.)

4. **Do not use USO as a determinism story beyond what it claims.** It is within-run uniformity, not
   run-to-run determinism (`hipblaslt.h:442`), and gfx1201 was already run-to-run deterministic with
   the stagger on (`su0-retune.md` E1(a)). The honest claim upstream is row/column equivalence.

### What this means for case study 1

The premise of case study 1 — "remove StaggerU from the RDNA libraries for deterministic RL" — is
answered, but not in the way it was posed. The property wanted already has a supported
implementation, so the edit need not be baked into the logic files at all: it can be applied per
call, and the analytical model (Q3) decides when, from `shared/origami`'s own selection function
plus one tile-count comparison. That reframes the remaining work from "convert 162 logic files and
retune" to "predict, enable selectively, and compensate one narrow band" — and the compensation is
`pt/staggeru`'s, not this session's.

Stated as the directive asks: the graph edit is **cheap to apply** (runtime flag, no rebuild),
**free to decide** (closed-form predictor, no search), and **expensive only in a band this session
has located precisely** (128–512 tokens).

### Residual gaps, stated plainly

- **Mixed fp8 strata are unmeasured, for both the gate and the numerics** (288 of 550 benchset
  rows). The numeric harness encodes f16/bf16 only; the gate pass covered 120 cases across
  f16/bf16/f32/f64/int8 and all four transposes with **zero refusals**, but the mixed fp8 codes have
  no unambiguous `hipblaslt-bench` mapping and were skipped rather than guessed at.
- **57 of 144 perf cells were dropped** for non-convergence or an in-cell noise floor above 5%,
  concentrated at small token counts. The surviving per-bucket n (9-18) is adequate for the shape of
  the curve but not for a tight per-shape claim.
- **The 128-token cost divergence from su0-retune** (+24% vs +14%) is unreconciled.
- Two shape-grid cells (`llama3-70b-q-t4096`, `qwen2.5-7b-down-t4096`) were not run.
- The policy in this section is a **proposal argued from the measurements**, not a validated
  configuration: no USO-gated library or framework integration was built or benchmarked end to end.
