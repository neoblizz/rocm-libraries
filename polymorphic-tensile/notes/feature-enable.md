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
