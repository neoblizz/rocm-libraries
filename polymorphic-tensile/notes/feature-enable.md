# feature-enable: turning on a new feature across a mature shipped library, on the incumbent kernels

Session `feature-enable`, branch `pt/feature-enable`, phase 1 (CPU only; no GPU was used, local or
remote). Labels: **[V]** verified from source with `path:line`, **[M]** measured on the CPU
(generator output; still no GPU), **[H]** hypothesis / prediction.

Implementation: `tools/feature_enable.py`. Prediction tables:
`data/feature_enable_streamk_gfx942.csv`, `data/feature_enable_streamk_gfx950.csv`.
CPU codegen results: `data/feature_enable_codegen_gfx942.csv`,
`data/feature_enable_codegen_gfx950.csv`. Guarded-check sets:
`data/feature_enable_checks_gfx942.csv`, `data/feature_enable_checks_gfx950.csv`.

---

## 0. The question, and the three sentences that answer it

A feature is developed (Stream-K, work stealing, …) long after a library has been tuned. The
shipped library has ~10⁵–10⁷ size entries, each pointing at a solution that a months-long campaign
selected. Re-running that campaign with the feature in the candidate set is the brute-force answer
and is what this project exists to avoid. The 2026-12-15 22:37 decision also rules out the cheap
substitute — selecting old experimental kernels that carry the feature — because those were tuned
against a different baseline and do not compare with the actively tuned grid-based library.

1. **Take the incumbent, edit it, keep its geometry.** For each shipped entry, apply the feature as
   a graph edit to the *same* solution the library already selects. **[M]** On gfx942 this works:
   converting a shipped data-parallel incumbent to Stream-K changes 8 derived parameters and leaves
   MacroTile, DepthU, ThreadTile, WorkGroup, MIWaveTile, the LDS layout, PrefetchGlobalRead and
   GlobalReadVectorWidth **untouched**; LDS is byte-for-byte identical on every kernel generated,
   and on gfx942 VGPR never rises (§3). The edit is local in the parameter graph, and that locality
   is what makes it affordable.
2. **Most entries are provably inert, and the proof is free.** **[V]** The shipped host itself
   refuses to run Stream-K on most shapes: `correct_sk_grid_for_partial_tiles` returns the
   data-parallel grid whenever data-parallel already fills its waves to 80 % *and* some workgroup
   would straddle a tile boundary (`shared/origami/src/origami/streamk.cpp:351-362`), and the
   grid ladder collapses to
   `grid == tiles` whenever K is too short to split. On gfx942 that accounts for **80.5 %** of
   default-reachable size entries, with a delta of exactly zero and no measurement needed (§4.1).
   A further **15.9 %** fall to the incumbent's own auto-GSU, which already performs Stream-K's
   k-split wherever the grid under-fills the device (§4.2). **197 826 entries — 0.56 % — survive
   as candidates.**
3. **What is left is a bound, not a prediction, and the bound is what you measure.** The structural
   model gives two ends — the gain if the added parallelism is realised, the loss if the device was
   already saturated — and it carries no memory-bandwidth term, which is exactly the physics that
   decides between them. Reporting both ends is the honest output; the guarded short check is what
   collapses them (§5, §6).

