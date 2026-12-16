> **SUPERSEDED (2026-12-15 22:37 PST, user decision):** the conclusion that the cheapest lever is to select the existing
> experimental gfx942 Stream-K solutions (e.g. section 5.3 items 1-2) is rejected. Those kernels were tuned long ago and do
> not compare against the actively tuned grid-based library; experimental-flag features are not a usable path. The direction
> is to apply the feature as a graph edit to each entry's incumbent tuned kernel. See notes/decisions.md and the
> pt/feature-enable session.

# Stream-K / work stealing on gfx942, as a graph edit (case study 2, analysis phase)

Session `pt-streamk`, branch `pt/streamk-graph-edit`. **Analysis only: no GPU was used, local or
remote.** Everything below is read from the repository, from the shipped logic corpus, or produced
by generating assembly on the CPU. Claims are tagged **[V]** verified from code/corpus (with
`path:line`), **[M]** measured on the CPU (generator output, no GPU), **[H]** hypothesis/prediction.

Companion artifacts:

| What | Where |
|---|---|
| Reachability + per-size-entry corpus tool | `tools/streamk_corpus.py` |
| Graph-edit overlay (recovers missing edges, adds the dispatch layer) | `tools/streamk_graph_edit.py`, `graph/streamk-graph-edit.json` |
| CPU assembly A/B of the policy edit | `tools/streamk_asm_probe.py` |
| Regime table per architecture | `data/streamk_entry_regimes.csv` |
| Prior survey this refines | `notes/param-graph.md` §6, `notes/param-streamk-policy.md` |

---

## 0. The three sentences that matter