**Phase 2 (§11) measured this on an MI300X and an MI355X.** Short version: the stratification
held (the host's grid matched the transcription on every inert control), "inert" turned out to
mean "same decomposition", not "same time" (+5–9 % on four of seven gfx950 controls), the
auto-GSU loss is mostly real but smaller than predicted (median +1.4 % over the six validated
low-noise cells against a predicted +2.5 % best case, with one validated −4.1 % exception), seven
cells enable with 7–86 % gains, all inside their frozen bounds, and validity needs an assembler
run, a handwritten-kernel check, a symbol-collision check, a launched-kernel check and a GPU
correctness check that phase 1 did not have. All of it is for the unfused packed frame (bias,
activation and scaling disabled in every run).

**The saving this buys, stated plainly.** Not "we predicted the speedups". It is: of 38.5 M shipped
gfx942 size entries, the procedure retires **99.4 % with arithmetic** and hands back a check set of
**45 cells** (§6). That is the same split that `notes/graph-edit-procedure.md` §0 found for the
StaggerU edit — stratification is reliable, magnitude prediction is not — reproduced here on an
*add-a-node* edit rather than a remove-a-node one.

**And the answer phase 1 actually gives for Stream-K on gfx942 is mostly "no".** The regime where
Stream-K was expected to win (`notes/streamk-graph-edit.md` §5.2: low tiles/CU, long K) is the
regime where the shipped library's auto-GSU is already splitting K, and the model predicts Stream-K
*loses* there by a median +5.36 %. That is a result, not a failure to find one, and it was reached
without a single GPU run.

---

## 1. The procedure

Five steps. Steps 1-4 are free. Step 5 is the only one that costs measurements, and step 6 is
unconditional.

```
INPUT: arch A, feature F, shipped logic L for A

1. FORCED CLOSURE          -- what F drags along, on the incumbent, not in the abstract
     invalidate  <- derived keys cached in the shipped solution that F contradicts
                    (editing without invalidating these is an ERROR, not a silent wrong answer)
     forced      <- re-derive the solution and DIFF against the incumbent
     codegen?    <- is F in the kernel NAME? if yes this is a build, not a data change
     host?       <- what must the dispatch layer newly supply (args, workspace, grid)?

2. VALIDITY                -- does the edited incumbent still generate?
     for a sample of incumbents spanning the geometry range:
         generate base and edited on the CPU; record accept/reject and the reason
         record d(instructions), d(VGPR), d(LDS), d(SGPR)
     d(VGPR) = d(LDS) = 0  =>  no occupancy change  =>  the edit cannot regress by occupancy

3. REACHABILITY            -- will the feature actually execute?
     a node can be present, valid and tuned and still never run (dispatch guards,
     device properties, host heuristics). Resolve these BEFORE predicting anything.

4. STRATIFY AND BOUND      -- per shipped size entry, from the incumbent's own parameters
     reproduce the host's own launch decision (grid rule, fallbacks)
     if the host keeps the incumbent decomposition: delta = 0 exactly, DONE, never measured
     else: emit TWO ends (full scaling / saturated device) and the stratum

5. CHECK                   -- spend the measurement budget on the strata, not the entries
     per non-inert stratum, sample across its own predicted range (so a wrong SLOPE shows,
     not just a wrong mean); >= 4 repeats, ABBA, incumbent as an arm in every cell

6. GUARD                   -- unconditional
     keep the incumbent unless the edited kernel is MEASURED faster on both mean_us and min_us
```

Steps 1, 2 and 6 are inherited from `notes/graph-edit-procedure.md` (closure, CPU A/B first,
incumbent guard). Steps 3 and 4 are what this session adds, and §7 says why neither was needed for
the StaggerU edit.

### What is different from the remove-a-node edit

| | `clamp:StaggerU=0` (case a) | `add:StreamK` (case b) |
|---|---|---|
| in the kernel name? | **no** (`SolutionStructs/Naming.py:81-91`) | **yes** (`Naming.py:234-237`) |
| so the edit is | a runtime argument change | a build: new code objects |
| candidate set | the shipped solution pool | the incumbent, edited |
| binding constraint | the device-side clamp | the **host dispatch layer** (§2.3) |
| who decides at run time | nobody; the value is passed | the host grid rule, per launch |
| inert class | device clamp makes `SU_eff = 0` | host returns the data-parallel grid |

The last row is the one that matters most in practice, and it is new: for an add-a-node edit the
*host* holds a veto that the parameter graph cannot see. `notes/streamk-graph-edit.md` §2.2 found
this and called for a reachability step; this note makes it step 3 and then shows (§4) that the
same veto is also the largest single source of provable inertness.

---

## 2. The forced closure of Stream-K on an incumbent

### 2.1 The step the parameter graph does not tell you about: invalidation

**[V]** `_PersistentLoop` is a *derived* field and it is **stored in the shipped solution**. The
normalizer raises `ValueError("_PersistentLoop disagrees with the derived execution policy")` if
the cached value contradicts the new policy (`tensilelite/ExecutionPolicy.py:61-62`, written at
`:282`). An edit that sets `TileProcessingStrategy=StreamK` on a shipped data-parallel solution
without dropping the cached `_PersistentLoop` **fails outright** — this session hit it on the first
attempt.

This generalises, and it is worth stating as a rule of the procedure:

> **Step 1 must list the derived keys the shipped artefact caches, not only the parameters the edit
> forces.** A tuned library is a *snapshot of a derivation*, and a graph edit invalidates part of
> it. `tools/feature_enable.py` keeps that list in `INVALIDATE_ON_POLICY_EDIT`.

The generator does the same thing internally when the edit is requested explicitly
(`ExecutionPolicy.py:202-203` pops `_PersistentLoop` when a policy selector is requested and the
key was not itself requested) — so the mechanism exists; it just is not reachable when you hand it
a fully-derived state dict, which is exactly what a shipped logic file is.

### 2.2 The closure, derived by diffing

**[M]** `feature_enable.py closure --logic <gfx942 GridBased> --solution 0`, on a shipped
data-parallel incumbent (MT 64×16, DepthU 64, GSU 1). Re-deriving under the edit changes **8**
parameters for `StreamK/StaticGrid`, **9** for `Hybrid`, **10** for `Hybrid + WorkQueueStealing`:

| parameter | incumbent | edited | where |
|---|---|---|---|
| `TileProcessingStrategy` | `None` | `StreamK` | the edit |
| `WorkAssignment` | `StaticGrid` | `StaticGrid` / `Hybrid` | the edit |
| `WorkQueueStealing` | `0` | `1` (sk5_ws only) | the edit |
| `_PersistentLoop` | `False` | `True` | `ExecutionPolicy.py:282` |
| `GlobalSplitU` | `1` | **`0`** | `Solution.py:3304-3308` |
| `_GlobalAccumulation` | `MultipleBuffer` | **`PartialsBuffer`** | `Solution.py:2608` |
| `InternalSupportParams.SupportUserGSU` | `True` | `False` | `Solution.py:3304-3308` |
| `InternalSupportParams.SupportStreamKPerTileExtraIters` | `False` | `True` | — |
| `InternalSupportParams.SupportStreamKArrivalFixup` | `False` | `True` (Hybrid only) | — |
| `InternalSupportParams.SupportStreamKDynamicUnevenParts` | `False` | `True` (Hybrid only) | — |
| `InternalSupportParams.SupportStreamKDynamicParallel` | `False` | `True` (Hybrid only) | — |
| `WorkspaceCheck` | `[4, 0, 1]` | `[4, 0, 0]` | — |
| `CustomKernel` (name, args, grid) | — | — | §2.3 |

**What does *not* change is the result.** **[M]** `MacroTile0/1`, `DepthU`, `ThreadTile`,
`WorkGroup`, `MIWaveTile`, `MatrixInstruction`, `PrefetchGlobalRead`, `PrefetchLocalRead`,
`GlobalReadVectorWidthA/B`, `LocalReadVectorWidth`, `StoreVectorWidth`, every `Lds*` field,
`StaggerU`/`StaggerUMapping`, `WorkGroupMapping`, `NumThreads`, `ExpandPointerSwap`,
`DirectToLds*`, `DirectToVgpr*`, the scheduling parameters and the assertions are all **identical**
between the incumbent and its Stream-K variant. That is the whole premise of the 22:37 decision
made checkable: the tuned geometry survives the edit intact, so the comparison is against the
*actively tuned* library and not against a stale catalogue.

### 2.3 The host side of the closure

**[M]** The kernel name gains the tokens `GSU0 PXCCM0 SKFTR0 TPSSK WASG WQS0` (SK3) or
`… WAH WQS1` (Hybrid + stealing) and loses none of the geometry tokens — so the tile is the same
kernel and the *code object* is new. **[V]** `Naming.py:234-237`.

**[M]** The kernel-argument list gains `AddressWorkspace`, `AddressFlags`, `ItersPerTile`,
`MagicNumberItersPerTile`, `MagicShiftItersPerTile`, `SKItersPerWG`, `SKGrid`, `SKTilesAndSplit`
(the Hybrid variant gains the aliased `Hybrid…Or…` spellings of the same slots — the aliasing is
**[V]** `Components/StreamK.py:4443-4466`). The launch grid changes
`TilesXYBatchGSU → PersistentWithBatch`.

Three host obligations follow, and each is a *hard* requirement, not a tuning choice:

1. **Workspace.** `partialTileSize(slots)` plus the flag region
   (`ContractionSolution.cpp:7949-7958`, `:8002-8004`; `StreamK.hpp:376-383`). **[V]** A launch
   whose partials do not fit keeps every tile whole (`StreamK.hpp:300-318`) — i.e. the feature
   silently turns itself off rather than failing, which is a trap for any A/B that does not check.
2. **Grid.** No longer `tiles`; chosen per launch by `origami::streamk::select_grid_size`
   (`streamk.cpp:535-571`, the `k_split_aware` rule at `:444-534`). This is shipped host **code**
   and is used here as a system fact; it is not origami's performance model, which the
   2026-12-15 22:10 decision keeps out of the active path.
3. **Device guard.** `NUM_XCD == archCaps.NumXCD` and power-of-two
   (`tensilelite/src/StreamK.cpp:208-217`); failing it excludes the solution from *selection*
   (`SolutionLibrary.hpp:123-135`). MI300A (6 XCD) and any partition of an MI300X fail it.

### 2.4 The two hard constraints that are not performance terms

- **[V] GSU is gone.** Any persistent strategy forces `GlobalSplitU = 0`
  (`Solution.py:3304-3308`). An incumbent with `GSU > 1` was *already* splitting K; the edit does
  not add a K-split to it, it **replaces** one. That is a different comparison from the GSU=1 case
  and this note keeps it in its own stratum (S4, §4).
- **[V] `StreamKAtomic` is refused under USO.** Atomic accumulation is in arrival order and the
  uniform-summation-order gate rejects it outright (`ContractionSolution.cpp:6889`). Under
  USO-mandatory this is a `constraint` edge: applied, never searched. It is the coupling point
  between this case and case (a) — see §7 and `notes/streamk-graph-edit.md` §1.8.
- **[V] `GlobalSplitU = -1` means the host splits K anyway.** An incumbent recording `-1` is *not*
  a non-splitting incumbent: `calculateAutoGSU` (`ContractionSolution.cpp:1732-1806`) picks the
  split per launch from `floor(CU/tiles)` and `floor(K/DepthU/3)`. 89 % of gfx942 incumbents record
  `-1`, so this is the difference between a correct baseline and a straw man. See §4.2, where it
  changes the answer for 5.6 M entries.

---

## 3. Validity: does the edited incumbent generate? (CPU)

**[M]** `feature_enable.py codegen --arch aquavanjaram --group gfx942/GridBased
--dataparallel-only --selected-only`. Each row starts from a shipped solution that at least one
size entry actually selects, overrides only the policy keys, and drives the real TensileLite kernel
writer on the CPU. Register and LDS numbers are read from each kernel's own metadata.

**[M] gfx942**, 24 shipped `gfx942/GridBased` incumbents that a size entry actually selects, spanning
22 distinct geometries from MT 16x16xDU64 to MT 448x96xDU128 and shipped `GlobalSplitU` in
{-1, 1, 2, 4, 7, 8, 9, 16}. **[M] gfx950**, 10 incumbents, MT 16x16xDU32 to MT 128x256xDU32. Full
rows: `data/feature_enable_codegen_gfx942.csv`, `data/feature_enable_codegen_gfx950.csv`.

| | gfx942 (24) | gfx950 (10) |
|---|---|---|
| incumbent (`base`) generates | 24 / 24 | 10 / 10 |
| `sk3` = StreamK/StaticGrid | **19** ok, 4 rejected, 1 edit-dropped | **8** ok, 2 rejected |
| `sk5` = StreamK/Hybrid | 19 ok, 4 rejected, 1 empty | 8 ok, 2 rejected |
| `sk5_ws` = Hybrid + WorkQueueStealing | 18 ok, 4 rejected, 1 empty, 1 edit-dropped | 8 ok, 2 rejected |
| d(LDS), `sk3` vs incumbent | **0 on every kernel** | **0 on every kernel** |
| d(VGPR), `sk3` | 0 (x11), -2 (x6), -8 (x2) — **never rises** | 0 (x5), +1 (x1), +3 (x2) |
| d(SGPR), `sk3` | +9 … +29, median +17 | +14 … +26, median +20 |
| d(instructions), `sk3` | -45.8 % … +9.7 %, median **-3.4 %** | -8.2 % … +5.6 %, median **-4.5 %** |
| Hybrid over `sk3` | +2.3 % … +15.4 %, median +9.4 % | +2.8 % … +14.9 %, median +8.9 % |
| WorkQueueStealing over Hybrid | **exactly +44 filtered asm source lines on all 18** | **exactly +44 on all 8** |

### 3.1 Readings

1. **[M] The edit does not cost LDS, and on gfx942 it does not cost VGPR either.** LDS is
   byte-identical on all 27 generated pairs; on gfx942 VGPR is unchanged or *lower* (the GSU
   multiple-buffer accumulation machinery goes away with `GlobalSplitU -> 0`). On gfx950 VGPR rose
   by 1 or 3 on three kernels — small, but whether that crosses an allocation-granularity boundary
   is per-kernel and was **not** checked here. SGPR rises by 9-29 everywhere and stays below the
   limit except in the one overflow case below.
2. **[M] The edit is often *cheaper* in instructions.** Median `sk3` is -3.4 % (gfx942) and -4.5 %
   (gfx950) against the data-parallel incumbent, with one kernel at -45.8 %. This inverts the
   expectation set by `notes/streamk-graph-edit.md` §4, which measured Stream-K *policy* changes on
   kernels that were already Stream-K and saw costs. Converting a data-parallel incumbent is a
   different edit: it *removes* the GSU accumulation path at the same time as it adds the Stream-K
   one. The instruction count is not a runtime claim either way; it is reported because it is the
   only cost this step can measure without a GPU.
3. **[M] WorkQueueStealing adds exactly +44 assembly source lines** (lines left after dropping
   directives, comments and labels — `feature_enable.kernel_cost`; a line count, not a proven
   count of executed or encoded instructions; corrected in phase 2, §11), on all 26 kernels where it applied,
   across both architectures and over a 28x range of kernel size. This reproduces
   `notes/streamk-graph-edit.md` §4's constant on a disjoint sample — there, kernels that already
   shipped as Stream-K; here, converted data-parallel incumbents.
4. **[V] Two real validity limits, found by running the generator rather than reading it.**
   - *Complex data types*: `reject("Complex datatype kernel does not support StreamK with
     MIArchVgpr yet.")`, `SolutionStructs/Solution.py:4359-4362`. All 4 gfx942 rejections.
   - *Grouped GEMM*: `reject("Grouped GEMM is not supported with persistent execution")`,
     `SolutionStructs/Solution.py:3349`. Both gfx950 rejections.
   Neither is in the parameter graph as an edge, because both are guarded by the problem type
   rather than by a tuning parameter.

### 3.2 Two silent failure modes, and why step 2 is not optional

Both were found on real shipped gfx942 incumbents, and **neither raises, rejects, or sets
`Valid: False`.** A harness that trusts `Valid` records them as successes.

- **[M] The edit is silently discarded.** On `aquavanjaram_Cijk_Alik_Bjlk_F8B8NB8NS_…` solution 480
  (MT 128x96, DepthU 256, `GlobalSplitU = -1`, `GlobalSplitUAlgorithm = MultipleBufferSingleKernel`),
  requesting `TileProcessingStrategy=StreamK, WorkAssignment=StaticGrid` yields a solution whose
  resolved state is `TileProcessingStrategy=None, WorkAssignment=StaticGrid, GlobalSplitU=2`, with
  `Valid=True` and `RejectReason=None`. `ExecutionPolicy.normalize_execution_policy` resolves the
  same input correctly in isolation (`StreamK / StaticGrid / _PersistentLoop=True`), so the drop
  happens later, inside `Solution`'s derived-parameter pass. The `Hybrid` spelling of the same edit
  on the same solution *did* apply. **[H]** The mechanism is not established here; the reproducer
  is one `feature_enable.py closure --logic … --solution 480 --variant sk3` away.
- **[M] The generator emits empty assembly.** The same kernel, and one other, print
  `warning: Number of SGPRS (106 …) overflowed max SGPRS (102)` followed by
  `Tensile::WARNING: Failed to generate assembly source code … error 2`, and return an empty
  string rather than `None`. This is the SGPR cost of row 7 of the table landing on a kernel that
  had no headroom.

`feature_enable.py codegen` now checks both: it compares the *resolved* policy against the
requested one and treats empty assembly as a failure. Before that check, this sweep reported
24/24 success.


---

## 4. Stratification: which entries the edit can touch at all

`feature_enable.py predict` walks every `ExactLogic` size entry of the default-reachable rows,
takes the solution that entry selects as the incumbent, and reproduces the host's own launch
decision for it. Per-regime tables: `data/feature_enable_streamk_gfx942.csv`,
`data/feature_enable_streamk_gfx950.csv`.

### 4.1 The whole gfx942 library, by stratum

Mixed labels: the stratum assignment is **[V]** (it reproduces shipped host code); the deltas are
**[H]**. gfx942 main 304-CU profile, 35 561 455 default-reachable size entries whose incumbent is
data-parallel (`gfx942/*`; the `_20cu … _228cu` profiles are in the CSV too and give 79.72 % inert
over all 38 486 777):

| stratum | entries | share | median delta_best | median delta_worst | candidates |
|---|---:|---:|---:|---:|---:|
| S0b inert: grid == tiles, K too short to split | 13 932 333 | 39.18 % | +0.00 % | +0.00 % | 0 |
| S0c inert: grid == tiles, streaming grid collapses to DP | 12 499 349 | 35.15 % | +0.00 % | +0.00 % | 0 |
| S4 GSU incumbent (auto GSU) | 5 640 433 | 15.86 % | +5.36 % | +18.75 % | **0** |
| S0a inert: host degrades Stream-K to DP | 2 209 390 | 6.21 % | +0.00 % | +0.00 % | 0 |
| S2 streaming: grid < tiles, tail-wave loss removed | 1 062 242 | 2.99 % | +0.60 % | +12.77 % | 183 460 |
| S4 GSU incumbent (explicit GSU > 1) | 215 534 | 0.61 % | +3.59 % | +23.14 % | 12 210 |
| S1 k-split: tiles < CU | 2 174 | 0.01 % | **-49.48 %** | +3.12 % | 2 156 |

Separately, 57 249 entries (0.15 % of the architecture) already select a Stream-K incumbent (S5)
and 345 record no policy at all (S6).

**[V] 80.54 % of the main profile is provably inert**, and the proof costs no measurement: the
shipped host hands the incumbent and the edited kernel the *same* decomposition. 79.72 % across all
gfx942 device profiles.

**Candidates: 197 826, i.e. 0.56 %** (239 765 / 0.62 % over all gfx942 device profiles). Everything else keeps the incumbent by arithmetic.

### 4.2 The correction that mattered most: `GlobalSplitU = -1`

**[V]** 89 % of gfx942 incumbents ship `GlobalSplitU = -1`, meaning the *host* picks the K-split at
launch (`ContractionSolution.cpp:1732-1806`, `calculateAutoGSU`, transcribed into
`feature_enable.py:auto_gsu`). The first version of this analysis read `-1` as "no split" and
concluded that 6.05 M entries (15.68 %) were in S1, where Stream-K k-splits an under-filled grid
and the median `delta_best` was **-49.9 %** — a very large predicted win.

That was wrong, and the graph is what said so. `GSULimit1 = floor(CU / tiles)` is exactly the
quantity Stream-K's own k-split ladder uses, so **for an under-filled grid the library is already
doing what Stream-K would do**. Resolving the auto value moves 5 640 433 of those entries into S4,
where the median `delta_best` is **+5.36 %** — a predicted *loss* — and **zero** of them are
candidates. The whole candidate set falls from 6 320 620 to 239 765, a factor of 26.

This is the single most useful result of phase 1, and it is a *negative* one: the largest apparent
opportunity for Stream-K on gfx942 is already taken by the library's own auto-GSU. It also shows
the method working as intended — the error was found by transcribing more of the shipped host, not
by measuring anything.

### 4.3 The same procedure on gfx950

**[V]** gfx950 is 94.85 % Stream-K already (21 764 of 22 945 entries select a Stream-K incumbent),
which independently reproduces `notes/streamk-graph-edit.md` §3.1's 99.43 %-of-solutions figure at
the *entry* level. Of the 960 remaining main-profile entries, 47.71 % are inert and **49 are
candidates**.

| stratum | entries | share | median delta_best | median delta_worst | candidates |
|---|---:|---:|---:|---:|---:|
| S2 streaming | 451 | 46.98 % | +1.56 % | +6.25 % | 6 |
| S0b inert | 287 | 29.90 % | +0.00 % | +0.00 % | 0 |
| S0c inert | 117 | 12.19 % | +0.00 % | +0.00 % | 0 |
| S0a inert | 54 | 5.62 % | +0.00 % | +0.00 % | 0 |
| S1 k-split | 42 | 4.38 % | -34.59 % | +110.42 % | 40 |
| S4 GSU incumbent | 9 | 0.94 % | +27.21 % | +107.29 % | 3 |

**The honest reading of gfx950 is that the procedure has nothing to do there.** That is a useful
answer, and it is also a sanity check: a stratifier that found a large opportunity on an
architecture already running the feature almost everywhere would be wrong.

### 4.4 Regime detail, and why the regime axes alone were not enough

The per-regime rows (stratum × tiles/CU bucket × K-iteration bucket) are in the CSVs. The six
largest gfx942 cells:

| stratum | tiles/CU | K iters | entries | share | med delta_best | med delta_worst |
|---|---|---|---:|---:|---:|---:|
| S4 | <0.5 | >=128 | 4 396 328 | 12.36 % | +7.3 % | +30.9 % |
| S0b | 0.5-1 | >=128 | 4 138 440 | 11.64 % | +0.0 % | +0.0 % |
| S0b | 0.5-1 | 32-127 | 3 841 266 | 10.80 % | +0.0 % | +0.0 % |
| S0c | 2-8 | 32-127 | 3 448 003 | 9.70 % | +0.0 % | +0.0 % |
| S0b | 0.5-1 | 8-31 | 3 267 675 | 9.19 % | +0.0 % | +0.0 % |
| S0c | 2-8 | 8-31 | 2 059 019 | 5.79 % | +0.0 % | +0.0 % |

Note what the regime axes do *not* do here. The earlier intuition
(`notes/streamk-graph-edit.md` §5.2) was that `tiles/CU 0.5-2, K >= 32 iters` is where Stream-K
wins by 5-20 %. Those cells are real and large — but they land in **S0b and S4**, not in a winning
stratum: at `tiles/CU` just under 1 the grid ladder cannot find a split that leaves
`MIN_ITERS_PER_CU = 8` iterations per piece, and where it can, the incumbent's auto-GSU is already
taking it. Regime buckets were not enough; the host's own decision had to be reproduced.


---

## 5. The predicted delta, and why it is reported as two ends

Everything in §5 is **[H]**.

### 5.1 The model

For one size entry `(M, N, B, K)` with incumbent `(MT0, MT1, DepthU, GSU, CUOccupancy)` on a device
with `C` CUs:

```
T  = ceil(M/MT0) * ceil(N/MT1) * B                 tiles
I  = ceil(K/DepthU)                                mainloop iterations per tile
o  = max(CUOccupancy, 1)                           resident workgroups per CU   [V] ContractionSolution.cpp:6543
S  = C * o                                         workgroup slots

incumbent (data-parallel, GSU = g):
    grid      = T * g
    waves     W = ceil(T*g / S)
    fill         = T*g / (W*S)
    critical path  P_dp = W * ceil(I/g)            iterations

edited (Stream-K), grid G from the host rule:
    critical path  P_sk = ceil(T*I / G)            iterations
```

`G` is not a free parameter: it is `grid_k_split_aware` transcribed from
`shared/origami/src/origami/streamk.cpp:444-534` into `tools/feature_enable.py:sk_grid`, including
the `tile_fractions` ladder (`:474`), the k-split ladder (`:511`), the 128 MB fractional-grid
workspace cap (`:479`), `MIN_ITERS_PER_CU = 8` (`origami/streamk.hpp:112`) and the partial-tile
correction (`:331-363`).

**The fixup term.** One partial tile costs writing and re-reading `MT0*MT1` accumulator elements.
One mainloop iteration of that tile moves `(MT0+MT1)*DepthU` elements of A and B. In
iteration-equivalents:

```
c_fix = 2 * MT0 * MT1 * wsPerElemC  /  ( (MT0+MT1) * DepthU * bytes(A/B) )
```

`wsPerElemC` is the solution's own `_WorkspaceSizePerElemC` — origami's
`workspace_size_per_elem_c` (`origami/streamk.hpp:309`), i.e. the **accumulator** width, not the
output width. For an fp8-output kernel with fp32 accumulate the two differ by 4x, so using the
output width would understate the fixup fourfold; that correction raised the gfx942 S4 median
`delta_best` from +3.12 % to +5.36 %.

Every quantity in `c_fix` comes from the incumbent's own tuned parameters and the problem's element
sizes. **Nothing in it is fitted.** The number of pieces one tile is cut into on the critical path
is `f = G/T` for a k-split and `2` for a streaming grid (a workgroup straddles at most two tile
boundaries, `WorkAssignment.py:813`).

### 5.2 The two ends

```
delta_scaled     = (P_sk + c_fix)         / P_dp - 1      added parallelism fully realised
delta_saturated  = (f + 1) * c_fix        / P_dp          device already saturated: only fixup
delta_best/worst = min/max of the two
```

The spread between them is not noise and it is not laziness: the model has **no memory-bandwidth
term**, and bandwidth is precisely what decides whether splitting K across more CUs converts into
wall-clock. Collapsing the two ends into one number would be inventing that term. So:

- When the two ends are close (`band <= |midpoint|`), the entry is labelled `confidence = point` —
  the structure determines the answer and the measurement is a confirmation.
- When they are far apart, it is labelled `confidence = bound` — the structure says only *whether a
  win is possible*, and the measurement is the experiment, not the confirmation.

**[H] The sharpest falsifiable claim of this note**: for every entry the tool labels inert
(S0a/S0b/S0c), the measured difference between the incumbent kernel and its Stream-K variant will
be **below the noise floor**, because the host hands both of them the same decomposition. If a
measured S0 cell moves, the host-side transcription in `sk_grid` is wrong, and that is a bug in
this note, not a performance result.

### 5.3 The screening rule

An entry is a **candidate** iff `delta_best < -noise_floor` (default 1.5 points,
`notes/param-graph.md` §6.3). Candidate means *worth a guarded short check*, never *enable*.
Nothing is enabled without a measurement; that is the 22:37 decision and §1 step 6.

---

## 6. The guarded-check set

`feature_enable.py checks` samples each non-inert stratum **across its own predicted range**, so a
wrong *slope* is visible and not only a wrong mean, and adds control cells from each inert stratum.
Committed sets: `data/feature_enable_checks_gfx942.csv` (45 cells),
`data/feature_enable_checks_gfx950.csv` (30 cells).

| stratum | entries behind it | cells | what a "no" looks like |
|---|---:|---:|---|
| S0a / S0b / S0c (inert) | 28 641 072 (phase-1 table said 28 640 192: an addition slip; corrected in §11) | 9 **controls** | a control cell that moves by more than the noise floor falsifies the inert class — i.e. the transcription of the host grid rule, which is the load-bearing claim of §4 |
| S1 k-split | 2 174 | 9 | measured delta has the opposite sign, or falls outside `predicted_delta ± band` on more than half the cells |
| S2 streaming | 1 062 242 | 9 | as above; the `confidence = point` stratum, so the one the model can actually be wrong about |
| S4 GSU incumbent (explicit) | 215 534 | 9 | as above |
| S4 GSU incumbent (auto) | 5 640 433 | 9 | as above, **and** it is the only direct test of the `calculateAutoGSU` transcription that §4.2 turns on |

**45 cells for 35.6 M size entries.** Each cell is `(M, N, B, K)` plus the incumbent's solution
index, so the arms are the incumbent kernel and its `sk3` variant (add `sk5`, `sk5_ws` with
`--hybrid`). At 4 ABBA-interleaved repeats per arm that is ~360 timed runs.

Protocol, unchanged from `projects/hipblaslt/harness/PROFILING.md` and
`notes/graph-edit-procedure.md` §5: ≥ 4 repeats, ABBA, report `mean_us` and `min_us`, and **keep
the incumbent unless the edited kernel is measured faster on both**. The guard is not optional and
is not a formality — on the StaggerU edit it cut the worst-case arm from +16.09 % to +6.28 %
(`notes/su0-retune.md` Task 3 Finding 4) **[M]**.

One addition specific to this edit: **every cell must verify that Stream-K actually ran.** Two
shipped paths silently fall back to whole tiles — the workspace-too-small path
(`StreamK.hpp:300-318`) and the USO path (`uniformOrderDataParallel`, `StreamK.hpp:147-152`) — and
either one turns a real difference into no difference.


---

## 7. Case (a) — StaggerU removal / USO-mandatory on gfx1201 — in the same procedure

Case (a) is the *remove-a-node* instance of the same five steps. The work itself belongs to
`pt/graph-delta` (`notes/graph-delta.md`) and `pt/staggeru`
(`notes/graph-edit-procedure.md`, `notes/su0-retune.md`); this section only expresses it in the
procedure's vocabulary and **does not duplicate it**.

| step | case (a): `uso:mandatory` on gfx1201 | source |
|---|---|---|
| 1. forced closure | `clamp(StaggerU,0)`, `clamp(StaggerUMapping,0)`, `clamp(strideShift,0)` at launch; cuts three edges at once — `StaggerU → K_START_SPREAD`, `→ row-uniformity`, `→ column-uniformity` — of which only one is ever wanted | `graph-delta.md` §4.1, `ContractionSolution.cpp:1705-1710` |
| codegen? | **no**: `StaggerU` is not in the kernel name, so this is a runtime-argument edit — no rebuild, same code object, same solution index | `Naming.py:81-91`; `graph-delta.md` §4.2 |
| 2. validity | vacuous by construction: a CPU assembly A/B of a codegen-inert edit reports "identical" and means nothing | `graph-edit-procedure.md` §1 |
| 3. reachability | the device-side clamp already makes `SU_eff = 0` for a whole class of entries; a second inert class is `S(m) = 1`, where the driving axis spans one macro-tile | `staggeru.md` §4.5; `graph-delta.md` §4.3 |
| 4. stratify and bound | `S = min(SU_eff, tilesAlong(driver))`; the rewire to the orthogonal free axis predicts delta **0** whenever `S(m') >= S(m)`, which is the common LLM-projection case | `graph-delta.md` §4.3, `KernelWriterAssembly.py:8525-8555` |
| 5. check | measured on gfx1201. On heuristic-selected (mapping-0) solutions, cutting the stagger — what `uso:mandatory` does — costs **+16.10 % mean / +16.63 % min** geomean over 36 cells, **+27.35 %** at 128 tokens, worst cell +63.9 %; noise floor median 1.23 %. On *pinned mapping-1* solutions, where the driver is the token axis, the same cut costs **+0.18 %** — nothing — and rewiring the driver to free0 **gains 23.74 %** at 128 tokens | `graph-delta.md` §6.2, §6.3 **[M]** |
| 6. guard | the incumbent guard cut the worst-case `SU=0` arm from **+16.09 %** to **+6.28 %** | `su0-retune.md` Task 3 Finding 4 **[M]** |

Two things transfer from case (a) to case (b) and one does not:

- **Transfers: the guard and the budget discipline.** The guard is what makes a weak magnitude
  predictor safe to deploy, and it is needed *more* here, because the candidate is a different code
  object rather than the same kernel with a different argument.
- **Transfers: the "say which parameter carries the duty" framing.** Case (a)'s result is that
  `StaggerUMapping` — a parameter of the *same kernel* — decides whether the stagger is worth
  +16 % or nothing, and the graph says which *before* the measurement. Case (b)'s equivalent
  question is which of the incumbent's own parameters absorbs the loss of `GlobalSplitU`, and §4.2
  answers it: on gfx942 the parameter is `GlobalSplitU` itself, shipped as `-1`, and the answer is
  that nothing absorbs the loss — which is why the S4 strata produce no candidates.
- **Transfers: the inert-class discipline.** Case (a) found a second inert class (`S = 1`) that no
  one had named, and measured it at **+0.18 %** (`graph-delta.md` §6.3). Case (b)'s S0a/S0b/S0c are
  the same kind of object, found the same way — by reproducing what the shipped code actually does
  — and they are 80.5 % of the library.
- **Does not transfer: any delta constant.** Every number in case (a)'s regime model is gfx1201-
  and StaggerU-specific (`graph-edit-procedure.md` §7).

### The coupling, stated once

**[V]** Under USO, a Stream-K launch is admitted only when every tile folds the same ordered chunk
list (`StreamK::Static::isRowUniform`, `StreamK.hpp:174-187`), and with `grid < tiles` the host
packs `skTiles = 0`, degrading Stream-K to persistent data-parallel
(`uniformOrderDataParallel`, `StreamK.hpp:147-152`). **[H]** So any gfx942 Stream-K rollout must be
evaluated twice — USO off and USO on — and under USO part of the predicted gain is given back *by
construction*, in exactly the S2 streaming stratum where the model predicts the gain is real.

---

## 8. What this procedure does not do

- **It does not predict magnitudes.** Where the two ends are far apart it says so (`confidence =
  bound`) rather than picking a number. The one thing it predicts *exactly* is the inert class, and
  that prediction is falsifiable (§5.2).
- **It has no memory-bandwidth model**, which is the single largest gap. Closing it needs either a
  roofline term per `(arch, dtype, MacroTile)` or the measurements of phase 2.
- **It has not been validated on hardware.** Phase 1 is CPU-only by design; every number labelled
  **[H]** in §4-§6 is unmeasured. No MI300X or MI355X was touched.
- **It assumes the host transcription is faithful.** `sk_grid` is a Python transcription of C++;
  a divergence would move entries between strata silently. A unit test asserting agreement against
  the real `origami::streamk::select_grid_size` is the obvious guard and is not written.
- **`CUOccupancy` is `-1` (unset) in most shipped solutions**, so the model uses `o = 1`, which is
  what the host does (`std::max(CUOccupancy, 1)`). Where the true occupancy is higher the
  incumbent's wave count is overstated and the inert class is *under*-counted — the error is in the
  conservative direction, but it is an error.
- **The S4 comparison is asymmetric against Stream-K.** The edit removes the incumbent's GSU
  reduction pass as well as its K-split, and the model credits the removed split but not the
  removed reduction. So S4's predicted loss is an over-estimate of the loss, by an amount the
  model does not bound. This matters for 5.86 M entries and is the first thing to fix if the S4
  guarded checks disagree with the prediction.
- **`calculateAutoGSU` is transcribed only in part.** The MBSK synchronizer-capacity clause
  (`ContractionSolution.cpp:1773-1789`) and the uint32 launch-grid cap (`:1794-1800`) are omitted;
  both can only *lower* the incumbent's GSU, so the transcription is an upper bound on the
  incumbent's own K-split and therefore conservative in the direction of crediting the incumbent.
- **One sampled incumbent in 24 silently discarded the edit** (§3.2) and the mechanism is not
  established. If that behaviour is widespread rather than particular to the
  `MultipleBufferSingleKernel` + `GSU = -1` combination, the share of entries the edit can reach is
  smaller than §4 says.
- **Work stealing stays dead code even after the edit.** The edit *can* generate Hybrid kernels
  with `WorkQueueStealing = 1` (26 of them, §3), but **[V]** `origami::select_hybrid_mode` returns
  `static_` for every architecture that is not gfx950 (`origami/streamk.cpp:579-580`), so a Hybrid
  gfx942 kernel runs its SK3 arm and every stealing instruction is unreachable. Enabling stealing
  needs a host-heuristic change on top of this edit, which is out of scope here and is step 5 of
  `notes/streamk-graph-edit.md` §2.3.
- **The validity step rests on 34 incumbents** (24 gfx942, 10 gfx950) drawn from catalogues of
  10⁵ solutions. It spans the geometry range deliberately, but a 1-in-24 failure rate measured on
  24 samples has a wide interval; the two silent failure modes of §3.2 could be much commoner or
  much rarer than the sample suggests.

---

## 9. Phase-2 plan (remote MI300X / MI355X)

Phase 2 runs the guarded short checks of §6 and nothing else — no sweeps, no retuning. It was
**not** started in this session beyond the prerequisite check below (see STATUS.md).

**[M] Prerequisite check, done in this session (no GPU work, one `ssh` each).** All four remote
pools in the untracked inventory answer `BatchMode` ssh. The MI300X bare node reports **8 gfx942
agents of 304 compute units each**, i.e. unpartitioned SPX. That matters for two separate reasons:

1. `C = 304` is the CU count the prediction of §4 used for the main `gfx942/*` profile, so the
   stratification was computed for the device the checks will run on, not for a partition of it.
2. The Stream-K device guard requires `NUM_XCD == archCaps.NumXCD == 8` and power-of-two
   (`tensilelite/src/StreamK.cpp:208-217`); 304 CU in a single agent is SPX on an 8-XCD part, so
   the guard should pass. **[H]** This is inferred from the CU count, not read from the driver; the
   first phase-2 step should assert it directly, because a failing guard silently removes the
   edited solutions from *selection* and would make every cell look inert.

1. **Build.** One build per architecture with `--logic-filter` scoped to the affected logic
   directory, containing the incumbent and its Stream-K variant for the §6 cells only. The variants
   come from `feature_enable.py codegen`, which already proved they generate. **Corrected in
   phase 2 (§11):** the codegen sample and the guard set share no solution, so each guard
   variant had to be generated and gated on its own; 11/45 gfx942 and 16/30 gfx950 guards cannot be measured.
2. **Host.** One unpartitioned MI300X (8 XCD) and one MI355X, named only in the untracked
   `~/pt-local/compute.md`. Check GPU usage before starting; use Slurm where present; exclusive
   access for the timed runs.
3. **Protocol.** `projects/hipblaslt/harness/PROFILING.md`: ≥ 4 repeats, ABBA-interleaved, report
   `mean_us` and `min_us`, establish the noise floor on the host before trusting any delta. Do
   **not** use a tiered harness to compare libraries of different sizes
   (`notes/param-graph.md` §6.3).
4. **Order, cheapest first.**
   1. **Inert control** — a handful of S0a/S0b/S0c cells. Expect no difference. This tests the
      `sk_grid` transcription and is the cheapest way to find out that the model is wrong.
   2. **S2 streaming** — the `confidence = point` stratum; this is the one the model claims to
      predict, so it is the one that can falsify it.
   3. **S1 k-split** — the `confidence = bound` stratum; the measurement *is* the experiment, and
      its result is the missing bandwidth term.
   4. **S4 GSU incumbents** — Stream-K versus the incumbent's own K-split.
   5. **USO on/off** on the best cells from (2) and (3), per §7.
5. **Verify the feature actually ran.** Every cell must confirm a non-degenerate grid: the
   workspace-too-small path (`StreamK.hpp:300-318`) and the USO path
   (`uniformOrderDataParallel`) both silently fall back to whole tiles, which would make a real
   difference look like no difference.
6. **Decide.** Apply the guard of §1 step 6 per entry. Enable only the entries that measured
   faster; keep the incumbent everywhere else. Report the retained share and the measured geomean,
   not the predicted one.

---

## 10. Reproducing

```bash
P=polymorphic-tensile
R=$P/../projects/hipblaslt/library/src/amd_detail/rocblaslt/src/Tensile/Logic/asm_full

# 1-2. forced closure + kernel name/argument diff on one shipped incumbent (needs the generator)
PATH=/opt/rocm/llvm/bin:$PATH PYTHONPATH=<build>/tensilelite/rocisa \
python3 $P/tools/feature_enable.py closure \
    --logic $R/aquavanjaram/gfx942/GridBased/aquavanjaram_Cijk_Ailk_Bjlk_BBS_BH_Bias_AuxB_HA_S_SAV_UserArgs.yaml \
    --solution 0 --variant sk3 --variant sk5 --variant sk5_ws

# 3. validity + cost of the edit over a geometry-spanning sample (CPU, no GPU)
PATH=/opt/rocm/llvm/bin:$PATH PYTHONPATH=<build>/tensilelite/rocisa \
python3 $P/tools/feature_enable.py codegen --arch aquavanjaram --group gfx942/GridBased \
    --dataparallel-only --selected-only --sample 24 --jobs 12 \
    --csv $P/data/feature_enable_codegen_gfx942.csv
PATH=/opt/rocm/llvm/bin:$PATH PYTHONPATH=<build>/tensilelite/rocisa \
python3 $P/tools/feature_enable.py codegen --arch gfx950 --group gfx950/GridBased \
    --dataparallel-only --selected-only --sample 10 --jobs 6 \
    --csv $P/data/feature_enable_codegen_gfx950.csv

# 4-5. stratify the whole library and bound the delta (free, no generator needed)
python3 $P/tools/feature_enable.py predict --arch aquavanjaram \
    --summary-csv $P/data/feature_enable_streamk_gfx942.csv
python3 $P/tools/feature_enable.py predict --arch gfx950 \
    --summary-csv $P/data/feature_enable_streamk_gfx950.csv

# 6. the guarded-check set (needs the per-entry CSV, which is large: keep it out of git)
python3 $P/tools/feature_enable.py predict --arch aquavanjaram --jobs 12 \
    --csv ~/pt-data/feature-enable/entries_gfx942.csv \
    --summary-csv $P/data/feature_enable_streamk_gfx942.csv
python3 $P/tools/feature_enable.py checks \
    --predictions ~/pt-data/feature-enable/entries_gfx942.csv --group gfx942/ \
    --per-stratum 8 --out $P/data/feature_enable_checks_gfx942.csv
```

Large intermediates live under `~/pt-data/feature-enable/`; only the per-regime tables and the
check set are committed.

---

## 11. Phase 2: the guarded checks on an MI300X and an MI355X (session `feature-enable-p2`)

Branch `pt/feature-enable-p2`. Labels as above, plus **[G]** = measured on a GPU. Hosts are named
only in the untracked `~/pt-local/compute.md`: one unpartitioned MI300X (gfx942, 304 CU, 8 XCD),
one GPU used, idle (`rocm-smi` showed 0 % use and no KFD processes before each run); one MI355X
(gfx950, device 0x75a3, 256 CU) taken as a single GPU through a Slurm job. ROCm 7.2 on the
MI300X node, 7.2.2 on the MI355X node; the gfx950 library was cross-built on the MI300X node's
CPUs and run with the scoped hipBLASLt forced first on the library path (the job asserts it).

Implementation: `tools/feature_enable_p2.py` (freeze, mklogic, gate, prune, names, benchargs,
analyze), `bench/remote/fe2_build.sh`, `bench/remote/fe2_run.py`,
`bench/remote/fe2_slurm_run.sbatch`. Committed data:
`data/feature_enable_p2_frozen_gfx{942,950}.csv` (the predictions, frozen before any timing),
`data/feature_enable_p2_gate_gfx{942,950}.csv` (what happened to every cell before the GPU),
`data/feature_enable_p2_measured_gfx{942,950}.csv` (measured vs predicted, per cell and arm),
`data/feature_enable_p2_streamk_gfx{942,950}.csv` (the corrected whole-library strata).

### 11.1 What phase 1 got wrong before any GPU was used (reviewer corrections)

All from the codex review of `pt/feature-enable` (session ORCHESTRATOR.md); each is fixed in
`tools/feature_enable.py` `predict_entry` and re-run over both libraries.

1. **The split must be resolved before the inert test.** Phase 1 tested `grid == tiles` first and
   called the entry inert even when the incumbent itself splits K (`GlobalSplitU > 1`, or `-1`
   resolved by `calculateAutoGSU`, `ContractionSolution.cpp:1732-1806`). Removing that split is not
   inert: the edit replaces `tiles × GSU` workgroups by `tiles`. New stratum **S4w** ("edit
   collapses to whole tiles, split removed"); the gfx942 check cell 6 (32 tiles × GSU7) moves from
   S0b to S4.
2. **No partial-tile fixup on whole tiles.** When the streaming grid divides the tiles
   (`tiles % grid == 0`) every workgroup owns whole tiles and there are no partials; phase 1
   charged a fixup there. New stratum **S2w**; 770 506 of the 1 062 242 phase-1 S2 entries on
   gfx942 (main profile) and 331 of 451 on gfx950 move into it, with delta 0.
3. **Partials width is the compute type**, not the output type: `_WorkspaceSizePerElemC` is
   `computeBytes` for a non-atomic Stream-K kernel (`Solution.py:3466-3473`); the YAML's stored
   value is the incumbent's (e.g. 112 B/elem = GSU7 × 16 on cell 6) and is stale after the edit.
4. **Reduction is the host's**, tree or parallel (`select_reduction`, `streamk.cpp:149-172`,
   reconciled at `:758-761`), and the grid ladder depends on it.
5. **Arithmetic and wording:** the S0 total in §6 is 28 641 072 (13 932 333 + 12 499 349 +
   2 209 390), not 28 640 192; "+44 instructions" in §3 is +44 filtered assembly source lines.
6. **The guards had lost their identity.** 28/45 gfx942 and 11/30 gfx950 check rows match several
   logic files; phase 2 resolves each cell to one file (gfx942: re-running phase-1 `checks`
   reproduces the 45 rows with the file; gfx950: a logic scan that also matches the phase-1 GSU,
   identical rows taking successive files). This **restored three gfx950 cells** that a first
   freeze had substituted or merged (11: the GSU1 `Alik_Bljk_DB` S1 incumbent, not a GSU2 S4 one;
   26: the `Alik_Bjlk_DB` variant; 31: the `gfx950_id75a3` file). That re-freeze happened before
   any gfx950 timing; the superseded freeze is in git history.
7. **gfx950 rows 20-24 are Range-library rows** (`SolutionLibrary.py:111`,
   `PropertyMatching.hpp:828`): their "sizes" are range bounds, not one GEMM shape. They are not
   measured, and they must not be counted in an exact-entry census.

**Corrected gfx942 main profile** (304 CU, 35 561 455 default-reachable entries whose incumbent is
data-parallel; `data/feature_enable_p2_streamk_gfx942.csv`) **[V]** for the stratum, **[H]** for
the delta:

| stratum | entries | share | candidates |
|---|---:|---:|---:|
| S0b inert: K too short to split | 13 828 714 | 38.89 % | 0 |
| S0c inert: streaming grid collapses to DP | 12 499 281 | 35.15 % | 0 |
| S4 GSU incumbent (auto GSU) | 5 640 433 | 15.86 % | 0 |
| S0a inert: host degrades to DP | 2 209 323 | 6.21 % | 0 |
| S2w streaming, whole tiles (no fixup) | 770 506 | 2.17 % | 0 |
| S2 streaming | 291 736 | 0.82 % | 183 436 |
| S4 GSU incumbent (explicit GSU) | 216 414 | 0.61 % | 24 709 |
| S4w auto GSU, edit collapses to whole tiles | 96 244 | 0.27 % | 0 |
| S4w explicit GSU, edit collapses to whole tiles | 6 630 | 0.02 % | 16 |
| S1 k-split | 2 174 | 0.01 % | 2 152 |

S0 is 28 537 318 entries = **80.25 %** (phase 1: 80.54 %); candidates 210 313 = **0.59 %**. gfx950
main profile (960 entries): S2w 331, S0b 269, S2 120, S0c 104, S0a 46, S1 42, S4w 39, S4 9;
S0 = 43.65 %, 45 candidates.

### 11.2 Validity before stratification: six ways an edit fails without saying so

The per-cell CPU gate (`feature_enable_p2.py gate`) runs before anything is built, on the actual
edited state of every cell (the phase-1 codegen sample shares no solution with the guard set, so
phase 1's "the variants already proved they generate" did not hold). Two of the failure modes are
the phase-1 ones (§3.2); four are new.

| failure | how it shows up | found on | caught by |
|---|---|---|---|
| 1. edit dropped | resolved TPS/WA/WQS differ from the request, `Valid=True` | (phase 1); none in this set | compare resolved policy, incl. WQS |
| 2. empty assembly | SGPR overflow, "error 2", empty string, `Valid=True` | gfx942 cells 9, 29; gfx950 cell 4, cell 2's `sk5_ws` | treat empty asm as failure |
| 3. **edit inert on a handwritten kernel** **[M]** | the policy keys resolve to Stream-K but the emitted kernel is the incumbent's own code: same name, same asm line count, same SGPRs. The host would launch it as Stream-K | gfx950 cells 3, 19-24 (vLLM `wvSplitK`, hand-written MX GEMM) | compare edited vs incumbent name + asm size + SGPR |
| 4. **assembly that does not assemble** **[M]** | the generator emits text with `Valid=True`, but after `GlobalSplitU -> 0` it still references `s[sgprGSU]`; the assembler rejects "expected absolute expression" | gfx942 cell 18; gfx950 cells 12, 14, 15, 16, 27 (HHS/BBS `BiasSrcA/B` kernels) | assemble every edit (`amdclang++ -x assembler`) |
| 5. **scoped-library name collision** **[M]** | two groups ship a logic file with the same base name (Equality vs GridBased; `gfx950/` vs `gfx950_id75a3/`); one scoped file overwrote the other, so one cell silently measured another cell's kernel | gfx942 cells 11 & 26 (cell 11 benched 26's kernel); gfx950 cells 2 & 4 (cell 2 falsely failed the gate) | scoped file name carries the group; exact-name identity at run time |
| 6. **kernel symbol collision** **[M]** | a *generated* incumbent caches its assembly symbol in `CustomKernel.name` (`generated: true`); `Naming._getName` returns that cached name (`SolutionStructs/Naming.py:195-205,433`), so the edit is emitted under the **incumbent's** symbol although its solution name, size and SGPRs differ; the loader resolves the symbol to the incumbent's code and the host launches the data-parallel body with Stream-K arguments | gfx942 cell 7 (`ZB`; found on the GPU as a NaN result, then reproduced on the CPU) | drop a generated `CustomKernel` in the edited state (`feature_enable_p2.py edited_state`); check that every built `.globl` symbol is unique |

Plus generator rejects of complex-type Stream-K (gfx942 cells 4, 10, 13, 17, 32-35) and fused
all-to-all GEMMs (gfx950 13, 17, 18; they also need a multi-GPU partition). Every reject is pruned
before the build: create-library raises on any rejected solution in a file, and `ExactLogic`
indexes solutions by position (`SolutionLibrary.py:145`), so the survivors are renumbered.

**Identity at run time.** `feature_enable_p2.py names` computes every built solution's name from
its re-derived state; `fe2_run.py` accepts an arm only if the bench lists exactly that name, never
a token match. One wrinkle **[M]**: create-library sets a transient `state["Kernel"] = True`
(`CompactSolution.getKernels`, `CompactSolution.py:274-276`) that leaks into some solution names
as a `K1` token, so a stored or re-derived name and the run-time name can differ by that token
alone; identity ignores it and nothing else. The same solution shipped in `gfx950/` and
`gfx950_id75a3/` is listed once per library (cells 28 and 31 are one kernel; measured once).

**What reached the GPU:** gfx942 34 of 45 cells, gfx950 13 of 30 (plus 31 = 28). Failure 6 was
first seen on the GPU and is CPU-detectable once known; two more showed up only on the GPU (§11.5
item 1). Every one was caught by the run-time checks and is excluded, re-run after the fix, or
flagged in the measured tables.

**Generated occupancy.** The host's Stream-K grid uses the kernel's `CUOccupancy` *after*
emission, propagated by create-library (`tensilelite/create_library/run.py:458,631,662`) and used
as occupancy × CUs virtual CUs (`ContractionSolution.cpp:7489`, `streamk.cpp:465-485`), not the
YAML value the frozen prediction read. Re-emitting the 34 gfx942 `sk3` edits on the CPU
reproduces all 34 host grids (reviewer; cells 21/26/27 emit occupancy 2/1/2 against frozen
−1/−1/1). The gate should record generated occupancy and recompute the grid from it; the frozen
scores are kept as frozen.

### 11.3 Protocol

Per cell (`bench/remote/fe2_run.py`; one GPU, `--rotating 512 --workspace 134217728`):

1. identity by exact name (§11.2);
2. one launch per arm with `TENSILE_DB=0x200000`, recording the Stream-K launch summary (grid
   selected / final, tiles, skTiles, partials, workspace given / required, dpOnly, effective work
   assignment) and **the kernel name the host actually launched**;
3. `--verify_strict` on every arm, when M·N·K·B ≤ 3·10¹¹ (gfx942; a CPU reference for a 5·10¹¹
   complex-double GEMM runs for hours) or ≤ 2·10¹² (gfx950). Larger cells are UNVALIDATED and
   can never be enabled;
4. `iters` sized to ~60 ms per call; 6 interleaved blocks, alternately
   `inc sk3 [sk5_ws sk5_ws] sk3 inc` and `sk3 [sk5_ws] inc inc [sk5_ws] sk3` (the incumbent twice
   per block); every timed call re-checks the solution index and name it ran;
5. noise floor = max(1 %, largest |A/A| between the incumbent's two calls in a block).

`feature_enable_p2.py analyze` accepts an arm only if identity, launched kernel (the summary's
kernel name equals the expected solution's kernel name, i.e. without the run-time dispatch tokens
WGM/SU/SUM/SUS/GSUC/GSUWGMRR/WGMXCCG), launch summary, the exact (block, position) → arm layout
and complete blocks (2 + 2 positive finite times in each of ≥ 4 blocks, as many blocks as the run
declared, one `iters` value for all calls) all hold, and a launch summary with no kernel name is a
failure; one run per cell, duplicates counted once. A validation counts only with rc 0 **and** a
parsed finite norm error on both arms. `min` in the tables is the minimum over per-call means, not
hipblaslt-bench's own min. The guard enables an arm only for a frozen candidate (screened by its
best case `delta_best < 0`, **not** by a predicted point win: gfx942 cells 6 and 37 are candidates
with positive midpoints +5.1 % and +65 %) that is validated, that actually ran the requested path
(not whole tiles: no DP fallback and the final grid is not a divisor of the tile count; skTiles >
0; effective work assignment as requested), and that is faster than the floor on both mean and
min. A measured win outside the candidates is reported, never enabled. Limitation: every timed
call re-checks the solution index and name, not the solution UID; the UID is not recorded per
call.

**Two measurement errors found by review and corrected before these tables [M].** (i) The first
driver split result rows on every comma; complex types print `alpha`/`beta` as `(1,0)`, so on
gfx942 cells 6, 7, 20 and gfx950 cell 6 the "us" column was hipblaslt-Gflops (e.g. 0.128 instead
of 32 µs). The parser now splits outside parentheses and requires an exact column count. (ii) The
first token-matching driver could accept a same-MT neighbour. **Every number below is from a
complete rerun of both architectures with the corrected driver** (gfx942 cell 7 re-run once more
after the failure-6 fix, `run942c7`); the earlier runs are kept
untracked under `~/pt-data/feature-enable-p2/` and are not used.

### 11.4 Measured vs predicted

**gfx942, MI300X, `sk3`** **[G]** (`data/feature_enable_p2_measured_gfx942.csv`):

| cell | stratum | GSU | tiles | SK grid pred / host | arm | inc mean us | measured mean / min | A/A floor | predicted [best, worst] (mid) | pred error (mid) | verdict | guard |
|---:|---|---:|---:|---|---|---:|---|---:|---|---:|---|---|
| 2 | S0a | 1 | 44592 | 44592 / 44592 | sk3 | 2515.7 | +0.7% / +0.4% | 1.0% | [+0.0%, +0.0%] (+0.0%) | +0.7% | UNVALIDATED inert confirmed | keep incumbent |
| 3 | S0a | 1 | 1240 | 1240 / 1240 | sk3 | 78.3 | -0.2% / -0.2% | 1.0% | [+0.0%, +0.0%] (+0.0%) | -0.2% | inert confirmed | keep incumbent |
| 5 | S0b | 1 | 256 | 256 / 256 | sk3 | 1335.6 | -0.1% / -0.3% | 1.0% | [+0.0%, +0.0%] (+0.0%) | -0.1% | UNVALIDATED inert confirmed | keep incumbent |
| 6 | S4 | 7 | 32 | 288 / 288 | sk3 | 417.7 | -6.9% / -6.9% | 1.0% | [-19.5%, +29.7%] (+5.1%) | -12.0% | inside bound | enable |
| 7 | S0b | 1 | 140 | 140 / 140 | sk3 | 6.5 | +25.8% / +8.0% | 53.3% | [+0.0%, +0.0%] (+0.0%) | +25.8% | inert confirmed | keep incumbent |
| 8 | S0c | 1 | 304 | 304 / 304 | sk3 | 107.8 | +0.7% / +0.6% | 2.0% | [+0.0%, +0.0%] (+0.0%) | +0.7% | inert confirmed | keep incumbent |
| 11 | S1 | 1 | 8 | 96 / 96 | sk3 | 151.8 | -85.9% / -86.1% | 1.0% | [-90.6%, +5.2%] (-42.7%) | -43.2% | inside bound | enable |
| 12 | S1 | 1 | 16 | 64 / 64 | sk3 | 20.3 | -42.4% / -42.9% | 1.0% | [-67.0%, +40.0%] (-13.5%) | -28.9% | inside bound | enable |
| 14 | S1 | 1 | 120 | 240 / 240 | sk3 | 13.5 | +30.0% / +30.7% | 1.2% | [-49.0%, +3.1%] (-22.9%) | +53.0% | worse than bound | keep incumbent |
| 15 | S1 | 1 | 2 | 4 / 4 | sk3 | 16.4 | -26.3% / -27.1% | 1.0% | [-42.0%, +24.0%] (-9.0%) | -17.3% | inside bound | enable |
| 16 | S1 | 1 | 132 | 264 / 264 | sk3 | 14.9 | +4.6% / +4.0% | 1.4% | [-47.5%, +7.5%] (-20.0%) | +24.6% | inside bound | keep incumbent |
| 19 | S1 | 1 | 123 | 246 / 246 | sk3 | 56.6 | +32.5% / +32.0% | 1.0% | [-49.3%, +2.0%] (-23.7%) | +56.1% | worse than bound | keep incumbent |
| 20 | S2 | 1 | 456 | 304 / 304 | sk3 | 71757.2 | -12.7% / -12.7% | 1.9% | [-25.0%, +0.1%] (-12.4%) | -0.2% | UNVALIDATED inside bound | keep incumbent (faster but not validated) |
| 21 | S2 | 1 | 451 | 301 / 451 | sk3 | 77.2 | +0.8% / +0.5% | 5.9% | [-21.2%, +11.2%] (-5.0%) | +5.8% | inside bound (edit ran whole tiles) | keep incumbent |
| 22 | S2w | 1 | 608 | 304 / 304 | sk3 | 480.7 | -0.6% / -0.4% | 1.8% | [+0.0%, +0.0%] (+0.0%) | -0.6% | inside bound | keep incumbent |
| 23 | S2w | 1 | 2736 | 304 / 304 | sk3 | 1588.2 | -3.7% / -3.9% | 1.1% | [+0.0%, +0.0%] (+0.0%) | -3.7% | UNVALIDATED better than bound | keep incumbent (measured win outside the predicted candidates) |
| 24 | S2w | 1 | 1824 | 304 / 304 | sk3 | 226.2 | -0.4% / +0.1% | 1.2% | [+0.0%, +0.0%] (+0.0%) | -0.4% | inside bound | keep incumbent |
| 25 | S2w | 1 | 608 | 304 / 304 | sk3 | 283.7 | -0.8% / -0.6% | 1.0% | [+0.0%, +0.0%] (+0.0%) | -0.8% | inside bound | keep incumbent |
| 26 | S2 | 1 | 448 | 299 / 299 | sk3 | 205.9 | +5.2% / +3.7% | 1.8% | [+0.0%, +75.0%] (+37.5%) | -32.3% | inside bound | keep incumbent |
| 27 | S2 | 1 | 400 | 267 / 400 | sk3 | 11.8 | +1.2% / +1.2% | 1.0% | [+1066.7%, +3200.0%] (+2133.3%) | -2132.2% | better than bound (edit ran whole tiles) | keep incumbent |
| 28 | S2w | 1 | 608 | 304 / 304 | sk3 | 2646.6 | +0.2% / +0.2% | 1.0% | [+0.0%, +0.0%] (+0.0%) | +0.2% | UNVALIDATED inside bound | keep incumbent |
| 30 | S4 | 2 | 152 | 304 / 304 | sk3 | 12.9 | +6.0% / +7.0% | 1.2% | [+2.1%, +6.2%] (+4.2%) | +1.8% | inside bound | keep incumbent |
| 31 | S4 | 2 | 100 | 200 / 200 | sk3 | 13.4 | +1.7% / +1.8% | 1.0% | [+6.7%, +20.0%] (+13.3%) | -11.6% | better than bound | keep incumbent |
| 36 | S4 | 65 | 1 | 8 / 8 | sk3 | 10.6 | +4.2% / +9.6% | 36.6% | [+360.0%, +740.0%] (+550.0%) | -545.8% | better than bound | keep incumbent |
| 37 | S4 | 8 | 16 | 256 / 256 | sk3 | 15.6 | -4.8% / -5.1% | 1.0% | [-40.0%, +170.0%] (+65.0%) | -69.8% | UNVALIDATED inside bound | keep incumbent (faster but not validated) |
| 38 | S4 | 2 | 116 | 232 / 232 | sk3 | 263.8 | -1.1% / -1.1% | 1.0% | [+0.2%, +0.5%] (+0.3%) | -1.4% | UNVALIDATED better than bound | keep incumbent (measured win outside the predicted candidates) |
| 39 | S4 | 2 | 152 | 304 / 304 | sk3 | 2157.8 | +0.1% / -0.7% | 1.0% | [+1.3%, +3.8%] (+2.5%) | -2.4% | UNVALIDATED better than bound | keep incumbent |
| 40 | S4 | 2 | 152 | 304 / 304 | sk3 | 806.9 | +0.9% / +0.8% | 2.3% | [+2.5%, +7.6%] (+5.1%) | -4.2% | inside bound | keep incumbent |
| 41 | S4 | 2 | 152 | 304 / 304 | sk3 | 20.0 | +1.9% / +2.5% | 1.5% | [+4.2%, +12.5%] (+8.3%) | -6.4% | better than bound | keep incumbent |
| 42 | S4 | 2 | 152 | 304 / 304 | sk3 | 42.7 | -4.1% / -4.4% | 1.0% | [+8.3%, +25.0%] (+16.7%) | -20.8% | better than bound | keep incumbent (measured win outside the predicted candidates) |
| 43 | S4 | 5 | 14 | 28 / 28 | sk3 | 9.1 | +33.6% / +39.2% | 16.6% | [+4.7%, +101.6%] (+53.1%) | -19.5% | inside bound | keep incumbent |
| 44 | S4 | 5 | 14 | 28 / 28 | sk3 | 12.5 | -21.1% / -4.0% | 57.4% | [+18.8%, +106.2%] (+62.5%) | -83.6% | inside bound | keep incumbent |
| 45 | S4 | 304 | 1 | 304 / 304 | sk3 | 187.1 | +0.9% / -0.0% | 1.1% | [+2.3%, +695.2%] (+348.7%) | -347.8% | better than bound | keep incumbent |
| 46 | S4 | 4 | 64 | 256 / 256 | sk3 | 17.5 | +10.2% / +10.5% | 2.4% | [+1.6%, +7.8%] (+4.7%) | +5.5% | inside bound | keep incumbent |

**gfx950, MI355X, `sk3` and `sk5_ws`** **[G]** (`data/feature_enable_p2_measured_gfx950.csv`):

| cell | stratum | GSU | tiles | SK grid pred / host | arm | inc mean us | measured mean / min | A/A floor | predicted [best, worst] (mid) | pred error (mid) | verdict | guard |
|---:|---|---:|---:|---|---|---:|---|---:|---|---:|---|---|
| 2 | S0a | 1 | 1330 | 1330 / 1330 | sk3 | 167.9 | +0.4% / +0.5% | 1.0% | [+0.0%, +0.0%] (+0.0%) | +0.4% | inert confirmed | keep incumbent |
| 5 | S0b | 1 | 120 | 120 / 120 | sk3 | 13.4 | +5.7% / +5.7% | 1.0% | [+0.0%, +0.0%] (+0.0%) | +5.7% | INERT FALSIFIED | keep incumbent |
| 5 | S0b | 1 | 120 | 120 / 120 | sk5_ws | 13.4 | +6.4% / +6.4% | 1.0% | [+0.0%, +0.0%] (+0.0%) | +6.4% | INERT FALSIFIED (host ran StaticGrid, not Hybrid) | keep incumbent |
| 6 | S0b | 1 | 1 | 1 / 1 | sk3 | 5.5 | +5.6% / +12.8% | 12.4% | [+0.0%, +0.0%] (+0.0%) | +5.6% | inert confirmed | keep incumbent |
| 6 | S0b | 1 | 1 | 1 / 1 | sk5_ws | 5.5 | +10.9% / +12.5% | 12.4% | [+0.0%, +0.0%] (+0.0%) | +10.9% | inert confirmed (host ran StaticGrid, not Hybrid) | keep incumbent |
| 7 | S0b | 1 | 1 | 1 / 1 | sk3 | 5.6 | +8.8% / +8.6% | 11.1% | [+0.0%, +0.0%] (+0.0%) | +8.8% | inert confirmed | keep incumbent |
| 7 | S0b | 1 | 1 | 1 / 1 | sk5_ws | 5.6 | +10.6% / +10.8% | 11.1% | [+0.0%, +0.0%] (+0.0%) | +10.6% | inert confirmed (host ran StaticGrid, not Hybrid) | keep incumbent |
| 8 | S0c | 1 | 256 | 256 / 256 | sk3 | 8.3 | -1.3% / -1.0% | 1.0% | [+0.0%, +0.0%] (+0.0%) | -1.3% | INERT FALSIFIED | keep incumbent |
| 8 | S0c | 1 | 256 | 256 / 256 | sk5_ws | 8.3 | +0.9% / +0.5% | 1.0% | [+0.0%, +0.0%] (+0.0%) | +0.9% | inert confirmed (host ran StaticGrid, not Hybrid) | keep incumbent |
| 9 | S0c | 1 | 256 | 256 / 256 | sk3 | 17.5 | +5.1% / +5.3% | 1.0% | [+0.0%, +0.0%] (+0.0%) | +5.1% | INERT FALSIFIED | keep incumbent |
| 9 | S0c | 1 | 256 | 256 / 256 | sk5_ws | 17.5 | +5.5% / +5.6% | 1.0% | [+0.0%, +0.0%] (+0.0%) | +5.5% | INERT FALSIFIED (host ran StaticGrid, not Hybrid) | keep incumbent |
| 10 | S0c | 1 | 256 | 256 / 256 | sk3 | 11.4 | +7.5% / +7.7% | 1.0% | [+0.0%, +0.0%] (+0.0%) | +7.5% | INERT FALSIFIED | keep incumbent |
| 10 | S0c | 1 | 256 | 256 / 256 | sk5_ws | 11.4 | +8.1% / +8.2% | 1.0% | [+0.0%, +0.0%] (+0.0%) | +8.1% | INERT FALSIFIED (host ran StaticGrid, not Hybrid) | keep incumbent |
| 11 | S1 | 1 | 64 | 256 / 256 | sk3 | 42.1 | -63.1% / -63.3% | 1.0% | [-73.4%, +7.8%] (-32.8%) | -30.3% | inside bound | enable |
| 11 | S1 | 1 | 64 | 256 / 256 | sk5_ws | 42.1 | -63.1% / -63.2% | 1.0% | [-73.4%, +7.8%] (-32.8%) | -30.3% | inside bound (host ran StaticGrid, not Hybrid) | keep incumbent (faster, but the requested Stream-K path did not run) |
| 25 | S4 | 2 | 64 | 256 / 256 | sk3 | 24.9 | -37.8% / -37.9% | 5.3% | [-46.9%, +15.6%] (-15.6%) | -22.2% | inside bound | enable |
| 25 | S4 | 2 | 64 | 256 / 256 | sk5_ws | 24.9 | -38.0% / -37.9% | 5.3% | [-46.9%, +15.6%] (-15.6%) | -22.3% | inside bound (host ran StaticGrid, not Hybrid) | keep incumbent (faster, but the requested Stream-K path did not run) |
| 26 | S4 | 2 | 64 | 256 / 256 | sk3 | 24.9 | -38.6% / -38.8% | 1.0% | [-46.9%, +15.6%] (-15.6%) | -23.0% | inside bound | enable |
| 26 | S4 | 2 | 64 | 256 / 256 | sk5_ws | 24.9 | -38.5% / -38.6% | 1.0% | [-46.9%, +15.6%] (-15.6%) | -22.9% | inside bound (host ran StaticGrid, not Hybrid) | keep incumbent (faster, but the requested Stream-K path did not run) |
| 28 | S4 | 6 | 40 | 80 / 80 | sk3 | 10.8 | +44.3% / +43.3% | 1.5% | [+50.0%, +183.3%] (+116.7%) | -72.4% | better than bound | keep incumbent |
| 28 | S4 | 6 | 40 | 80 / 80 | sk5_ws | 10.8 | +45.7% / +45.4% | 1.5% | [+50.0%, +183.3%] (+116.7%) | -71.0% | better than bound (host ran StaticGrid, not Hybrid) | keep incumbent |
| 29 | S4 | 6 | 40 | 80 / 80 | sk3 | 10.8 | +44.3% / +43.3% | 1.0% | [+50.0%, +183.3%] (+116.7%) | -72.4% | better than bound | keep incumbent |
| 29 | S4 | 6 | 40 | 80 / 80 | sk5_ws | 10.8 | +44.4% / +44.5% | 1.0% | [+50.0%, +183.3%] (+116.7%) | -72.2% | better than bound (host ran StaticGrid, not Hybrid) | keep incumbent |
| 30 | S4 | 2 | 64 | 256 / 256 | sk3 | 21.6 | +9.9% / +9.1% | 1.0% | [+50.0%, +500.0%] (+275.0%) | -265.1% | better than bound | keep incumbent |
| 30 | S4 | 2 | 64 | 256 / 256 | sk5_ws | 21.6 | +10.0% / +9.5% | 1.0% | [+50.0%, +500.0%] (+275.0%) | -265.0% | better than bound (host ran StaticGrid, not Hybrid) | keep incumbent |

Summary by stratum (`analyze` output; gmean of edit/incumbent over `mean_us`):

gfx942:

| stratum | arm | cells | gmean edit/inc (mean_us) | median measured | median predicted mid | median abs pred error | verdicts | guard enables |
|---|---|---:|---:|---:|---:|---:|---|---:|
| S0a | sk3 | 2 | +0.23% | +0.23% | +0.00% | 0.45% | {'UNVALIDATED inert confirmed': 1, 'inert confirmed': 1} | 0 |
| S0b | sk3 | 2 | +12.13% | +12.88% | +0.00% | 12.94% | {'UNVALIDATED inert confirmed': 1, 'inert confirmed': 1} | 0 |
| S0c | sk3 | 1 | +0.65% | +0.65% | +0.00% | 0.65% | {'inert confirmed': 1} | 0 |
| S1 | sk3 | 6 | -31.02% | -10.85% | -21.46% | 36.08% | {'inside bound': 4, 'worse than bound': 2} | 3 |
| S2 | sk3 | 4 | -1.61% | +0.98% | +16.25% | 19.05% | {'UNVALIDATED inside bound': 1, 'inside bound (edit ran whole tiles)': 1, 'inside bound': 1, 'better than bound (edit ran whole tiles)': 1} | 0 |
| S2w | sk3 | 5 | -1.07% | -0.60% | +0.00% | 0.60% | {'inside bound': 3, 'UNVALIDATED better than bound': 1, 'UNVALIDATED inside bound': 1} | 0 |
| S4 | sk3 | 14 | +0.94% | +0.90% | +10.83% | 11.80% | {'inside bound': 6, 'better than bound': 5, 'UNVALIDATED inside bound': 1, 'UNVALIDATED better than bound': 2} | 1 |

gfx950:

| stratum | arm | cells | gmean edit/inc (mean_us) | median measured | median predicted mid | median abs pred error | verdicts | guard enables |
|---|---|---:|---:|---:|---:|---:|---|---:|
| S0a | sk3 | 1 | +0.35% | +0.35% | +0.00% | 0.35% | {'inert confirmed': 1} | 0 |
| S0b | sk3 | 3 | +6.69% | +5.66% | +0.00% | 5.66% | {'INERT FALSIFIED': 1, 'inert confirmed': 2} | 0 |
| S0b | sk5_ws | 3 | +9.28% | +10.64% | +0.00% | 10.64% | {'INERT FALSIFIED (host ran StaticGrid, not Hybrid)': 1, 'inert confirmed (host ran StaticGrid, not Hybrid)': 2} | 0 |
| S0c | sk3 | 3 | +3.73% | +5.14% | +0.00% | 5.14% | {'INERT FALSIFIED': 3} | 0 |
| S0c | sk5_ws | 3 | +4.77% | +5.48% | +0.00% | 5.48% | {'inert confirmed (host ran StaticGrid, not Hybrid)': 1, 'INERT FALSIFIED (host ran StaticGrid, not Hybrid)': 2} | 0 |
| S1 | sk3 | 1 | -63.15% | -63.15% | -32.81% | 30.34% | {'inside bound': 1} | 1 |
| S1 | sk5_ws | 1 | -63.10% | -63.10% | -32.81% | 30.29% | {'inside bound (host ran StaticGrid, not Hybrid)': 1} | 0 |
| S4 | sk3 | 5 | -2.69% | +9.86% | +116.67% | 72.37% | {'inside bound': 2, 'better than bound': 3} | 2 |
| S4 | sk5_ws | 5 | -2.45% | +10.02% | +116.67% | 70.98% | {'inside bound (host ran StaticGrid, not Hybrid)': 2, 'better than bound (host ran StaticGrid, not Hybrid)': 3} | 0 |

### 11.5 What the measurements confirm and refute

1. **[G] Two more silent failures, only visible on the GPU, and one that the GPU exposed.**
   - **Wrong results (7th mode).** gfx942 cell 38 (`BBS_STA`, swizzled A, auto-GSU 2): the edit
     passes every CPU check, launches the expected Stream-K kernel (`TPSSK` in the launch
     summary), and returns norm error 1.00 (117 079 / 118 784 elements out of tolerance; incumbent
     1.9·10⁻⁴). **The cause is not established.**
   - **The host ignores the work-assignment request (8th mode).** Every gfx950 `sk5_ws` arm
     (Hybrid + WorkQueueStealing) ran with `EffectiveWorkAssignment=StaticGrid`: no dynamic queue
     and no stealing executed. `sk5_ws` − `sk3` ranges −0.13 … +5.23 pp (median ≈ +0.4 pp) over
     the 12 pairs: a second static-grid kernel, and no work-stealing claim follows from it.
   - **Symbol collision (failure 6, §11.2).** gfx942 cell 7 (`ZB`, 2 240 complex outputs):
     the first runs launched a kernel whose name equals the incumbent's exactly (`TPSN`), with a
     NaN result. On the CPU both emitted objects carry the incumbent's cached symbol (gate sizes
     2 130 / 2 273 lines, 78 / 92 SGPRs, different `.text`); only cell 7 of the 68 built symbols
     collides. After dropping the generated `CustomKernel` from the edited state the edit emits
     a distinct `TPSSK` symbol; rebuilt and re-run, it launches `TPSSK`, passes `--verify_strict`
     (norm 3.6·10⁻¹⁶) and measures as an inert control (below). The earlier "−7 % inert-control
     win" and the NaN were both the wrong kernel.

   Cell 37 (`xf32`) fails `--verify_strict` for the incumbent as well, with a similar (not
   identical) norm error (6.27382·10⁻⁴ vs 6.27383·10⁻⁴ against a 10⁻⁵ limit); it stays
   UNVALIDATED, and the cause is not attributed. Every gfx950 arm passed.
2. **[G] The inert class: the decomposition claim holds; "zero delta" holds on gfx942 and fails
   on gfx950.** On all 12 accepted S0 controls the host's final grid equals the tile count, as
   transcribed. Time: gfx942, **three** validated controls (3, 7, 8) plus two too large to
   validate (2, 5); 3, 8 and the unvalidated 2, 5 are within ±0.7 %, and 7 (6.5 µs) is +25.8 %
   mean / +8.0 % min-of-calls against a 53 % A/A floor, i.e. unresolved. gfx950 `sk3`: 3 of 7
   within the floor (2, and 6, 7 inside their 11–12 % floors); 4 of 7 outside it, +5.1 … +7.5 %
   (5, 9, 10) and −1.3 % mean on cell 8 (its min-of-calls −1.0 % is within the 1 % floor). The
   edited kernel is a different code object even when it runs whole tiles (GSU0, the Stream-K
   loop, +9 to +29 SGPRs, §3). Restated: S0 (80.25 % of gfx942) is **"nothing to gain"**, not
   "nothing to lose"; enabling Stream-K wholesale would slow most gfx950 S0 entries by ~5–8 %.
3. **[G] The phase-1 key prediction — Stream-K loses where the incumbent already auto-splits — is
   confirmed in direction for most cells and over-stated in size.** gfx942 S4 with auto GSU,
   cells 38–46: 38 computes wrong results, 39 is too large to validate, 44 has a 57 % floor. The
   six validated low-noise cells (40–43, 45, 46) have median **+1.4 %** (+0.9 % including 44);
   three are slower beyond their floor (41, 43, 46), two within it (40, 45), and one is a
   validated beyond-floor **win**: cell 42, −4.1 % (all blocks −4.8 … −3.2 %), outside the
   candidates and so not enabled. Predicted for these cells: median best case +2.5 %, midpoint
   +8.3 % (stratum median best case +5.36 %, §4.2). The loss is mostly real and usually smaller
   than the model's minimum; cell 42 shows it is not universal.