1. **Work stealing is not the first-order edit on gfx942.** [V] The feature already exists in the
   generator, costs a fixed +44 instructions and no registers when switched on, and is valid only
   on a dynamic/hybrid work assignment that gfx942 does not ship. What actually stands between
   gfx942 and Stream-K is *selection*: the dedicated gfx942 `StreamK/` logic directory (35 373
   solutions, 47 % of the architecture's Stream-K solutions) is tagged
   `PerfMetric: ExperimentalStreamK` and is skipped unless an environment variable is set; the
   Stream-K solutions that *are* reachable are almost never selected by the 304-CU tables; and the
   origami hybrid-mode heuristic returns "static" for every architecture except gfx950.
2. **gfx942 hardware already likes Stream-K where the tuner was allowed to choose it.** [V] In the
   228-CU gfx942 device profile — ordinary `DeviceEfficiency` rows, reachable by default —
   **58.04 % of 37 804 tuned size entries select a Stream-K solution**, rising to 85 % in the
   many-tiles/long-K regime. In the main 304-CU gfx942 profile the same share is 0.10 %.
3. **The edit is a codegen edit, not a runtime one.** [V] `WorkAssignment` and `WorkQueueStealing`
   are part of the kernel name (`SolutionStructs/Naming.py:234-237`), unlike `StaggerU`
   (`Naming.py:81-91`), so unlike case study 1 this edit creates new code objects and cannot be
   applied to an already-shipped library by changing a runtime argument.

---

## 1. Semantics, with file:line

### 1.1 Two spellings of one policy

**[V]** The execution policy is a pair,
`TileProcessingStrategy ∈ {None, DataParallel, StreamK}` ×
`WorkAssignment ∈ {StaticGrid, DynamicWorkQueue, Hybrid}`
(`Common/ValidParameters.py:979-980`), with the legacy integer `StreamK ∈ {0,3,4,5}`
(`:982`) mapped `{StaticGrid: 3, DynamicWorkQueue: 4, Hybrid: 5}`, `0 → None`
(`ExecutionPolicy.py:245`, `:168-172`). `DataParallel` accepts `StaticGrid` only; `None` forces
`StaticGrid` (`ExecutionPolicy.py:56-59`). Both spellings are normalised to the canonical pair
before defaults, naming and codegen (`ExecutionPolicy.py:257-282`), and the legacy aliases
`StreamKXCCMapping → PersistentXCCMapping`, `StreamKWorkStealing → WorkQueueStealing` are resolved
at the same place (`:138-141`, `:270-275`).

A corpus reader that looks at one spelling gets the answer badly wrong; see `notes/param-graph.md`
§6.2 and `tools/streamk_corpus.py`, which resolves both.

### 1.2 The three work assignments

**[V]** `Components/WorkAssignment.py`:

- `StaticGrid` (`:813`): the two-tile static split. Each workgroup's iteration range is computed
  from `(skTiles, SKItersPerWG, extraIters)` packed by the host; no device-side queue.
- `DynamicWorkQueue` (`:1178`): per-XCD atomic work queues. Wave 0 pops a work item with
  `s_atomic_inc` on its home queue and broadcasts the index through LDS
  (`fetchAndBroadcast`, `:654-776`). Queue count = `archCaps["NumXCD"]`, counter stride =
  `archCaps["CacheLineBytes"]`, both asserted power-of-two (`queueConstants`, `:413-428`).
  The counter self-resets each launch via the wrap bound `tiles_q + W_q - 1` (`:726-727`), which is
  only correct if each queue's home-workgroup count really is `distribute(skGrid,q)`; under a
  WGM-XCC or chiplet remap the raw launch rank is used instead (`usesRawQueueRank`, `:441-476`).
  Targets without scalar atomics (gfx12/gfx1250) fall back to a lane-0 `global_atomic_inc_u32`
  (`:366-410`).
- `Hybrid` (`:1259`): **both** arms are emitted into one kernel and selected at run time by bit 30
  of the `MagicShiftItersPerTile` kernel argument, extracted once into the `WorkAssignmentMode`
  SGPR (`_extract_hybrid_mode`, `:122-148`; host side `StreamK.hpp:419` `HybridModeBit`). Every
  divergent call site emits both fragments behind one `s_cmp_eq_u32` (`dispatch`, `:1306-1326`);
  there are three such sites (GRA, PAP-has-next, closeLoop). The kernel-argument slots are aliased
  between the two arms (`Components/StreamK.py:4443-4466`).

### 1.3 Work stealing, exactly

**[V]** `WorkQueueStealing` (`ValidParameters.py:989-999`): single-hop next-neighbour stealing in
the dynamic-queue fetch. Mechanism:

1. `foldHomeBound` (`WorkAssignment.py:555-580`) widens the home counter's auto-reset bound to
   `tiles_q + W_q + W_p - 1` so the counter still self-resets when the predecessor queue
   `p = (q-1) & mask` also increments it.
2. A per-workgroup sticky flag (`StreamKStickyEmpty`) is zeroed at init (`:1200-1201`, `:1273-1276`)
   and latched on the first empty home fetch (`:756-758`); once sticky, the workgroup skips the home
   counter entirely and jumps straight to the steal with a sentinel index (`:739-743`, `:760-761`).
3. `stealFromNeighbor` (`:583-638`): if the home fetch returned a valid index, this is a no-op
   branch; otherwise one `s_atomic_inc` on queue `s = (q+1) & mask` with the stolen queue's bound
   `tiles_s + W_s + W_q - 1`, then the global item index is recomputed from `s`. A lost race leaves
   the index ≥ `TotalItems`, which the downstream valid check turns into a no-op workgroup.

So stealing is **one hop**, **once per fetch**, **only after the home queue is empty**, and never
adds an atomic on the fast path. Its structural reach is one neighbouring queue.

### 1.4 Fixup, partials and workspace

**[V]** Non-atomic Stream-K writes partial tiles to the workspace and reduces them; `StreamKAtomic=1`
accumulates with atomics instead (`ValidParameters.py:986-988`). The reduction is chosen per launch:
`tree` (fixup by last arrival, or a separate reduce), `parallel` (PostGSU sums the parts),
or `none` for persistent data-parallel (`getSKReduction`, `ContractionSolution.cpp:6153-6255`).
The dynamic path may only split tiles when the kernel advertises `arrivalFixup`
(`ContractionSolution.cpp:7984-7991`); parallel reduction additionally needs `dynamicParallel`,
Hybrid, strided batches and no bias-gradient (`:7995-8001`). Workspace for split tiles is
`partialTileSize(slots) = origami::streamk::partial_tile_bytes(MT0, MT1, bytesPerElemC, slots)`
(`:7949-7958`); the flag region is `StreamKFlagElements` entries minus the per-XCD queue-counter
prefix (`:8002-8004`, `StreamK.hpp:376-383`). A launch whose partials do not fit the workspace or
the flag slots keeps every tile whole (`StreamK.hpp:300-318`).

### 1.5 Host dispatch: who decides Stream-K at run time

**[V]** For a Hybrid solution the SK3-vs-SK4 sub-mode is resolved by
`streamK5EffectiveDynamic` (`ContractionSolution.cpp:6258-6360`):

| Input | Effect |
|---|---|
| `TENSILE_PERSISTENT_HYBRID_FORCE_MODE` / `TENSILE_STREAMK5_FORCE_MODE` = 0/1 | forces static / dynamic (`Debug.cpp:324-332`) |
| API `streamKTileSchedulingMode` = ON(1) | dynamic, no heuristic |
| = OFF(0) with `smCountTarget` ≤ 0 | static |
| = OFF(0) with `smCountTarget` > 0, or AUTO(2) | asks origami |
| origami `select_hybrid_mode` | `streamk.cpp:573-609` |

and **`select_hybrid_mode` returns `static_` unconditionally for every architecture that is not
gfx950** (`shared/origami/src/origami/streamk.cpp:579-580`; thresholds for gfx950 in
`origami/heuristics.hpp:347-351`: `MIN_TILES_FOR_DYNAMIC=360`, `MAX_OCCUPANCY_FOR_DYNAMIC=3`,
`MIN_TILES_PER_CU_FOR_DYNAMIC=1.9`).

The grid and the reduction come from origami as well (`getSKGrid` → `getPersistentGridImpl` →
`origami::streamk::select_grid_size`, `streamk.cpp:535-571`; the `k_split_aware` rule in
`streamk.cpp:444-534` is the one hipBLASLt uses). Two consequences used later: for `tiles > CU` the
grid is at most `CU × occupancy` and each workgroup gets ≈ `tiles/grid` items; for `tiles < CU` the
grid is `tiles × split` with `split` bounded by `iters_per_tile / MIN_ITERS_PER_CU` (`=8`,
`origami/streamk.hpp:112`).

### 1.6 Architecture guards

| Guard | Where | gfx942 | gfx950 | gfx1200/1201 | gfx1250 |
|---|---|---|---|---|---|
| Baked per-XCD queue count (`archCaps.NumXCD`) | `rocisa/.../hardware_caps.hpp:621` | 8 | 8 | 1 | 1 |
| origami default XCD count (host) | `origami/src/origami/hardware.cpp:229-245` | 8 | 8 | 1 | **8** |
| Scalar atomics (`HasSAtomic`) — required by stealing | `Solution.py:3442-3446` | yes | yes | yes | **no** |
| Runtime guard `NUM_XCD == baked ∧ power-of-two` | `src/StreamK.cpp:208-217` | MI300X SPX only | yes | n/a | n/a |

**[V]** With one queue the next-neighbour steal targets the stealer's own queue, so
`WorkQueueStealing` is structurally inert outside gfx942/gfx950 even where it would compile.
**[V]** The runtime guard excludes dynamic-queue solutions from *selection* (not just from
launching) through the software predicate (`SolutionLibrary.hpp:123-135`,
`ContractionSolution.cpp:6362-6398`), warns once, and lets another solution serve the GEMM; if a
dynamic-queue solution is reached anyway (explicit index selection) `solve()` throws
(`:5358-5380`). MI300A (6 XCDs) and any 4-XCD partition of an 8-XCD part fail the guard.

**[H] Latent inconsistency, gfx1250.** The host's baked queue count comes from origami
(`get_default_num_xcds` = 8 for gfx1250) while codegen bakes `archCaps["NumXCD"]` = 1. The comment
at `src/StreamK.cpp:175-183` asserts the two are mirrors of one value; for gfx1250 they are not.
Nothing is broken today because gfx1250 ships no dynamic-queue solution (§3) and stealing is
rejected there anyway, but it is a trap for the gfx1260 goal. *Confirm by*: a unit test asserting
`bakedQueueCount(hw) == archCaps["NumXCD"]` per arch.

### 1.7 Where Stream-K sits relative to GSU and data-parallel

**[V]** Any persistent strategy forces `GlobalSplitU = 0` and disables user-GSU
(`Solution.py:3304-3308`) — Stream-K and GSU are mutually exclusive by construction, so the gfx942
edit competes directly with the GSU solutions that serve long-K/few-tile shapes today. Selection
between a Stream-K solution and a data-parallel one is **not** a runtime policy: it is the library
row that the tuned logic selects for the size (§3), plus the dispatch-layer gates of §1.5-1.6.

### 1.8 Interaction with uniform summation order (links case study 1)

**[V]** Stream-K is the main obstacle to USO: a static split is admitted only when every tile folds
the same ordered chunk list (`StreamK::Static::isRowUniform`, `StreamK.hpp:174-187`), a dynamic
decomposition only when all tiles are whole or all split alike (`Dynamic::isRowUniform`,
`StreamK.hpp:315-321`), and the launch gate refuses the rest
(`ContractionSolution.cpp:7175-7230`). Under USO with `grid < tiles` the host packs `skTiles = 0`,
i.e. it degrades Stream-K to persistent data-parallel (`uniformOrderDataParallel`,
`StreamK.hpp:147-152`). **[H]** Therefore any gfx942 Stream-K rollout must be evaluated twice: with
USO off (full Stream-K) and with USO on (where part of the predicted gain is given back by
construction). This is the coupling point between the two case studies and should be stated in any
proposal to ship Stream-K on gfx942.

---

## 2. The graph view

### 2.1 The v1 graph cannot see this edit

**[V]** `param_graph_query.py blast WorkAssignment --depth 2` returns **0** reachable parameters,
and `touches TileProcessingStrategy` is empty — yet `Solution.py` rejects a dozen combinations under
the policy. The cause is structural: `param_graph_build.py:556-574` attributes a `reject(...)` to
the parameters *named* in its innermost two enclosing tests, and the whole persistent block is
guarded by helper predicates (`isPersistent(state)`, `isStreamK(state)`,
`hasDynamicAssignment(state)`, …, `ExecutionPolicy.py:74-112`) that name no parameter.

`tools/streamk_graph_edit.py policy-edges` recovers them by treating a predicate call as a read of
the policy nodes and by walking *all* enclosing tests, not two. It finds **45 constraint edges and
12 derivation edges** that v1 misses, among them:

- `TileProcessingStrategy → GlobalSplitU` (forced to 0, `Solution.py:3305`),
  `→ GlobalSplitUAlgorithm` (`:3307`), `→ AdaptiveGemmGSUA` (`:3308`),
  `→ _GlobalAccumulation = PartialsBuffer` (`:2608`), `→ PersistentXCCMapping = 0` and
  `→ WorkGroupMappingXCC = 1` under clustering (`:3330`, `:3338`).
- `WorkAssignment → ClusterDim` (dynamic/hybrid reject any cluster, `:3316`),
  `→ StreamKAtomic` (`:3366-3368`), `→ PrefetchGL2` (`:8926`), `→ enableTDMA/B` (`:4480`),
  `→ DebugPersistentKernelLoopForever` (`:3411`).
- `WorkQueueStealing ↔ {WorkAssignment, StreamKAtomic, DebugStreamK, HasSAtomic}`
  (`:3413-3446`) — these four the v1 graph already had.

### 2.2 The decisive nodes are not tuning parameters

The parameter graph models the generator. The binding constraints of this edit live one layer out,
so `streamk_graph_edit.py dispatch` adds a **dispatch layer** (written to
`graph/streamk-graph-edit.json`):

| node | kind | decides |
|---|---|---|
| `LogicRow.PerfMetric` | library placement | whether the row is considered at all (`ExactLogicLibrary.hpp:88,114,203,309`) |
| `origami.select_hybrid_mode` | host heuristic | SK3 vs SK4 arm of a Hybrid kernel; non-gfx950 ⇒ always SK3 |
| `api.streamKTileSchedulingMode` | runtime arg | overrides the heuristic (ON/OFF/AUTO) |
| `device.NUM_XCD` | device property | excludes dynamic-queue solutions when ≠ baked count |
| `archCaps.NumXCD` | codegen cap | queue count and steal topology |
| `asmCaps.HasSAtomic` | codegen cap | stealing valid at all |
| `InternalArgsSupport.arrivalFixup` | kernel capability | whether the dynamic path may split tiles |

**This is the main methodological finding of the session**: for an "add a node" edit, the parameter
graph alone is not sufficient to predict reach. A node can be present, valid and tuned and still
never execute. The reusable procedure being written by the pt-staggeru session
(`notes/graph-edit-procedure.md`, branch `pt/staggeru`; not present on this branch at the time of
writing) should take a *reachability* step before candidate generation.

### 2.3 "Enable work stealing on gfx942", as an edit

1. **ADD NODE** `WorkQueueStealing = 1` on the gfx942 solutions that can carry it. The node exists
   and is `0` in every shipped solution of every architecture (§3).
2. **REWIRE EDGE** `WorkAssignment: StaticGrid → Hybrid` (or `DynamicWorkQueue`) first: stealing is
   valid only on the dynamic path (`Solution.py:3420-3422`). gfx942 ships `StaticGrid` only.
3. **NEW CODE OBJECTS**: both keys are in the kernel name (`Naming.py:234-237`), so the edit adds
   kernels rather than retargeting shipped ones. Shipped gfx942 Stream-K kernel names carry `SK3`,
   and `SU0`/`SUM1` appear only in the *solution* name — the same corpus evidence that made case
   study 1 a free runtime edit makes this one a codegen edit.
4. **REWIRE SELECTION**: move the gfx942 Stream-K rows off `ExperimentalStreamK`, or add the new
   solutions to the `DeviceEfficiency` rows.
5. **REWIRE THE HOST HEURISTIC**: admit gfx942 in `select_hybrid_mode`, otherwise a Hybrid gfx942
   kernel runs its SK3 arm and every stealing instruction is dead code.
6. **GUARD**: valid only where `NUM_XCD == 8` (unpartitioned MI300X; not MI300A).

Co-varying parameters the edit drags along (recovered derivation edges):
`GlobalSplitU→0`, `GlobalSplitUAlgorithm→MultipleBuffer`, `AdaptiveGemmGSUA→0`,
`_GlobalAccumulation→PartialsBuffer`, `PersistentXCCMapping`, `WorkGroupMappingXCC`,
`InternalSupportParams.SupportUserGSU→False`, plus the `PrefetchAcrossPersistent` family
(`Solution.py:3375-3408`) and the TDM/PAP rule (`:4480`) flagged in `notes/param-graph.md` §6.2.

---

## 3. Corpus comparison: gfx942 vs gfx950 vs gfx1250

`tools/streamk_corpus.py reach` resolves both policy spellings per library directory and marks
whether the row is reachable without `TENSILE_SOLUTION_SELECTION_METHOD`.

### 3.1 Reachability (solutions)

**[V] gfx942 (`aquavanjaram`, 378 676 solutions):**

| directory | PerfMetric | LibraryType | default? | solutions | Stream-K |
|---|---|---|---|---:|---:|
| gfx942/GridBased | DeviceEfficiency | GridBased | yes | 186 548 | 12.02 % |
| gfx942/FreeSize | DeviceEfficiency | FreeSize | yes | 39 033 | 0 |
| gfx942/Equality | DeviceEfficiency | Equality | yes | 3 929 | 0.05 % |
| **gfx942/StreamK** | **ExperimentalStreamK** | Prediction | **NO** | 35 373 | 100 % |
| gfx942/Experimental/MLPNet | ExperimentalMLP | MLPClassification | NO | 3 512 | 100 % |
| gfx942_228cu/GridBased | DeviceEfficiency | GridBased | yes | 30 497 | **69.29 %** |
| gfx942_80cu/GridBased | DeviceEfficiency | GridBased | yes | 44 693 | 1.85 % |
| gfx942_{20,38,64,152}cu/* | DeviceEfficiency | — | yes | 34 236 | 0 |
| gfx942_{80,228}cu/Equality | DeviceEfficiency | Equality | yes | 855 | 0 |

Default-reachable: 339 791 solutions, of which 44 378 (13.06 %) are Stream-K. The 22 % figure in
`notes/param-graph.md` §6.2 pools the experimental rows with the rest; **38 885 of the 83 263 gfx942
Stream-K solutions (47 %) sit in rows the runtime skips by default.**

**[V] gfx950 (85 489 solutions):** every row is `DeviceEfficiency`; 99.43 % of all solutions are
Stream-K (85.06 % Hybrid, 14.37 % StaticGrid).
**[V] gfx1250 (46 596):** 98.86 % Stream-K, all `StaticGrid`, all reachable.
**[V] gfx1201 (13 928):** no Stream-K at all.
**[V] `WorkQueueStealing` is `0` in every solution that records it, on every architecture** — the
feature ships nowhere, confirming `notes/param-graph.md` §6.2a on a per-row basis.

### 3.2 What the tuner actually selects (size entries)

`tools/streamk_corpus.py entries` maps every `ExactLogic` size entry to the policy of the solution
it selects and buckets it by regime, using the selected solution's own geometry
(`tiles = ceil(M/MT0)·ceil(N/MT1)·batch`, `iters = ceil(K/DepthU)`). Experimental rows are excluded,
so this is the default-run view. Full table: `data/streamk_entry_regimes.csv`.

**[V] Stream-K share of tuned size entries:**

| regime (tiles/CU × K-iters) | gfx942, 304-CU profile | gfx942_228cu | gfx950 (256 CU) |
|---|---:|---:|---:|
| <0.5 × ≥128 iters | 0.18 % | 57.5 % | 99.9 % |
| 0.5–1 × 32–127 | 0.03 % | 41.7 % | 99.8 % |
| 1–2 × ≥128 | 0.25 % | 61.1 % | 98.1 % |
| 2–8 × ≥128 | 0.28 % | 85.3 % | 97.4 % |
| ≥8 × ≥128 | 1.00 % | 68.8 % | 97.9 % |
| ≥8 × 8–31 | 0.14 % | 72.9 % | 97.0 % |
| **overall** | **0.10 %** (35.6 M entries) | **58.04 %** (37 804) | **76.9 % Hybrid + 17.9 % static** (22 945) |

(All gfx942 device profiles pooled gives 0.15 % over 38.5 M entries; the 304-CU profile alone is
0.10 % over 35.6 M.)

Three readings, all **[V]**:

1. gfx950's tuner picks Stream-K almost everywhere, most strongly where theory says it should
   (low tiles/CU, long K: 99.9 %).
2. The 228-CU gfx942 profile — same silicon family, ordinary rows, default-reachable — picks
   Stream-K for the majority of its tuned shapes, with the same monotone shape dependence
   (4 % at tiles/CU<0.5 and K<8 iters, 85 % at tiles/CU 2–8 and K≥128).
3. The main 304-CU gfx942 profile does not, despite shipping 22 418 Stream-K solutions in
   reachable `GridBased` rows. **[H]** The most likely explanation is campaign history — the main
   profile's tables were produced by a campaign in which Stream-K candidates were not in the
   benchmark set, while the 228-CU and gfx950 campaigns had them — not a hardware fact. *Confirm
   by*: compare the solution sets of the two profiles' `GridBased` files (CPU only), or ask the
   tuning owners.

---

## 4. CPU assembly A/B of the edit

`tools/streamk_asm_probe.py` drives the real TensileLite kernel writer on the CPU (the same path as
`Tests/unit/emit_test_helpers.py`), starting from a shipped solution and overriding only the policy
keys. gfx942 kernels were generated on the local gfx1201 workstation (cross-generation is fine; no
GPU is touched). Register/LDS numbers are read from each kernel's own `.sgpr_count` /
`.vgpr_count` / `.group_segment_fixed_size` metadata.

**[M] gfx942, `Cijk_Ailk_Bjlk_BBS_BH_UserArgs` (StreamK logic), solution 0, MT 16×16, DepthU 32:**

| variant | accepted | instructions | Δ | sgpr | vgpr | lds |
|---|---|---:|---:|---:|---:|---:|
| base (shipped, SK3/StaticGrid) | yes | 2 842 | — | 87 | 64 | 6 336 |
| Hybrid (SK5) | yes | 3 209 | +367 (+12.9 %) | 87 | 64 | 6 336 |
| Hybrid + WorkQueueStealing | yes | 3 253 | **+44 over SK5** | 87 | 64 | 6 336 |
| DynamicWorkQueue (SK4) | yes | 2 673 | −169 (−5.9 %) | 87 | 64 | 6 336 |
| SK4 + WorkQueueStealing | yes | 2 717 | **+44 over SK4** | 87 | 64 | 6 336 |

**[M] same file, solution 236, MT 256×256, DepthU 32:**

| variant | instructions | Δ | sgpr | vgpr | lds |
|---|---:|---:|---:|---:|---:|
| base | 36 852 | — | 94 | 240 | 32 768 |
| Hybrid | 39 258 | +2 406 (+6.5 %) | 94 | 240 | 32 768 |
| Hybrid + WQS | 39 302 | +44 | **98** | 240 | 32 768 |
| SK4 | 37 828 | +976 | 94 | 240 | 32 768 |
| SK4 + WQS | 37 872 | +44 | 94 | 240 | 32 768 |

**[M] gfx950, `Cijk_Ailk_Bjlk_B8B8S_BH_...` (Origami logic), solution 6, MT 128×128, DepthU 128,
shipped as `StreamK=5`:**

| variant | instructions | Δ | sgpr | vgpr | lds |
|---|---:|---:|---:|---:|---:|
| base (legacy `StreamK=5`) | 52 540 | — | 96 | 175 | 33 792 |
| canonical Hybrid | 52 540 | **0 (byte-identical .s file)** | 96 | 175 | 33 792 |
| Hybrid + WQS | 52 584 | **+44 (+0.08 %)** | 96 | 175 | 33 792 |
| SK4 | 51 753 | −787 | 92 | 175 | 33 792 |
| SK4 + WQS | 51 797 | +44 | 96 | 175 | 33 792 |

**[M] Sweep over eight gfx942 kernels of the same logic file** (tier-1 test 1 of §6, executed):

| solution | MT × DepthU | base instr | Δ Hybrid | Δ WQS over Hybrid | Δ WQS over SK4 | ΔVGPR | ΔLDS | ΔSGPR (worst) |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| 0 | 16×16×32 | 2 842 | +367 | +44 | +44 | 0 | 0 | 0 |
| 6 | 16×512×32 | 6 803 | +754 | +44 | +44 | 0 | 0 | −3 |
| 11 | 32×512×32 | 12 539 | +978 | +44 | +44 | 0 | 0 | −3 |
| 20 | 64×48×256 | 6 740 | +384 | +44 | +44 | 0 | 0 | −3 |
| 21 | 64×64×32 | 5 158 | +490 | +44 | +44 | 0 | 0 | −3 |
| 74 | 128×128×64 | 12 685 | +878 | +44 | +44 | 0 | 0 | −3 |
| 269 | 128×256×64 | 21 242 | +1 370 | +44 | +44 | 0 | 0 | +4 |
| 236 | 256×256×32 | 36 852 | +2 406 | +44 | +44 | 0 | 0 | +4 |

Every kernel was accepted in all five variants; no rejection, no occupancy change.

Readings:

- **[M] Work stealing costs exactly +44 instructions, on all nine kernels and both architectures**, and
  adds exactly one `s_atomic_inc` site (2 → 3 in the emitted asm) plus the `SK_StealOnly` /
  `SK_FetchDone` labels. That matches the source sequence: `foldHomeBound` 8 + sticky gating 6 +
  `stealFromNeighbor` 29, ≈ 43.
- **[M] No occupancy change.** VGPR and LDS are untouched in every variant; SGPR moves by at most
  +4 and stays far below the limit. So the edit's cost is *not* occupancy, as a reviewer might
  assume: it is instruction issue on the work-fetch path plus one atomic in the drain phase.
- **[M] Hybrid is the expensive step, not stealing**: +6.5 % to +12.9 % more instructions on gfx942
  (both arms emitted); on the MT 16x16 kernel the emitted assembly grows from 261.5 KB to
  293.3 KB (+12.2 %), and work stealing adds a further 3.0 KB. That is an I-cache and build-time
  cost that scales with the number of kernels converted.
- **[M] The legacy/canonical equivalence is confirmed end-to-end**: `StreamK=5` and
  `TileProcessingStrategy=StreamK, WorkAssignment=Hybrid` produce byte-identical assembly, which
  validates the normalizer at `ExecutionPolicy.py:233-254` on a real shipped solution.

---

## 5. Predicted deltas

All of §5 is **[H]**, derived from the graph and the model, to be checked against measurement.

### 5.1 Upper bound on what stealing can win

A dynamic launch has `T` work items over `G` workgroups spread round-robin across
`Q = 8` queues. Queue `q` owns `tiles_q = ⌊T/Q⌋ + [q < T mod Q]` items and `W_q` home workgroups
(`fetchAndBroadcast`, `WorkAssignment.py:702-722`). Let `t̄` be the mean item time.

- **Runtime ≈ `⌈T/G⌉ · t̄`**, so the *relative* value of removing one item of tail imbalance is
  `≤ 1 / ⌈T/G⌉`.
- **Structural imbalance is at most one item per queue** (`tiles_q` differs by ≤ 1). Stealing can
  only move work from queue `q+1` to `q`, one hop, so the structural gain is bounded by
  `t̄ / (⌈T/G⌉ · t̄) = 1/⌈T/G⌉`, and only in the launches where that single extra item lands on a
  queue whose workgroups have already drained.
- **Stochastic imbalance** (unequal item durations: split parts vs whole tiles, memory variance,
  cotenancy, per-XCD clock/thermal skew) is unbounded by the counts and is the real target.
- **Cost**: +44 scalar instructions per fetch, i.e. per item, plus one extra atomic per workgroup
  in the drain phase. As a fraction of an item: `44 / (iters_per_item · cycles_per_iteration)`.

With origami's grid rule (§1.5) `T/G` is deliberately small — `min_even_tiles + frac`, usually 1-2
for `tiles > CU` — so `⌈T/G⌉ ∈ {1,2,3}` for most selected configurations.

### 5.2 Regime predictions for gfx942 (MI300X, 304 CU, 8 XCD)

| Regime | Prediction for enabling Hybrid+WQS over today's reachable (mostly data-parallel) selection | Why |
|---|---|---|
| tiles/CU 0.5–2, K ≥ 32 iters | **Stream-K wins, +5-20 %**; stealing contributes ≈ 0 | partial-wave quantization is the dominant loss; splitting K fixes it; queues are nearly balanced |
| tiles/CU < 0.5, K ≥ 128 | **Stream-K wins large (>20 %)**, stealing ≈ 0 | grid under-fills; `tiles × split` grid, `T/G = 1`, nothing to steal |
| tiles/CU 2–8, any K | Stream-K small win (0-5 %) | matches the 228-CU profile's 69-85 % selection rate |
| tiles/CU ≥ 8, K < 8 iters | **Stream-K loses**; keep data-parallel | fixup/partials traffic is not amortized; `MIN_ITERS_PER_CU = 8` is origami's own line |
| MT ≤ 32×32 (tiny tiles) | stealing's +44 instr/fetch is worst here | item time is smallest relative to the fixed fetch cost |
| device shared / `smCountTarget` set / `cuContentionUnknown` | **stealing's best case, +1-3 %** | this is exactly the condition origami's gfx950 hybrid rule keys on (`contention_unknown`, `heuristics.hpp:347-351`) |
| MI300A or any partitioned MI300X | **no effect at all** | `NUM_XCD != 8` excludes the solution (`StreamK.cpp:208-217`) |

Sharpest falsifiable claim: **on an idle, unpartitioned MI300X, work stealing alone (Hybrid→
Hybrid+WQS, same solution, same shapes) will change wall-clock by less than the ~1.5-point noise
floor of the upstream RDNA campaign (`notes/param-graph.md` §6.3) on every shape with
`⌈T/G⌉ ≥ 3`.** If it does not, the model of §5.1 is wrong and the gain is coming from somewhere
else (most likely XCD-level speed skew), which is itself the interesting result.

### 5.3 Compensatory selection rules, with an incumbent guard

The project's rule is "no retuning": compensate by choosing among solutions that already exist, or
by runtime arguments. For this edit the available levers, in increasing order of cost:

1. **Runtime only, no new kernels**: for shapes in the winning regimes, select the *existing*
   gfx942 `StreamK=3` solution (there are 22 418 reachable ones) instead of the data-parallel
   incumbent. No codegen, no new code object, no new library. This is the whole first-order gain
   of §3.2 and it needs no stealing at all.
2. **Row re-tagging**: move `gfx942/StreamK` rows from `ExperimentalStreamK` to
   `DeviceEfficiency`, making 35 373 already-tuned Stream-K solutions reachable. Zero codegen; the
   risk is that those rows were benchmarked under the experimental flag and may not have an
   incumbent guard.
3. **Host policy**: admit gfx942 in `select_hybrid_mode` with the gfx950 thresholds as the starting
   point (tiles > 360, occupancy ≤ 3, tiles/CU > 1.9). Affects only Hybrid solutions, of which
   gfx942 ships none — so it is a no-op until step 4.
4. **Codegen**: regenerate the chosen gfx942 Stream-K solutions as Hybrid (+44 instr for WQS). Pay
   compile time and library size for every converted kernel.

**Incumbent guard**: per size entry, keep the shipped selection unless the candidate is predicted
better by more than the measured noise floor *and* a measurement confirms it. The su0-retune result
(`notes/su0-retune.md:620-630`) — the guard cut the worst-case arm from +16.09 % to +6.28 % —
applies here unchanged, and matters more, because here the candidate is a different
*kernel*, not the same kernel with a different runtime argument.

---

## 6. Validation plan (minimal MI300X measurements)

Not a retune: each item tests one prediction and is listed with the outcome that would falsify it.
Ordered cheapest-first; **every tier-1 item is CPU-only and can be done without a remote host**.
Follow `projects/hipblaslt/harness/ab.md` (CPU asm A/B first) and `PROFILING.md` (≥3-4 repeats,
ABBA, measured noise floor, never ship on one-shot timings).

### Tier 1 — CPU, no GPU (can run now)

| # | Test | Expected | Falsified if |
|---|---|---|---|
| 1 | `streamk_asm_probe.py` over shipped gfx942 solutions spanning MT 16×16 … 256×256 | WQS = +44 instructions, ΔVGPR = ΔLDS = 0 everywhere | any kernel changes occupancy |
| 2 | Same probe on gfx950 Hybrid solutions | +44, no register change | as above |

**Tests 1 and 2 were run in this session** (§4: eight gfx942 kernels and one gfx950 kernel, all
+44, ΔVGPR = ΔLDS = 0). Test 3 and everything in tier 2 are still open.
| 3 | Diff the gfx942_228cu `GridBased` solution set against gfx942 (304 CU) | the Stream-K candidates exist in both; only the selection differs | the 304-CU library has no Stream-K candidates of the same geometry — then §3.2 reading 3 is wrong |

### Tier 2 — MI300X (8 XCD, unpartitioned), small and targeted

Hardware: one unpartitioned MI300X node (`~/pt-local/compute.md`), exclusive access, GPU usage
checked first. Build once with `--logic-filter` scoped to the affected logic directory.

| # | Test | Arms | Shapes | Tests which prediction |
|---|---|---|---|---|
| 4 | **Stream-K vs data-parallel, existing kernels only** | `TENSILE_SOLUTION_SELECTION_METHOD=2` (experimental Stream-K rows) vs default | ~40 shapes: 8 per regime cell of §5.2, taken from `data/streamk_entry_regimes.csv` | §5.2 regime table; this is the first-order claim and needs *no* code change |
| 5 | **Hybrid static arm == SK3** | shipped SK3 kernel vs regenerated Hybrid kernel forced static (`TENSILE_PERSISTENT_HYBRID_FORCE_MODE=0`) | 10 shapes | the +6.5-12.9 % instruction cost of carrying both arms is not a runtime cost |
| 6 | **Work stealing, isolated** | Hybrid forced dynamic (`=1`) with WQS=0 vs WQS=1, same shapes, same build | 20 shapes, half with `⌈T/G⌉ ≥ 3`, half with `⌈T/G⌉ ≤ 2` | §5.1/§5.2: no effect above noise when `⌈T/G⌉ ≥ 3` |
| 7 | **Contention case** | arm 6 repeated with a co-tenant load (`DebugPersistentKernelLoopForever` kernel, `ValidParameters.py:1018-1021`) or `smCountTarget` set | the same 20 shapes | stealing's predicted best case (+1-3 %) |
| 8 | **USO interaction** | best arm from 4/6 with `uniformSummationOrder` on and off | 10 shapes | §1.8: part of the gain is given back under USO |

Protocol notes, from `notes/param-graph.md` §6.3: the campaign noise floor is ~1 point and
differences under ~1.5 points are not real; do **not** use a tiered benchmark harness to compare
libraries of different sizes (it systematically favours the smaller catalog, which is the direction
our own thesis wants to be true).

### What would be a "no" answer

If test 4 shows no regime where the existing gfx942 Stream-K solutions beat the data-parallel
incumbent by more than the noise floor, then the 228-CU profile's 58 % selection rate reflects
something specific to that device profile and case study 2 should stop at the analysis: there is no
point paying for Hybrid codegen, let alone stealing.

---

## 7. Open items

1. **[H]** Why does the 304-CU gfx942 profile not select the Stream-K solutions it ships? (§3.2)
2. **[H]** gfx1250 host/codegen queue-count mismatch (§1.6) — latent, worth a unit test.
3. Not analysed here: `StreamKFixupTreeReduction`, `PersistentXCCMapping` and `ClusterDim`
   interactions with the dynamic path; the spatial-cluster Stream-K variant (SK3-only).
4. The cheapest *global* experiment for the feature remains the gfx950 one proposed in
   `notes/param-graph.md` §6.2: flip `WorkQueueStealing` on an already-Hybrid gfx950 library. §4
   now prices it: +44 instructions, +0.08 % code, no register change.