4. **[G] Where Stream-K wins, it wins big.** Seven enables:
   - gfx942 S1 cells 11 (−86 %, 8 tiles → grid 96), 12 (−42 %, 16 → 64), 15 (−26 %, 2 → 4);
   - gfx942 S4 cell 6 (−6.9 %): `ZB`, 32 tiles × GSU7 = 224 workgroups replaced by a 288-workgroup
     Stream-K grid. Cell 6 was a candidate by its best case only; its predicted midpoint is +5.1 %;
   - gfx950 S1 cell 11 (−63 %) and S4 cells 25, 26 (−38 %, GSU2 on 64 tiles vs a 256 grid) —
     three cells of one FP64 shape, 128×128×1024, with different transposes and solutions.

   All seven are inside their frozen bounds and faster than their predicted midpoint; six of the
   seven had a negative midpoint. gfx942 cell 20 (S2, `Z`, −12.7 %, inside its bound) is too
   large to validate and is not enabled. The S1 cells that lose (gfx942 14, 16, 19: +30, +5,
   +33 %) have 120–132 tiles and a split factor of 2 at 13–57 µs. **Split factor 2 alone does not
   explain the losses:** cell 15 is also split 2 (2 tiles on 4 workgroups) and wins 26 %. **[H]**
   A fixed Stream-K cost (partial tiles, fixup, workspace synchronisation) that the model lacks,
   relative to a near-full device of tiles, is the candidate term; it is not measured here.
5. **[G] Structural reading for S4 (hypothesis from 19 cells).** Let r = SK grid / (tiles ×
   incumbent GSU), Stream-K's parallelism over the incumbent split's:

   | r | cells | measured delta |
   |---|---|---|
   | r < 1 | gfx942 43 (r 0.4); gfx950 28, 29 (r 0.33) | loss, +34 … +44 % (36 and 44 have floors ≥ 37 %) |
   | r = 1 | gfx942 30, 31, 39-42, 45, 46 (38 excluded) | median +0.9 %, −4.1 … +10.2 % |
   | r > 1 | gfx942 6 (1.29, −6.9 %), 37 (2, −4.8 %, unvalidated); gfx950 25, 26 (2, −38 %), 30 (2, int8, +9.9 %) | 4 of 5 faster |

   **[H]** r comes free from the frozen table and is a candidate term for the S4 bound, but
   "r ≤ 1 → no gain" is **refuted** as a rule by cell 42 (r = 1, validated −4.1 %), and r does
   not explain gfx950 cell 30 (r = 2, +9.9 %) or gfx942 cell 46 (+10.2 % against a +4.7 %
   midpoint).
6. **[V] Two host grids differ from the transcription, and the cause is codegen occupancy.**
   gfx942 cells 21 and 27: the host launched grid = tiles (451, 400) where the transcription
   predicted a streaming grid (301, 267); cell 26 matched (299). The emitted kernels have
   `CUOccupancy` 2 / 1 / 2 (cells 21 / 26 / 27) where the frozen YAML said −1 / −1 / 1; at
   occupancy 2 the host's budget is 608 virtual CUs, so 451 and 400 tiles fit in one wave and the
   grid is the tile count (§11.2, "Generated occupancy"). Re-emitting all 34 `sk3` edits
   reproduces all 34 host grids. Both cells are flagged "edit ran whole tiles"; their frozen
   scores are kept, and the error is charged to the transcription.
7. **Prediction error (gfx942, 29 non-inert rows, five of them S2w with a zero prediction).**
   Bound coverage 18 inside / 9 better / 2 worse; median |measured − midpoint| **12.0 pp**. Strict
   sign agreement (product > 0) **15/29**; 19/29 only if a zero prediction counts as agreeing with
   any non-positive result. Restricted to validated, non-complex rows with a non-zero midpoint
   (20 rows): signs 13/20, median |error| **22.7 pp**, 12 inside / 6 better / 2 worse, and six
   errors are positive (measured slower than the midpoint). gfx950, 6 rows: median 51 pp (wide
   S4 bounds), signs 6/6, 3 inside / 3 better. The errors are **not one-sided**: the model
   over-predicts most S4 losses, but under-predicts the S1 losses of 14, 16 and 19 (two beyond
   the bound) and cell 46's S4 loss.
8. **Eligibility, not measurement.** Of the guard set, 34/45 gfx942 and 13/30 gfx950 cells were
   eligible to run; none of the eligible gfx950 cells is an S2 cell (they all failed the gate or
   are Range rows). The device library is the scoped one by construction: the edited names
   (`TPSSK` on these incumbents) exist only there.

### 11.6 Procedure update

The five steps of §1 stand, with these changes:

- **Validity has three CPU parts and three GPU parts, and they come before anything is counted.**
  CPU: (a) resolved policy = request (TPS / WA / WQS); (b) non-empty assembly that **assembles**;
  (c) the edit is not inert on a handwritten custom kernel. GPU: (d) the host's launch summary
  names the edited kernel and the requested path (grid, skTiles, effective work assignment);
  (e) `--verify_strict` passes on the cell's own shape; (f) every timed call ran the expected
  index and name. (b) stopped 9 cells, (c) 7, (d) caught cell 7 and every `sk5_ws` arm, (e)
  caught cell 38 — each of which (a)–(c) passed. Add (g), CPU, learned from cell 7: every built
  kernel symbol is unique (the edited state drops a generated incumbent's cached
  `CustomKernel.name`), and (h), CPU: recompute the predicted grid from the **generated**
  `CUOccupancy`, not the YAML value (§11.5 item 6).
- **Identity is the exact built name**, never tokens or a file base name; the scoped library
  names files by group (§11.2, failure 5).
- **Parse benchmark output by header, with an exact column count** (complex scalars contain
  commas).
- **Inert means "same decomposition", free to prove; it does not mean "same time".** Inert entries
  keep the incumbent because the guard never enables them.
- **The S4 bound is a candidate for the parallelism ratio r, and the S1 bound for a fixed
  Stream-K cost** (§11.5 items 4–5); neither is a rule yet (cell 42 and cell 15 are direct
  exceptions). Without them the bound is wide and right in sign for 13 of 20 validated rows.
- **Scope of the conclusions.** Every bench row ran with bias, activation and scaling disabled;
  the results are for the unfused packed frame. A problem type that supports an epilogue is not
  a test of that epilogue under the edit.
- **USO / determinism.** **[H]** The winning edits (S1, S4) split K across workgroups, so a
  tile's summation order depends on its place in the grid, and the USO path forces data-parallel
  whole tiles (`uniformOrderDataParallel`, §6). Under the project's determinism target (USO row or
  column equivalence) the seven enables are not admissible as measured; the S0 / S2w entries that
  never split a tile are admissible and have nothing to gain. Not measured here (no
  `--uniform_check` runs).

### 11.7 Reproducing phase 2

```bash
P=polymorphic-tensile; D=~/pt-data/feature-enable-p2
E="env PATH=/opt/rocm/llvm/bin:$PATH PYTHONPATH=<build>/tensilelite/rocisa"
python3 $P/tools/feature_enable_p2.py freeze --arch gfx950 \
    --checks $P/data/feature_enable_checks_gfx950.csv --out $P/data/feature_enable_p2_frozen_gfx950.csv
$E python3 $P/tools/feature_enable_p2.py mklogic --frozen $P/data/feature_enable_p2_frozen_gfx950.csv \
    --out-dir $D/logic950 --variant sk3 --variant sk5_ws
$E python3 $P/tools/feature_enable_p2.py gate  --logic-dir $D/logic950 --out $D/gate950.csv
$E python3 $P/tools/feature_enable_p2.py prune --logic-dir $D/logic950 --gate $D/gate950.csv
$E python3 $P/tools/feature_enable_p2.py names --logic-dir $D/logic950 --out $D/names950.csv
python3 $P/tools/feature_enable_p2.py benchargs --frozen $P/data/feature_enable_p2_frozen_gfx950.csv \
    --logic-dir $D/logic950 --names $D/names950.csv --out $D/cells950_v3.txt
# remote: logic into Logic/asm_full/ptfe950, then build and run on one GPU
bench/remote/fe2_build.sh <ROOT> gfx950 ptfe950 48
sbatch -p <partition> bench/remote/fe2_slurm_run.sbatch <ROOT> gfx950 <ROOT>/cells950_v3.txt <ROOT>/run950v4 --repeats 6
python3 $P/tools/feature_enable_p2.py analyze --frozen $P/data/feature_enable_p2_frozen_gfx950.csv \
    --run $D/run950v4 --logic-dir $D/logic950 --names $D/names950.csv \
    --out $P/data/feature_enable_p2_measured_gfx950.csv
```

gfx942: `--files-from $D/checks942_rerun.csv` at freeze, `--variant sk3` only, and
`HIP_VISIBLE_DEVICES=<idle GPU> python3 fe2_run.py ... --max-validate 3e11` instead of Slurm.


## 12. Phase 3: work stealing on the incumbents (session `feature-enable-p3`)

Hardware:
- an MI300X node: gfx942, 304 CUs, 8 XCDs, ROCm 7.2.0;
- an MI355X node under Slurm: gfx950, 256 CUs, 8 XCDs.

hipBLASLt is 100501 in every log. All predictions were frozen at `445f17d9415` before any phase-3
timing (`data/feature_enable_p3_frozen_gfx9{42,50}.csv`,
`data/feature_enable_p3_fingerprint_pred.csv`).

Each cell's incumbent tuned kernel gets four arms:

| arm | what it is |
|---|---|
| `inc` | the incumbent |
| `sk3` | static Stream-K (the phase-2 edit) |
| `sk4` ("Q") | WorkAssignment = DynamicWorkQueue |
| `sk4_ws` ("S") | sk4 + WorkQueueStealing = 1 |

Labels: [V] read from the code at HEAD, [M] measured, [G] graph inference, [H] hypothesis. Code
paths are relative to `projects/hipblaslt/`; `ContractionSolution.cpp` and `StreamK.cpp` are in
`tensilelite/src/`.

### 12.1 Task 1: why every phase-2 stealing request ran StaticGrid

**[V] What happened.** Phase 2 asked for stealing as WorkAssignment = Hybrid +
WorkQueueStealing = 1. The host resolves Hybrid per call:
- `streamK5EffectiveDynamic` (`tensilelite/src/ContractionSolution.cpp:6278-6330`) chooses
  dynamic only from a debug force, the API tile-scheduling mode, or an SM-count target.
- The mode defaults to OFF:
  - `tensilelite/include/Tensile/ContractionProblem.hpp:272`, `m_streamKTileSchedulingMode = 0`;
  - `library/src/amd_detail/rocblaslt/src/include/handle.h:467`, `streamk_tile_scheduling_ext = 0`.
- OFF with no SM-count target returns static, reason `"api-off-static"` (`:6308-6311`).
- `:6717-6726` then sets `effectiveWorkAssignment = hasDynamicAssignment() || effectiveDynamic ?
  DynamicWorkQueue : StaticGrid`.

So every Hybrid arm ran StaticGrid, with no queue and nothing to steal. §11.5 (the 8th mode)
recorded the effect; this is its cause.

**[G] As a graph edge.** Phase 2's graph had a wrong edge, `Hybrid + WQS=1 → stealing`. Hybrid's
real edge into the effective assignment passes through a per-call API node that defaults to OFF,
never through a logic node.

**The edit: no host or codegen change.** On the incumbent's Stream-K variant:
- sk4: WorkAssignment StaticGrid → DynamicWorkQueue;
- sk4_ws: the same, plus WorkQueueStealing = 1.

A DynamicWorkQueue kernel is dynamic by construction (`hasDynamicAssignment`). [M] Every sk4 and
sk4_ws launch summary reports `EffectiveWorkAssignment = DynamicWorkQueue`. §12.4 shows the
stealing itself running.

**[G] Which incumbents would steal.** Stealing changes the schedule only when one per-XCD queue
runs dry while another still holds items at the tail of the launch. The frozen queue model
(`queue_makespan`, transcribing §12.2) gives 0 stolen items for sk4_ws on every production cell,
on both architectures (`sk4_ws_dyn_stolen` in `data/feature_enable_p3_frozen_gfx9{42,50}.csv`).
It therefore predicts S/Q = 0 there, and stealing only on the capped synthetic fingerprint
(§12.4).

### 12.2 The dynamic decomposition behind the predictions [V]

- **Split and reduction.** `allowSplit = arrivalFixup && splittable` (`ContractionSolution.cpp:8014-8017`).
  `allowParallel` needs Hybrid (`:8025-8026`), so a DynamicWorkQueue split tile is reduced by
  arrival fixup.
- **Grid** (`StreamK.cpp:336-344`).
  - grid = min(totalItems, gridBound).
  - gridBound = min(residentGrid, flagSlots) when tiles are split.
  - residentGrid = CUs × max(1, occupancy), capped by `persistentMaxCUs` (`StreamK.cpp:423-430`).
  - The cap comes from `TENSILE_PERSISTENT_MAX_CUS`, else `TENSILE_STREAMK_MAX_CUS`
    (`tensilelite/include/Tensile/AMDGPU.hpp:349`).
- **Queues.**
  - `bakedQueueCount` (`StreamK.cpp:155-173`).
  - NumXCD = 8 on gfx942 and gfx950 (`tensilelite/rocisa/rocisa/include/hardware_caps.hpp:621`).
  - With stealing, a queue whose home fetch is empty steals once from its next neighbour,
    (q + 1) & mask (`tensilelite/tensilelite/Components/StreamK.py:735-739`).
- **Split lengths.** `evenSplitBase` (`tensilelite/include/Tensile/StreamK.hpp:675-678`).
- **Workspace.** One partial tile per part of a split tile, none for whole tiles
  (`ContractionSolution.cpp:8208-8213`).

These are transcribed in `tools/feature_enable_p3.py` (`dynamic_split`, `queue_makespan`) for
`predict` and `fingerprint`.

### 12.3 Task 2: measured vs predicted [M]

**Protocol.**
- **Producer.** `bench/remote/fe2_run.py` fail-closed-v5:
  - ABBA blocks, 6 repeats;
  - 512 MiB rotating buffer;
  - `--verify_strict` on every arm up to the size limit.
- **Reduction.** `tools/feature_enable_p2.py analyze --ids`, with the compiled library's own
  identity tables. identity_binding = compiled on every row.
- **Verdict floor.** The incumbent's A/A spread, at least 1%.
- **Enable guard.** A win must also clear the edit's own S/S null, on mean, min-call, every block
  and the matched-position estimate.

**gfx942, MI300X** (`data/feature_enable_p3_measured_gfx942.csv`, one row per cell and arm; identity_binding = compiled on every row):

| cell | stratum | arm | effective | grid | inc mean us | measured mean / min | A/A floor | predicted [lo, hi] | verdict | guard | S/Q (sk4_ws) |
|---:|---|---|---|---:|---:|---|---:|---|---|---|---|
| 3 | S0a | sk3 | StaticGrid | 1240 | 78.0 | -0.1% / -0.1% | 1.0% | [+0.0%, +0.0%] | inert confirmed | keep incumbent |  |
| 3 | S0a | sk4 | DynamicWorkQueue | 912 | 78.0 | +1.2% / +1.0% | 1.0% | [+0.0%, +0.0%] | INERT FALSIFIED | keep incumbent |  |
| 3 | S0a | sk4_ws | DynamicWorkQueue | 912 | 78.0 | +1.5% / +1.2% | 1.0% | [+0.0%, +0.0%] | INERT FALSIFIED | keep incumbent | +0.3% (as predicted) |
| 6 | S4 | sk3 | StaticGrid | 288 | 425.4 | -7.5% / -7.2% | 5.0% | [-19.5%, +29.7%] | inside bound | keep incumbent |  |
| 6 | S4 | sk4 | DynamicWorkQueue | 256 | 425.4 | -0.5% / -0.9% | 5.0% | [-10.0%, +13.8%] | inside bound | keep incumbent |  |
| 6 | S4 | sk4_ws | DynamicWorkQueue | 256 | 425.4 | +0.1% / -0.9% | 5.0% | [-10.0%, +13.8%] | inside bound | keep incumbent | +0.5% (as predicted) |
| 8 | S0c | sk3 | StaticGrid | 304 | 110.5 | -0.3% / -0.0% | 6.1% | [+0.0%, +0.0%] | inert confirmed | keep incumbent |  |
| 8 | S0c | sk4 | DynamicWorkQueue | 304 | 110.5 | +1.3% / +1.1% | 6.1% | [+0.0%, +0.0%] | inert confirmed | keep incumbent |  |
| 8 | S0c | sk4_ws | DynamicWorkQueue | 304 | 110.5 | +0.8% / +1.1% | 6.1% | [+0.0%, +0.0%] | inert confirmed | keep incumbent | -0.5% (as predicted) |
| 11 | S1 | sk3 | StaticGrid | 96 | 152.8 | -86.0% / -86.1% | 2.3% | [-90.6%, +5.2%] | inside bound | enable |  |
| 11 | S1 | sk4 | DynamicWorkQueue | 96 | 152.8 | -83.6% / -83.6% | 2.3% | [-90.6%, -85.8%] | inside bound | enable |  |
| 11 | S1 | sk4_ws | DynamicWorkQueue | 96 | 152.8 | -83.3% / -83.2% | 2.3% | [-90.6%, -85.8%] | worse than bound | enable | +2.2% (as predicted) |
| 12 | S1 | sk3 | StaticGrid | 64 | 20.3 | -42.1% / -43.0% | 1.0% | [-67.0%, +40.0%] | inside bound | enable |  |
| 12 | S1 | sk4 | DynamicWorkQueue | 64 | 20.3 | -39.6% / -40.3% | 1.0% | [-59.0%, +5.0%] | inside bound | enable |  |
| 12 | S1 | sk4_ws | DynamicWorkQueue | 64 | 20.3 | -37.7% / -38.0% | 1.0% | [-59.0%, +5.0%] | inside bound | enable | +3.1% (as predicted) |
| 14 | S1 | sk3 | StaticGrid | 240 | 13.6 | +29.3% / +30.1% | 2.2% | [-49.0%, +3.1%] | worse than bound | keep incumbent |  |
| 14 | S1 | sk4 | DynamicWorkQueue | 240 | 13.6 | +30.9% / +31.7% | 2.2% | [-49.0%, -46.9%] | worse than bound | keep incumbent |  |
| 14 | S1 | sk4_ws | DynamicWorkQueue | 240 | 13.6 | +33.6% / +34.4% | 2.2% | [-49.0%, -46.9%] | worse than bound | keep incumbent | +2.1% (unresolved) |
| 15 | S1 | sk3 | StaticGrid | 4 | 16.4 | -26.2% / -27.2% | 1.0% | [-42.0%, +24.0%] | inside bound | enable |  |
| 15 | S1 | sk4 | DynamicWorkQueue | 4 | 16.4 | -23.0% / -24.6% | 1.0% | [-42.0%, -26.0%] | worse than bound | enable |  |
| 15 | S1 | sk4_ws | DynamicWorkQueue | 4 | 16.4 | -21.6% / -22.9% | 1.0% | [-42.0%, -26.0%] | worse than bound | enable | +1.8% (as predicted) |
| 19 | S1 | sk3 | StaticGrid | 246 | 56.7 | +34.2% / +31.1% | 1.9% | [-49.3%, +2.0%] | worse than bound | keep incumbent |  |
| 19 | S1 | sk4 | DynamicWorkQueue | 246 | 56.7 | +33.3% / +32.1% | 1.9% | [-49.3%, -48.0%] | worse than bound | keep incumbent |  |
| 19 | S1 | sk4_ws | DynamicWorkQueue | 246 | 56.7 | +34.3% / +32.5% | 1.9% | [-49.3%, -48.0%] | worse than bound | keep incumbent | +0.7% (as predicted) |
| 20 | S2 |  | – | – | – | – / – | – | [–, –] | not measured |  |  |
| 22 | S2w | sk3 | StaticGrid | 304 | 487.1 | -0.7% / -0.3% | 2.6% | [+0.0%, +0.0%] | inside bound | keep incumbent |  |
| 22 | S2w | sk4 | DynamicWorkQueue | 304 | 487.1 | +12.3% / +12.8% | 2.6% | [+0.0%, +0.0%] | worse than bound | keep incumbent |  |
| 22 | S2w | sk4_ws | DynamicWorkQueue | 304 | 487.1 | +12.2% / +12.8% | 2.6% | [+0.0%, +0.0%] | worse than bound | keep incumbent | -0.1% (as predicted) |
| 26 | S2 | sk3 | StaticGrid | 299 | 212.2 | +7.7% / +4.2% | 3.4% | [+0.0%, +75.0%] | inside bound | keep incumbent |  |
| 26 | S2 | sk4 | DynamicWorkQueue | 304 | 212.2 | -0.4% / +0.4% | 3.4% | [+0.0%, +0.0%] | inside bound | keep incumbent |  |
| 26 | S2 | sk4_ws | DynamicWorkQueue | 304 | 212.2 | +0.5% / +1.2% | 3.4% | [+0.0%, +0.0%] | inside bound | keep incumbent | +0.9% (as predicted) |
| 38 | S4 | sk3 | StaticGrid | 232 | 272.7 | +1.7% / +2.0% | 2.4% | [+0.2%, +0.5%] | inside bound | keep incumbent |  |
| 38 | S4 | sk4 | DynamicWorkQueue | 232 | 272.7 | +0.2% / +0.1% | 2.4% | [+0.2%, +0.5%] | inside bound | keep incumbent |  |
| 38 | S4 | sk4_ws | DynamicWorkQueue | 232 | 272.7 | +0.4% / -0.0% | 2.4% | [+0.2%, +0.5%] | inside bound | keep incumbent | +0.2% (as predicted) |
| 41 | S4 | sk3 | StaticGrid | 304 | 20.2 | +3.6% / +3.0% | 1.8% | [+4.2%, +12.5%] | inside bound | keep incumbent |  |
| 41 | S4 | sk4 | DynamicWorkQueue | 304 | 20.2 | +8.2% / +7.8% | 1.8% | [+4.2%, +12.5%] | inside bound | keep incumbent |  |
| 41 | S4 | sk4_ws | DynamicWorkQueue | 304 | 20.2 | +9.9% / +9.3% | 1.8% | [+4.2%, +12.5%] | inside bound | keep incumbent | +1.6% (as predicted) |
| 42 | S4 | sk3 | StaticGrid | 304 | 42.7 | -3.1% / -3.5% | 2.0% | [+8.3%, +25.0%] | better than bound | keep incumbent |  |
| 42 | S4 | sk4 | DynamicWorkQueue | 304 | 42.7 | +4.2% / +1.6% | 2.0% | [+8.3%, +25.0%] | better than bound | keep incumbent |  |
| 42 | S4 | sk4_ws | DynamicWorkQueue | 304 | 42.7 | +6.1% / +3.4% | 2.0% | [+8.3%, +25.0%] | better than bound | keep incumbent | +1.9% (as predicted) |

**gfx950, MI355X** (`data/feature_enable_p3_measured_gfx950.csv`, one row per cell and arm; identity_binding = compiled on every row):

| cell | stratum | arm | effective | grid | inc mean us | measured mean / min | A/A floor | predicted [lo, hi] | verdict | guard | S/Q (sk4_ws) |
|---:|---|---|---|---:|---:|---|---:|---|---|---|---|
| 2 | S0a | sk3 | StaticGrid | 1330 | 167.0 | +0.9% / +0.4% | 1.0% | [+0.0%, +0.0%] | inert confirmed | keep incumbent |  |
| 2 | S0a | sk4 | DynamicWorkQueue | 256 | 167.0 | +2.0% / +1.4% | 1.0% | [+0.0%, +0.0%] | INERT FALSIFIED | keep incumbent |  |
| 2 | S0a | sk4_ws | DynamicWorkQueue | 256 | 167.0 | +2.5% / +2.1% | 1.0% | [+0.0%, +0.0%] | INERT FALSIFIED | keep incumbent | +0.6% (as predicted) |
| 5 | S0b | sk3 | StaticGrid | 120 | 13.3 | +5.6% / +5.8% | 1.0% | [+0.0%, +0.0%] | INERT FALSIFIED | keep incumbent |  |
| 5 | S0b | sk4 | DynamicWorkQueue | 120 | 13.3 | +11.5% / +11.8% | 1.0% | [+0.0%, +0.0%] | INERT FALSIFIED | keep incumbent |  |
| 5 | S0b | sk4_ws | DynamicWorkQueue | 120 | 13.3 | +13.9% / +13.9% | 1.0% | [+0.0%, +0.0%] | INERT FALSIFIED | keep incumbent | +2.2% (S slower) |
| 8 | S0c | sk3 | StaticGrid | 256 | 8.2 | -0.9% / -0.8% | 1.0% | [+0.0%, +0.0%] | inert confirmed | keep incumbent |  |
| 8 | S0c | sk4 | DynamicWorkQueue | 256 | 8.2 | +8.8% / +9.0% | 1.0% | [+0.0%, +0.0%] | INERT FALSIFIED | keep incumbent |  |
| 8 | S0c | sk4_ws | DynamicWorkQueue | 256 | 8.2 | +17.2% / +17.2% | 1.0% | [+0.0%, +0.0%] | INERT FALSIFIED | keep incumbent | +7.7% (S slower) |
| 9 | S0c | sk3 | StaticGrid | 256 | 17.5 | +5.4% / +5.9% | 1.0% | [+0.0%, +0.0%] | INERT FALSIFIED | keep incumbent |  |
| 9 | S0c | sk4 | DynamicWorkQueue | 256 | 17.5 | +8.1% / +8.2% | 1.0% | [+0.0%, +0.0%] | INERT FALSIFIED | keep incumbent |  |
| 9 | S0c | sk4_ws | DynamicWorkQueue | 256 | 17.5 | +11.2% / +11.6% | 1.0% | [+0.0%, +0.0%] | INERT FALSIFIED | keep incumbent | +2.9% (S slower) |
| 10 | S0c | sk3 | StaticGrid | 256 | 11.4 | +7.7% / +7.7% | 1.0% | [+0.0%, +0.0%] | INERT FALSIFIED | keep incumbent |  |
| 10 | S0c | sk4 | DynamicWorkQueue | 256 | 11.4 | +10.7% / +10.7% | 1.0% | [+0.0%, +0.0%] | INERT FALSIFIED | keep incumbent |  |
| 10 | S0c | sk4_ws | DynamicWorkQueue | 256 | 11.4 | +13.7% / +13.6% | 1.0% | [+0.0%, +0.0%] | INERT FALSIFIED | keep incumbent | +2.6% (S slower) |
| 11 | S1 | sk3 | StaticGrid | 256 | 41.9 | -63.4% / -63.4% | 1.0% | [-73.4%, +7.8%] | inside bound | enable |  |
| 11 | S1 | sk4 | DynamicWorkQueue | 256 | 41.9 | -62.4% / -63.1% | 1.0% | [-73.4%, -67.2%] | worse than bound | enable |  |
| 11 | S1 | sk4_ws | DynamicWorkQueue | 256 | 41.9 | -61.3% / -62.0% | 1.0% | [-73.4%, -67.2%] | worse than bound | enable | +2.8% (as predicted) |
| 25 | S4 | sk3 | StaticGrid | 256 | 24.6 | -38.1% / -38.1% | 1.0% | [-46.9%, +15.6%] | inside bound | enable |  |
| 25 | S4 | sk4 | DynamicWorkQueue | 256 | 24.6 | -36.3% / -37.9% | 1.0% | [-46.9%, -34.4%] | inside bound | enable |  |
| 25 | S4 | sk4_ws | DynamicWorkQueue | 256 | 24.6 | -35.2% / -36.2% | 1.0% | [-46.9%, -34.4%] | inside bound | enable | +1.8% (as predicted) |
| 26 | S4 | sk3 | StaticGrid | 256 | 24.8 | -38.7% / -38.8% | 1.0% | [-46.9%, +15.6%] | inside bound | enable |  |
| 26 | S4 | sk4 | DynamicWorkQueue | 256 | 24.8 | -37.4% / -38.0% | 1.0% | [-46.9%, -34.4%] | inside bound | enable |  |
| 26 | S4 | sk4_ws | DynamicWorkQueue | 256 | 24.8 | -35.6% / -36.4% | 1.0% | [-46.9%, -34.4%] | inside bound | enable | +2.9% (as predicted) |
| 28 | S4 | sk3 | StaticGrid | 80 | 10.6 | +47.6% / +46.5% | 1.0% | [+50.0%, +183.3%] | better than bound | keep incumbent |  |
| 28 | S4 | sk4 | DynamicWorkQueue | 80 | 10.6 | +46.8% / +46.7% | 1.0% | [+183.3%, +216.7%] | better than bound | keep incumbent |  |
| 28 | S4 | sk4_ws | DynamicWorkQueue | 80 | 10.6 | +50.9% / +50.6% | 1.0% | [+183.3%, +216.7%] | better than bound | keep incumbent | +2.8% (S slower) |
| 30 | S4 | sk3 | StaticGrid | 256 | 21.6 | +10.8% / +9.7% | 1.0% | [+50.0%, +500.0%] | better than bound | keep incumbent |  |
| 30 | S4 | sk4 | DynamicWorkQueue | 256 | 21.6 | +10.3% / +10.1% | 1.0% | [+50.0%, +450.0%] | better than bound | keep incumbent |  |
| 30 | S4 | sk4_ws | DynamicWorkQueue | 256 | 21.6 | +12.3% / +11.8% | 1.0% | [+50.0%, +450.0%] | better than bound | keep incumbent | +1.8% (S slower) |

**Summary [M].**
- **Enabled per cell** (`cell_enable`): `sk3` only. On gfx942, cells 11, 12 and 15 at −86.0%, −42.1%
  and −26.2%; on gfx950, cells 11, 25 and 26 at −63.4%, −38.1% and −38.7%. No dynamic arm is enabled:
  - where sk4 or sk4_ws passes the guard, sk3 is faster;
  - sk4_ws is admitted only when its increment over sk4 is shown.
- **S/Q.** The score over the 23 pairs:
  - 0 wins;
  - 6 losses on every metric: gfx950 cells 5, 8, 9, 10, 28 and 30, by +1.8% to +7.7%;
  - 16 as predicted by the mean (|S/Q| mean within the floor, the reducer's rule). On 4 of them
    other metrics still leave the floor: gfx942 cell 41 (matched +1.74% and two blocks, against a
    1.69% floor) and one block each on gfx950 cells 11, 25 and 26;
  - 1 unresolved: gfx942 cell 14, at +2.08% mean, +2.03% min-call and +2.32% matched against a
    1.73% floor. One of its six blocks, +1.39%, is inside the floor
    (`data/feature_enable_p3_measured_gfx942.csv`, the cell 14 sk4_ws row).
- **Cell 20.** gfx942 cell 20 has no v5 measurement.

**Corrections made after the data.** Each is labelled; none changes a frozen value.
- [M] The S0 "inert" controls are not free on gfx950 (§12.5).
- [M] On gfx942 cell 3, the dynamic arms launched 912 workgroups, not the frozen 304:
  residentGrid multiplies the CUs by the kernel's occupancy, 3 here (`StreamK.cpp:423-430`), while
  the frozen table took occupancy 1. The delta prediction (0) is unaffected; the planned grid was
  wrong.
- [M] Stealing counts beyond the G = 14 lower bound depend on placement (§12.4).

### 12.4 Stealing observed: fingerprint and per-XCC counters [M]

**Fingerprint.** A synthetic tail-imbalance case: cell 11's kernels at M = 304, N = 1024,
K = 16384, f8, 304 whole tiles. The persistent grid is capped at G (`TENSILE_PERSISTENT_MAX_CUS`),
and the predictions were frozen first. Sources: `data/feature_enable_p3_fingerprint_{pred,measured}.csv`.

| G | predicted S/Q | measured S/Q mean / min-call / matched | floor | faster blocks |
|---:|---:|---|---:|---:|
| 14 | −15.79% | −15.94% / −16.41% / −16.00% | 1.04% | 6/6 |
| 15 | −31.58% | −31.58% / −31.50% / −31.38% | 1.0% | 6/6 |
| 16 | 0 | −0.11% / −0.10% / −0.24% | 1.0% | 0/6 |

**Per-XCC work.** One rocprofv3 dispatch per (cap, arm) with SQ_INSTS_MFMA per XCC plus
SQ_WAVES per XCC. Every frame is certified offline by the v8 drivers (§12.7); totals are
conserved across arms. Source: `data/feature_enable_p3_xcc_gfx942.csv`.

Values separated by "/" are repeats of the same cap. Without stealing (Q), every XCC does 38
tiles at every cap. The modelled steals are `feature_enable_p3.py fingerprint --items 304`.

| cap G | tiles net moved by S | ring steals if XCC q runs queue q | modelled steals |
|---:|---|---|---:|
| 14 | 14 / 13 / 14 | 21 / 19 / 21 | 20 |
| 15 | 13 / 14 / 13 | 13 / 18 / 13 | 13 |
| 16 | 2 / 0 / 0 | 2 / 0 / 0 | 0 |
| 100 | 6 / 4 | 7 / 7 | 5 |
| 152 | 0 / 0 | 0 / 0 | 0 |
| 200 | 30 / 24 | 30 / 24 | 0 (the lock-step model fails here) |
| 300 | 2 / 1 | 2 / 1 | 4 |
| 304 | 0 / 0 / 0 | 0 / 0 / 0 | 0 |

- **What is placement-free.** The ring counts assume that XCC q runs queue q. Only G = 14 gives a
  placement-free positive lower bound, 7/6/7 (codex-review-2 round 48), and the G = 15 range of
  13–18 stays conditional.
- **Production cells at cap 304.**
  - S equals Q per XCC on 6, 8, 11, 12, 14, 15, 19, 22, 38, 41 and 42.
  - On 3 and 26, Q itself is not equal per queue. Cell 3 has 152–162 tiles per XCC against an
    equal share of 155. Cell 26 has 68, 38, 76, 38, 76, 38, 76 and 38 against 56. So their S−Q
    differences are not counted as transfer evidence, and why Q is unequal there is open.
- **Cell 20** has no certified profile.
- **What the counters show.** Each profile is a separate rocprofv3 launch. It shows that stealing
  runs on this kernel at that cap. It does not show that stealing ran in each timed block of the
  ABBA recordings; the timing evidence is the S/Q columns of §12.3 and the fingerprint table.

### 12.5 Task 3: why the gfx950 inert controls cost time [M]/[G]

The S0 cells keep the incumbent's decomposition (grid = tiles). Phase 2 called them inert,
predicting 0. [M] On gfx950, 13 of the 15 S0 arms are slower beyond the 1% floor, by +2.0% to
+17.2%: sk3 on 5, 9 and 10, and sk4 and sk4_ws on 2, 5, 8, 9 and 10. On gfx942 only cell 3
(sk4 and sk4_ws) is.

**Device time** comes from certified rocprofv3 kernel traces: 160 calls, 88,000 GEMM dispatches
(`data/feature_enable_p3_devtime_gfx950.csv`, `tools/feature_enable_p3.py devreport`). It is the
mean of the 500 hot dispatches of the main GEMM, as a change from the incumbent:

| S0 cell | inc device us | sk3 | sk4 | sk4_ws |
|---:|---:|---:|---:|---:|
| 2 | 163.45 | +2.05 | +2.80 | +3.61 |
| 5 | 12.38 | +0.61 | +1.39 | +1.73 |
| 8 | 8.28 | +0.16 | +0.71 | +1.38 |
| 9 | 18.62 | +0.80 | +1.31 | +1.89 |
| 10 | 11.62 | +0.86 | +1.20 | +1.54 |

- [M] The cost lies **inside the edited kernel** and is ordered sk3 < sk4 < sk4_ws in every cell.
  On 8–20 µs kernels, +0.16 to +1.89 µs is 2–17%.
- [M] The profiled host-minus-device gap moves by only −0.075 to +0.026 µs on these cells: small,
  but not constant (codex-review-2 round 64).
- [M] Outside S0, an added or removed PostGSU kernel moves that gap:
  - cell 11 sk3: +4.71 µs;
  - cells 25 and 26 sk4/sk4_ws: −4.71 µs;
  - cells 28 and 30, every arm: −5.11 to −5.22 µs.
- Profiled gaps are not subtracted from the separate unprofiled panel.

[G] **Correction to the inertness claim.** "Inert" means the same decomposition, not zero cost. The
edit adds a node, the persistent-loop fixed cost: the loop prologue, the work-item decode and, for
the dynamic arms, the queue pops (atomics) and, with stealing, neighbour probes. Its magnitude
shows directly on short kernels. That is why it is largest on gfx950 cells 5, 8, 9 and 10
(8–19 µs incumbents), and mostly invisible on the gfx942 S0 cells (78 and 110 µs incumbents).
Record: `graph/edits/feature-enable-p3-persistent-fixed-cost.json`.

[H] The per-item decode and queue cost scales with items per workgroup. This is untested beyond
the ordering above.

### 12.6 Task 4: cell 38 wrong results, root cause and fix [V]/[M]

- **The case.** gfx942 cell 38: `BBS_STA`, M = 16, N = 7424, K = 65536, TN, `--swizzleA`,
  auto-GSU 2. Its Stream-K edit (sk3, the only gfx942 arm in phase 2) returned norm error 1.00
  (§11.5, the 7th mode); in phase 3 so did sk4 and sk4_ws, before the fix.
- **[V] The cause.** A host-swizzled A read through the classic DirectToVgpr path is stored as MI-row
  blocks along K (`clients/common/include/testing_matmul.hpp:440-468`), so one DepthU step is
  MI × DepthU elements. `GSUOn.graIncrements` applies the factor. Two GSU = 0 paths did not:
  - `GSUOff.graIncrements`, which every persistent and Stream-K kernel uses;
  - `StreamK._preShuffleRows`, which returned 1 off the subtile path.
- **[V] The fix**, session commit `7b38f497b2a`. Only the classic swizzle of a plain A or B
  changes; subtile, swizzled-TDM and MX-scaled operands keep their step and start. Shipped kernels
  are byte-identical. Each edited Stream-K kernel differs in two immediates: start 256 → 4096
  elements per iteration, A increment 512 → 8192 bytes.
- **[V] The tests.** 5 new characterization tests fail without the fix; all 53 tests in the two
  files pass with it.
- **[M] The K sweep, MI300X** (`~/pt-data/feature-enable-p3/remote942v5/cell38/k38{pre,post}`):
  - pre-fix, K = 256 passes. K = 512, 1024 and 65536 fail on all three SK arms, with norm 0.71339,
    0.918258 and 1.00372.
  - At 512 and 1024 no tile is split (116 items for 116 tiles), so the wrong per-iteration advance
    alone breaks them.
  - Post-fix, every arm passes at every K with the incumbent's norm: 6.20859e-07, 1.55083e-06,
    8.42918e-07 and 0.00019338.
- **Independent check.** codex-review-2 rounds 53–54 rebound both builds to their compiled machine
  code: reverting the two A immediates reproduces the pre-fix objects.
- **Handoff.** `handoff/feature-enable-p3-cell38-dtv-swizzle.md`, branch
  `pt/handoff-cell38-dtv-swizzle`.

### 12.7 Task 5: the guard contract

Every evidence tool fails closed. The reviewer's mock frames are tests in
`tools/test_fe_guard.py` (14 pass).

| component | version | refuses |
|---|---|---|
| `bench/remote/fe2_run.py` | fail-closed-v6 (the v5 recording was made with v5; the reducer accepts v3–v6) | missing or mismatched UID or index; failed validation; wrong grid or path; partial repeats; malformed records (rounds 13–40) |
| `tools/feature_enable_p2.py analyze` | v9 (rounds 37, 56, 64, 65, 74) | framing errors (text before the first section or after the last slot, timing bodies); discovery rows that do not replay as the cell's problem; wrong device arch; summary fields unlike meta; `--cells` unlike the embedded args; a repeated frozen row; unknown producer versions. With `--ids`, identities that are not entries of a well-formed, one-to-one compiled table, and a run whose arms no single table holds (`_id_witnesses`: a union of builds or complementary fragments is not a witness). Without `--ids` (identity log-only), no arm is enabled |
| `bench/remote/fe3_xcc.py`, `fe3_devtime.py` | profiler contract v8 (rounds 50, 65) | wrong pins, symbol, UID, shape, rc or failure text; counters missing, repeated or non-finite; dispatch counts other than expected; unexpected kernels (Cijk or not; only known side kernels and one PostGSU helper per GEMM are allowed); mixed agents, queues or streams; a workgroup that is not the symbol's `_WG` product; non-1-D launches; blank or repeated Dispatch_Ids; out-of-order or overlapping dispatches; grids other than the bound grid. A frame prints nothing unless all of it verifies |

**Reviewer harness results.**
- Round 56 anchor: 0/25 accepted with compiled IDs.
- Round 65: 0/8 malformed `--ids` tables accepted.
- Profiler: 0/23 + 0/11 frames accepted.
- Positives are kept every time.

**Real data still verifies.** Every real frame re-certifies byte for byte under profiler contract
v8: 94 counter frames and 160 traces. Both measured tables reproduce byte for byte under reducer
v9, also when the pre-fix library table and the reviewer's independent table are added as further
`--ids` files.

**Remaining limitations.**
- An order-by-arm interaction, a drift inside a block or a clock change is not controlled.
- `--ids` binds the logged identity to a compiled library table. It does not attest the image the
  device loaded at run time.

### 12.8 Comparison with `pt/codex-ws` (designed independently)

[V] Both sessions land on the same graph edit: SK4 (DynamicWorkQueue) generated from the incumbent,
with and without WorkQueueStealing, and no host change (`notes/codex-ws.md` on `pt/codex-ws`).

The two differ in method:

| | this session | codex-ws |
|---|---|---|
| Proof of stealing | unmodified kernels: certified per-XCC MFMA counts from separate profiled launches, conserved totals, a capped synthetic grid | an instrumented observer probe that records home and stolen tickets per queue; on production cell 3 it stole one item per launch (q5, then q7) |
| Timing | hipblaslt-bench ABBA blocks, the guard above | in-process HIP events |
| Coverage | 13 gfx942 + 10 gfx950 cells | 4 MI300X cells |

The results agree [M]: no incremental stealing win.
- Cell 12 S/Q: +3.85% (codex-ws) vs +3.1% here, inside a 6.3% floor.
- The other codex-ws cells are unresolved.

[G] The probe shows that stealing occurs on a production cell at cap 304 (one item). The counters
here cannot resolve a single-tile transfer on 3 because Q itself is unequal per queue there
(§12.4).

### 12.9 Reproducing phase 3

```bash
P=polymorphic-tensile; D=~/pt-data/feature-enable-p3
# cells, frozen predictions and fingerprint (commit these BEFORE timing)
python3 $P/tools/feature_enable_p3.py select --frozen $P/data/feature_enable_p2_frozen_gfx942.csv \
    --cells 3,6,8,11,12,14,15,19,20,22,26,38,41,42 --out $P/data/feature_enable_p3_cells_gfx942.csv
python3 $P/tools/feature_enable_p3.py predict --cells-table $P/data/feature_enable_p3_cells_gfx942.csv \
    --logic-dir $D/logic942 --cu 304 --out $P/data/feature_enable_p3_frozen_gfx942.csv
python3 $P/tools/feature_enable_p3.py fingerprint --items 304 --grids 8,12,14,15,16
# edited logic, build and run as in 11.7 with --variant sk3 --variant sk4 --variant sk4_ws
# compiled identity tables (one per build), then the reduction
python3 $P/tools/feature_enable_p3.py ids --lib <build>/library --out $D/ids942_compiled.csv
python3 $P/tools/feature_enable_p2.py analyze --frozen $P/data/feature_enable_p3_frozen_gfx942.csv \
    --run $D/remote942v5/v5a --run $D/remote942v5/v5b --run $D/remote942v5/v5c --run $D/remote942v5/v5d \
    --logic-dir $D/logic942 --names $D/names942.csv --cells $D/cells942.txt \
    --ids $D/ids942_compiled.csv --out $P/data/feature_enable_p3_measured_gfx942.csv
# profiles (on the GPU node), then offline certification and reports
python3 $P/bench/remote/fe3_xcc.py --bench <bench> --args "<cell args>" --meta RUN/meta.csv --cell C \
    --arm inc:I:U --arm sk4:I:U --arm sk4_ws:I:U --cap 14 --cap 304 --out-dir OUT --counter SQ_INSTS_MFMA --cus 304
python3 $P/bench/remote/fe3_devtime.py --bench <bench> --cells cells950.txt --meta RUN/meta.csv \
    --out-dir OUT --arms inc,sk3,sk4,sk4_ws --hot 500 --cold 50 --rounds 2
python3 $P/tools/feature_enable_p3.py profverify --out-xcc $P/data/feature_enable_p3_xcc_gfx942.csv \
    --out-dev $P/data/feature_enable_p3_devtime_gfx950.csv
python3 $P/tools/feature_enable_p3.py xccreport --csv $P/data/feature_enable_p3_xcc_gfx942.csv
python3 $P/tools/feature_enable_p3.py devreport --csv $P/data/feature_enable_p3_devtime_gfx950.csv
python3 $P/tools/fe3_graph_records.py --check     # graph records match the committed data
python3 -m pytest $P/tools/test_fe_guard.py -q     # 14 tests
```

gfx950 uses the same steps with its own frozen table, the Slurm runner of §11.7 and `--cu 256`.

### 12.10 Graph records, recovery patterns and handoffs

`tools/fe3_graph_records.py` generates the records from the committed data; `--check` verifies
them.

| record | content |
|---|---|
| `graph/edits/feature-enable-p3-ws-dynamic-rewire.json` | Task 1 edit; per-cell S/Q; fingerprint; per-XCC transfers |
| `graph/edits/feature-enable-p3-sk3-static-streamk.json` | the static edit; the six enables |
| `graph/edits/feature-enable-p3-persistent-fixed-cost.json` | Task 3 node; device time |
| `graph/edits/feature-enable-p3-cell38-dtv-swizzle.json` | Task 4 codegen edge |
| `graph/patterns/feature-enable-p3-ws-enable.json` | recovery pattern |
| `graph/patterns/feature-enable-p3-cell38-dtv-swizzle.json` | recovery pattern |

**Handoffs.**
- `handoff/feature-enable-p3-cell38-dtv-swizzle.md`: patch series on `pt/handoff-cell38-dtv-swizzle`.
- `handoff/feature-enable-p3-work-stealing.md`: no library patch, and a recommendation not to ship
  stealing on these entries.
